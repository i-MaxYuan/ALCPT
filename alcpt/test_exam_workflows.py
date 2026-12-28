import re
from datetime import timedelta
from html.parser import HTMLParser
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import exam as exam_views
from .definitions import QuestionTypeCounts, UserType
from .managerfuncs import testmanager
from .mfa import MFA_SESSION_VERIFIED
from .models import (
    AnswerSheet, Choice, Exam, ExamResult, Group, Question, Student, TestPaper, User,
)


class ExamWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = cls.account('staff', privilege=sum(role.value[0] for role in (
            UserType.TestManager, UserType.TBManager, UserType.TBOperator, UserType.Viewer,
        )))

    @staticmethod
    def account(reg_id, **kwargs):
        return User.objects.create_user(
            reg_id=reg_id, email=f'{reg_id}@example.test', email_is_verified=True,
            mfa_enabled=True, **kwargs,
        )

    def setUp(self):
        self.login_as(self.staff)

    def login_as(self, user):
        self.client.force_login(user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        User.objects.filter(pk=user.pk).update(browser=session.session_key)

    def question(self, state=1, correct='A', q_type=3, difficulty=0, q_file=None):
        question = Question.objects.create(
            q_content='Example', q_type=q_type, state=state, created_by=self.staff,
            difficulty=difficulty, q_file=q_file,
        )
        Choice.objects.bulk_create([
            Choice(question=question, c_content=text, is_answer=text in correct)
            for text in 'ABCD'
        ])
        return question

    def schedule(self, paper, group):
        start = timezone.localtime() + timedelta(days=1)
        return self.client.post(reverse('exam_create'), {
            'exam_name': 'Exam', 'selected_testpaper': paper.pk, 'selected_group': group.pk,
            'start_time_date': start.strftime('%Y-%m-%d'), 'start_time_hour': '09',
            'start_time_minute': '00', 'duration': '60',
        })


class RosterForm(HTMLParser):
    """Submit the checked boxes and hidden membership fields from the rendered form."""

    def __init__(self, response):
        super().__init__()
        self.selected = set()
        self.visible = set()
        self.initial = set()
        self.feed(response.content.decode())

    def handle_starttag(self, tag, attrs):
        if tag != 'input':
            return
        fields = dict(attrs)
        if fields.get('name') == 'testee':
            self.visible.add(int(fields['value']))
            if 'checked' in fields:
                self.selected.add(int(fields['value']))
        elif fields.get('name') == 'initial_testee':
            self.initial.add(int(fields['value']))

    def data(self):
        return {'testee': list(self.selected), 'initial_testee': list(self.initial)}


class GroupEditingTests(ExamWorkflowTests):
    def setUp(self):
        super().setUp()
        self.group = Group.objects.create(name='Class', created_by=self.staff)
        self.url = reverse('testee_group_edit', args=[self.group.pk])
        self.a = self.account('A', name='Alice', identity=2)
        Student.objects.create(user=self.a, stu_id='001', year_level=3)
        self.b = self.account('B', name=None, identity=2)
        self.group.member.add(self.a, self.b)

    def test_unchanged_form_keeps_original_members_including_unnamed(self):
        response = self.client.get(self.url)
        form = RosterForm(response)
        self.assertEqual(form.selected, {self.a.pk, self.b.pk})
        self.assertContains(response, self.b.reg_id)
        self.assertEqual(self.client.post(self.url, form.data()).status_code, 302)
        self.assertCountEqual(self.group.member.all(), [self.a, self.b])

    def test_only_explicit_changes_affect_the_group(self):
        others = [self.account(f'user{i}') for i in range(10)]
        self.group.member.add(*others[1:], self.staff)
        form = RosterForm(self.client.get(self.url))
        self.assertEqual(len(form.visible), 10)
        self.assertNotIn(others[-1].pk, form.visible)
        form.selected.remove(self.a.pk)
        form.selected.add(others[0].pk)
        self.client.post(self.url, form.data())
        self.assertCountEqual(self.group.member.all(), [self.b, *others, self.staff])
        second = RosterForm(self.client.get(self.url, {'page': 2}))
        self.assertEqual(second.selected, {others[-2].pk, others[-1].pk})
        second.selected.clear()
        self.client.post(self.url + '?page=2', second.data())
        self.assertCountEqual(self.group.member.all(), [self.b, *others[:-2], self.staff])

    def test_missing_selection_does_not_clear_group_or_grant_non_testee(self):
        self.client.post(self.url, {})
        self.client.post(self.url, {'testee': [self.staff.pk], 'initial_testee': [self.a.pk]})
        self.assertCountEqual(self.group.member.all(), [self.a, self.b])
        self.assertEqual(self.client.get(self.url, {'page': 999}).status_code, 200)

    def test_stale_form_preserves_intervening_changes(self):
        form = RosterForm(self.client.get(self.url))
        new_member = self.account('C')
        self.group.member.add(new_member)
        self.group.member.remove(self.b)
        self.client.post(self.url, form.data())
        self.assertCountEqual(self.group.member.all(), [self.a, new_member])


class AnswerKeyTests(ExamWorkflowTests):
    def test_missing_or_duplicate_answer_blocked_at_both_review_steps(self):
        for correct in ('', 'AB'):
            for state, route in [(6, 'question_submit'), (3, 'question_pass')]:
                with self.subTest(correct=correct, route=route):
                    question = self.question(state, correct)
                    self.client.post(reverse(route, args=[question.pk]))
                    question.refresh_from_db()
                    self.assertEqual(question.state, state)

    def test_changing_answer_replaces_it_and_approved_key_cannot_be_rewritten(self):
        url = reverse('question_create', args=['reading'])
        response = self.client.post(url, {
            'question_content': 'Example', 'question_type': '3', 'question_difficulty': '1',
            'choice1': 'A', 'choice2': 'B', 'choice3': 'C', 'choice4': 'D',
        })
        question = Question.objects.get()
        self.assertContains(response, f'name="question_id" value="{question.pk}"')
        self.assertContains(response, 'name="is_answer"', count=4)
        a, b, *_ = question.choice_set.order_by('pk')
        for choice in (a, b, b):
            self.client.post(url, {'question_id': question.pk, 'is_answer': choice.pk})
            self.assertEqual(question.choice_set.get(is_answer=True), choice)
        for route, expected in [('question_submit', 3), ('question_pass', 1)]:
            self.client.post(reverse(route, args=[question.pk]))
            question.refresh_from_db()
            self.assertEqual(question.state, expected)
        self.client.post(url, {'question_id': question.pk, 'is_answer': a.pk})
        self.assertEqual(question.choice_set.get(is_answer=True), b)

    def test_answer_must_belong_to_its_draft_and_not_another_question(self):
        draft = self.question(state=6)
        other = self.question(state=6)
        url = reverse('question_create', args=['reading'])
        wrong_choice = other.choice_set.get(c_content='B')
        self.assertEqual(self.client.post(url, {
            'question_id': draft.pk, 'is_answer': wrong_choice.pk,
        }).status_code, 404)
        self.assertEqual(self.client.post(url, {'question_id': draft.pk}).status_code, 400)
        self.assertEqual(draft.choice_set.get(is_answer=True).c_content, 'A')
        self.assertEqual(other.choice_set.get(is_answer=True).c_content, 'A')

    @patch('alcpt.question.xlrd.open_workbook')
    def test_invalid_import_key_rejects_whole_batch(self, workbook):
        table = workbook.return_value.sheets.return_value[0]
        table.nrows, table.ncols = 3, 8
        rows = [['Example', 'A', 'B', 'C', 'D', answer, 3, 1] for answer in (1, 5)]
        table.cell_value.side_effect = lambda row, col: rows[row - 1][col]
        self.client.post(reverse('question_multiCreate'), {
            'questions_file': SimpleUploadedFile('questions.xls', b'example'),
        })
        self.assertFalse(Question.objects.exists())

    def test_invalid_existing_questions_cannot_be_picked_or_scheduled(self):
        invalid = self.question(correct='')
        valid = self.question()
        paper = TestPaper.objects.create(name='Approved', is_testpaper=True, valid=True)
        paper.question_list.add(invalid)
        group = Group.objects.create(name='Class', created_by=self.staff)
        group.member.add(self.account('A'))
        self.assertEqual(self.schedule(paper, group).status_code, 400)
        self.assertFalse(Exam.objects.exists())
        self.assertEqual(testmanager.random_select([0, 0, 2, 0, 0]), [valid])
        draft = TestPaper.objects.create(name='Draft', is_testpaper=True)
        self.client.post(reverse('manual_pick', args=[draft.pk, 3]), {'question': invalid.pk})
        self.assertFalse(draft.question_list.exists())
        testmanager.auto_pick(draft, 3, 0)
        self.assertEqual(list(draft.question_list.all()), [valid])


class PracticeCreationTests(ExamWorkflowTests):
    def setUp(self):
        self.student = self.account('student')
        self.login_as(self.student)
        self.reading = reverse('testee_practice_create', args=['reading'])
        self.listening = reverse('testee_practice_create', args=['listening'])
        self.random_form = {'practice_mode': 'random', 'question_num': '10'}

    def test_random_quiz_on_both_pages_is_only_available_to_testees(self):
        for url in (self.reading, self.listening):
            self.assertContains(self.client.get(url), '隨機題目測驗')
        self.login_as(self.staff)
        for url in (self.reading, self.listening):
            self.assertEqual(self.client.post(url, self.random_form).status_code, 403)

    def test_random_reading_pools_types_and_levels_without_quotas(self):
        questions = [self.question(q_type=kind, difficulty=i % 3 + 1)
                     for i, kind in enumerate([3] * 8 + [4, 5])]
        response = self.client.post(self.reading, {**self.random_form, 'duration': '15'})
        self.assertRedirects(response, reverse('testee_exam_list', args=[4]))
        exam = Exam.objects.get(created_by=self.student, exam_type=4, is_public=False)
        self.assertEqual(exam.remaining_time, 900)
        self.assertIsNone(exam.finish_time)
        self.assertCountEqual(exam.testpaper.question_list.all(), questions)
        self.client.post(reverse('testee_start_practice', args=[exam.pk]))
        sheet = AnswerSheet.objects.get(exam=exam, user=self.student, is_tested=True)
        self.assertCountEqual(sheet.answer_set.values_list('question_id', flat=True),
                              [q.pk for q in questions])

    def test_random_reading_draws_a_subset_regardless_of_posted_filters(self):
        questions = {self.question(q_type=4, difficulty=2) for _ in range(15)}
        response = self.client.post(self.reading, {
            **self.random_form, 'question_type': '1', 'question_level': '10',
        })
        self.assertRedirects(response, reverse('testee_exam_list', args=[4]))
        picked = set(Exam.objects.get().testpaper.question_list.all())
        self.assertEqual(len(picked), 10)
        self.assertTrue(picked < questions)

    def test_random_listening_requires_audio_and_valid_choices_in_its_section(self):
        self.question(q_type=3)
        self.question(q_type=1)  # Missing audio
        self.question(q_type=2, q_file='draft.mp3', state=3)
        self.question(q_type=1, q_file='invalid.mp3', correct='AB')
        questions = [self.question(q_type=1, q_file=f'{i}.mp3') for i in range(9)]
        response = self.client.post(self.listening, self.random_form)
        self.assertContains(response, '只有 9 題')
        self.assertFalse(Exam.objects.exists())
        self.assertFalse(TestPaper.objects.exists())

        questions.append(self.question(q_type=2, q_file='conversation.mp3', difficulty=3))
        response = self.client.post(self.listening, self.random_form)
        self.assertRedirects(response, reverse('testee_exam_list', args=[3]))
        exam = Exam.objects.get(created_by=self.student, exam_type=3)
        self.assertIsNone(exam.remaining_time)
        self.assertCountEqual(exam.testpaper.question_list.all(), questions)
        start = self.client.post(reverse('testee_start_practice', args=[exam.pk]), follow=True)
        self.assertContains(start, 'id="question-audio"')

    def test_random_and_custom_forms_reject_invalid_settings(self):
        for fields in ({'question_num': '11'}, {'duration': '0'}, {'duration': '1000'},
                       {'practice_mode': 'unknown'}, {'practice_mode': 'custom'},
                       {'practice_mode': 'custom', 'question_type': '1', 'question_level': '10'}):
            with self.subTest(fields=fields):
                response = self.client.post(self.reading, {**self.random_form, **fields})
                self.assertEqual(response.status_code, 400)
        self.assertFalse(TestPaper.objects.exists())

    def test_original_custom_form_still_requires_type_and_difficulty(self):
        questions = [self.question(q_type=kind, difficulty=1) for kind in [3] * 3 + [4] * 3 + [5] * 4]
        form = {'question_num': '10', 'question_type': ['3', '4', '5'], 'question_level': '20'}
        self.assertContains(self.client.post(self.reading, form), '只有 0 題')
        response = self.client.post(self.reading, {**form, 'question_level': '10'})
        self.assertRedirects(response, reverse('testee_exam_list', args=[4]))
        self.assertCountEqual(Exam.objects.get().testpaper.question_list.all(), questions)


class PaperSaveTests(ExamWorkflowTests):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.paper = TestPaper.objects.create(name='Paper', is_testpaper=True)
        for kind, count in enumerate(QuestionTypeCounts.Exam.value[0], 1):
            questions = [Question.objects.create(q_type=kind, state=1) for _ in range(count)]
            cls.paper.question_list.add(*questions)
            Choice.objects.bulk_create([
                Choice(question=q, c_content=text, is_answer=text == 'A')
                for q in questions for text in 'ABCD'
            ])
        cls.url = reverse('testpaper_edit', args=[cls.paper.pk])

    def assert_paper(self, name, valid, count):
        self.paper.refresh_from_db()
        self.assertEqual((self.paper.name, self.paper.valid), (name, valid))
        self.assertEqual(set(self.paper.question_list.values_list('issued_freq', flat=True)), {count})

    def test_saving_renaming_and_reactivating_do_not_double_count(self):
        for name in ('Paper', 'Paper', 'Renamed'):
            self.client.post(self.url, {'testpaper_name': name})
            self.assert_paper(name, True, 1)
        for route in ('testpaper_valid', 'testpaper_unvalid', 'testpaper_valid'):
            self.client.post(reverse(route, args=[self.paper.pk]))
        self.assert_paper('Renamed', True, 1)

    def test_duplicate_name_leaves_every_question_unchanged(self):
        TestPaper.objects.create(name='Taken', is_testpaper=True)
        response = self.client.post(self.url, {'testpaper_name': 'Taken'})
        self.assertEqual(response.status_code, 302)
        self.assert_paper('Paper', False, 0)

    def test_interruption_after_writes_rolls_back_paper_and_counts(self):
        count_questions = exam_views._count_paper_questions

        def interrupt(paper, active):
            count_questions(paper, active)
            raise RuntimeError('interrupted')

        with patch('alcpt.exam._count_paper_questions', side_effect=interrupt):
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                self.client.post(self.url, {'testpaper_name': 'Renamed'})
        self.assert_paper('Paper', False, 0)

    def test_deleting_unused_paper_preserves_other_papers_counts(self):
        other = TestPaper.objects.create(name='Other', is_testpaper=True)
        other.question_list.add(*self.paper.question_list.all())
        for paper in (self.paper, other):
            self.client.post(reverse('testpaper_valid', args=[paper.pk]))
        self.assert_paper('Paper', True, 2)
        self.client.post(reverse('testpaper_delete', args=[other.pk]))
        self.assert_paper('Paper', True, 1)

    def test_both_activation_paths_check_answer_key_and_approval(self):
        question = self.paper.question_list.first()
        question.choice_set.update(is_answer=False)
        for state in (1, 6):
            if state == 6:
                question.choice_set.filter(c_content='A').update(is_answer=True)
                question.state = state
                question.save(update_fields=['state'])
            self.client.post(self.url, {'testpaper_name': 'Renamed'})
            self.client.post(reverse('testpaper_valid', args=[self.paper.pk]))
            self.assert_paper('Paper', False, 0)


class ExamResultsTests(ExamWorkflowTests):
    def setUp(self):
        super().setUp()
        self.a = self.account('A', name='Alice')
        self.b = self.account('B', name='Ben')
        group = Group.objects.create(name='Class', created_by=self.staff)
        group.member.add(self.b, self.a)
        paper = TestPaper.objects.create(name='Paper', valid=True, is_testpaper=True)
        paper.question_list.add(self.question())
        self.assertEqual(self.schedule(paper, group).status_code, 302)
        self.exam = Exam.objects.get()
        self.exam.start_time = timezone.now() - timedelta(minutes=5)
        self.exam.finish_time = timezone.now() + timedelta(minutes=5)
        self.exam.save()
        self.detail = reverse('exam_score_detail', args=[self.exam.pk])

    def start(self, user):
        self.login_as(user)
        self.client.post(reverse('testee_start_exam', args=[self.exam.pk]))
        return AnswerSheet.objects.get(exam=self.exam, user=user)

    def submit(self, sheet, selected):
        answer = sheet.answer_set.get()
        url = reverse('testee_answering', args=[self.exam.pk, answer.pk])
        self.assertEqual(self.client.post(url, {
            f'answer_{answer.pk}': selected, 'finish_after': '1',
        }).status_code, 302)

    def check_results(self, scores, counts):
        self.login_as(self.staff)
        with patch('alcpt.viewer.pyo.plot', return_value='chart') as plot:
            response = self.client.get(self.detail)
        context = response.context_data
        self.assertEqual({user.pk: score for user, score, _ in context['testeeData']}, scores)
        self.assertEqual([context[key] for key in ('testee_not_tested', 'qualified', 'unqualified')], counts)
        pie = next(call.args[0].data[0] for call in plot.call_args_list if call.args[0].data[0].type == 'pie')
        self.assertEqual(list(pie.values), counts)
        self.assertEqual(sum(context['score_ranges'].values()), sum(counts[1:]))
        listing = self.client.get(reverse('exam_score_list'))
        self.assertContains(listing, '✔', count=1 if not counts[0] else 0)
        return context['score_ranges']

    def test_in_progress_partial_and_all_submitted_include_zero_scores(self):
        b = self.start(self.b)
        self.check_results({self.a.pk: None, self.b.pk: None}, [2, 0, 0])
        self.login_as(self.b)
        self.submit(b, '2')
        self.check_results({self.a.pk: None, self.b.pk: 0}, [1, 0, 1])
        a = self.start(self.a)
        self.submit(a, '1')
        buckets = self.check_results({self.a.pk: 100, self.b.pk: 0}, [0, 1, 1])
        self.assertEqual((buckets['0-9'], buckets['90-100']), (1, 1))
        result = ExamResult.objects.get(exam=self.exam)
        self.assertEqual(result.not_tested_num, 0)
        self.assertEqual(result.range_times, list(buckets.values()))
        self.assertEqual(result.testee_score, [100, 0])
        self.exam.finish_time = timezone.now() - timedelta(seconds=1)
        self.exam.save(update_fields=['finish_time'])
        self.check_student(a, rank=1, pr=75, average=50)
        self.check_student(b, rank=2, pr=25, average=50)

    def check_student(self, sheet, rank, pr, average):
        self.login_as(sheet.user)
        with patch('alcpt.testee.pyo.plot', return_value='chart'):
            response = self.client.get(reverse('view_answersheet_content', args=[sheet.pk]))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        for label, value in [('本次測驗總平均', average), ('名次', rank), ('PR', pr)]:
            match = re.search(rf'{label}：</td>\s*<td[^>]*>([^<]*)</td>', html)
            self.assertIsNotNone(match, label)
            self.assertEqual(float(match.group(1)), value, label)

    def test_score_ranges_and_pass_mark_include_boundaries(self):
        scores = {}
        for score in (0, 9, 10, 59, 60, 89, 90, 100):
            user = self.account(f'student{score}')
            self.exam.testeeList.add(user)
            AnswerSheet.objects.create(exam=self.exam, user=user, score=score, is_tested=True, is_finished=True)
            scores[user.pk] = score
        scores.update({self.a.pk: None, self.b.pk: None})
        buckets = self.check_results(scores, [2, 4, 4])
        self.assertEqual(list(buckets.values()), [2, 1, 0, 0, 0, 1, 1, 0, 1, 2])

    def test_tied_scores_have_identical_rank_and_percentile(self):
        for user in (self.a, self.b):
            self.submit(self.start(user), '1')
        self.exam.finish_time = timezone.now() - timedelta(seconds=1)
        self.exam.save(update_fields=['finish_time'])
        for sheet in self.exam.answersheet_set.all():
            self.check_student(sheet, rank=1, pr=50, average=100)
