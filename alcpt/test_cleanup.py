"""Regression checks for the shared question list, answer review and cleanup."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier

from django.conf import settings
from django.contrib.staticfiles import finders
from django.db import connection, connections
from django.test import Client, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from .definitions import UserType
from .managerfuncs import testmanager
from .mfa import MFA_SESSION_VERIFIED
from .models import (
    Achievement, Answer, AnswerSheet, ChatRoom, Choice, Classroom, Exam,
    ExamResult, Forum, Question, RoomMessage, ScoreRecord, User,
)
from .test_exam_workflows import ExamWorkflowTests


class ReviewTests(ExamWorkflowTests):
    def setUp(self):
        super().setUp()
        self.student = self.account('review')
        self.login_as(self.student)

    def graded_exam(self, size):
        exam = Exam.objects.create(name=f'Exam {size}', exam_type=1, is_public=True,
                                   finish_time=timezone.now() - timedelta(minutes=1))
        exam.testeeList.add(self.student)
        sheet = AnswerSheet.objects.create(user=self.student, exam=exam, is_tested=True,
                                           is_finished=True, score=100)
        questions = [Question.objects.create(q_content=f'Item {i}', q_type=3, state=1)
                     for i in range(size)]
        Choice.objects.bulk_create([
            Choice(question=q, c_content=label, is_answer=(label == 'A'))
            for q in questions for label in 'ABCD'
        ])
        Answer.objects.bulk_create([Answer(answer_sheet=sheet, question=q, selected=1) for q in questions])
        return sheet, questions

    def test_review_query_count_is_independent_of_sheet_length(self):
        counts = []
        for size in (10, 100):
            sheet, questions = self.graded_exam(size)
            questions[0].favorite.add(self.student)
            Question.objects.filter(pk=questions[0].pk).update(in_forum=True)
            Forum.objects.create(f_creator=self.student, f_question=questions[0],
                                 f_content=f'Comment {size}!', data_time=timezone.now())
            with CaptureQueriesContext(connection) as queries:
                response = self.client.get(reverse('view_answersheet_content', args=[sheet.pk]))
            counts.append(len(queries))
            self.assertContains(response, f'Comment {size}!', count=1)
            for index in (0, 1):
                link = reverse('favorite_question', args=[questions[index].pk, sheet.pk])
                icon = 'fas' if index == 0 else 'far'
                self.assertContains(response, f'href="{link}"><i class="{icon} fa-heart"', count=1)
            self.assertContains(response, '<li>A</li>', count=size)
            if size == 100:
                self.assertNotContains(response, 'Comment 10!')
        self.assertLessEqual(counts[1], counts[0] + 2)
        self.assertLess(counts[1], 30)
        forum = self.client.get(reverse('forum'))
        self.assertContains(forum, 'Comment 10!', count=1)
        self.assertContains(forum, 'Comment 100!', count=1)

    def test_charts_share_one_local_cached_script(self):
        sheet, _ = self.graded_exam(1)
        script = reverse('plotly_js')
        for user, route, pk, plots in (
            (self.student, 'testee_score_list', 1, 2),
            (self.student, 'view_answersheet_content', sheet.pk, 1),
            (self.staff, 'exam_score_detail', sheet.exam_id, 2),
        ):
            self.login_as(user)
            response = self.client.get(reverse(route, args=[pk]))
            self.assertContains(response, f'src="{script}"', count=1)
            self.assertContains(response, 'Plotly.newPlot(', count=plots)
            self.assertLess(len(response.content), 200_000)
        js = self.client.get(script)
        self.assertEqual(js.status_code, 200)
        self.assertIn('javascript', js['Content-Type'])
        self.assertIn('max-age=', js['Cache-Control'])
        self.assertIn(b'Plotly', js.content)

    def test_choice_positions_match_across_answering_grading_review_and_retries(self):
        exam = Exam.objects.create(name='Choice order', exam_type=4, created_by=self.student,
                                   is_started=True, finish_time=timezone.now() + timedelta(hours=1))
        sheet = AnswerSheet.objects.create(user=self.student, exam=exam, is_tested=True)
        question = Question.objects.create(q_type=3, state=1, q_content='Order')
        for label in ('Zulu', 'Alpha', 'Delta', 'Charlie'):
            Choice.objects.create(question=question, c_content=label, is_answer=label == 'Alpha')
        answer = Answer.objects.create(answer_sheet=sheet, question=question)
        url = reverse('testee_answering', args=[exam.pk, answer.pk])
        html = self.client.get(url).content.decode()
        self.assertLess(html.index('<span>Zulu</span>'), html.index('<span>Alpha</span>'))
        self.assertIsNone(question.choice_at(-1))
        self.assertIsNone(question.choice_at(5))
        for position in ('2', '1'):
            response = self.client.post(url, {f'answer_{answer.pk}': position, 'finish_after': '1'})
            self.assertEqual(response.status_code, 302)
        for route in ('submit_answersheet', 'testee_settle_exam'):
            self.assertEqual(self.client.post(reverse(route, args=[exam.pk])).status_code, 302)
        answer.refresh_from_db()
        question.refresh_from_db()
        sheet.refresh_from_db()
        self.assertEqual((answer.selected, sheet.score, question.q_time, question.q_correct_time), (2, 100, 1, 1))
        review = self.client.get(reverse('view_answersheet_content', args=[sheet.pk]))
        self.assertContains(review, 'class="fa fa-check" style="color: green; font-size: 25px;')
        self.assertContains(review, '<li>Alpha</li>', count=1)
        self.assertEqual(ScoreRecord.objects.get(user=self.student).qualified_times, 1)


class CleanupWorkflowTests(ExamWorkflowTests):
    def test_sampling_respects_counts_difficulty_and_existing_choices(self):
        grammar = [self.question(q_type=3) for _ in range(3)]
        phrase = self.question(q_type=4)
        self.question(q_type=3)  # Different difficulty
        self.question(q_type=5)  # Unrequested section
        Question.objects.filter(pk__in=[q.pk for q in grammar + [phrase]]).update(difficulty=1)
        with self.assertNumQueries(1):
            picked = testmanager.random_select([0, 0, 2, 1, 0], difficulty=1)
        self.assertEqual([q.q_type for q in picked], [3, 3, 4])
        self.assertEqual(len(set(picked[:2])), 2)
        self.assertTrue(set(picked[:2]) <= set(grammar))
        paper = testmanager.create_testpaper('Partial', self.staff, 1)
        paper.question_list.add(grammar[0])
        self.assertEqual(testmanager.auto_pick(paper, 3, 1), 2)
        self.assertEqual(testmanager.auto_pick(paper, 3, 1), 0)
        self.assertCountEqual(paper.question_list.all(), grammar)

    def test_shared_search_keeps_each_role_and_favorites_separate(self):
        approved = self.question(state=1)
        draft = self.question(state=6)
        for q, text in ((approved, 'Unique approved'), (draft, 'Unique draft')):
            q.q_content = text
            q.save(update_fields=['q_content'])
        student = self.account('search')
        approved.favorite.add(student)
        for user, name, present, absent in (
            (self.staff, 'tbmanager_question_list', approved, draft),
            (self.staff, 'tboperator_question_list', draft, approved),
            (student, 'favorite_question_list', approved, draft),
        ):
            self.login_as(user)
            route = reverse(name)
            response = self.client.get(route, {'question_content': 'Unique', 'question_type': 3})
            self.assertContains(response, present.q_content)
            self.assertNotContains(response, absent.q_content)
            self.assertEqual(self.client.get(route, {'question_content': 'Unique', 'question_type': 99}).status_code, 200)

    def test_new_achievement_validates_before_writing_and_handles_duplicates(self):
        self.login_as(self.account('goals', privilege=UserType.SystemManager.value[0]))
        data = dict(name='Starter', key='Intro', category=4, description='Start', point=50, level=1, completion=1)
        url = reverse('achievement_create')
        self.assertEqual(self.client.post(url, dict(data, point='wrong')).status_code, 302)
        self.assertFalse(Achievement.objects.exists())
        self.assertRedirects(self.client.post(url, data), reverse('achievement_list'), fetch_redirect_response=False)
        self.assertRedirects(self.client.post(url, data), url, fetch_redirect_response=False)
        self.assertEqual(Achievement.objects.get().level, 1)

    def test_only_last_private_member_archives_group_without_deleting_messages(self):
        a, b = self.account('groupa'), self.account('groupb')
        room = ChatRoom.objects.create(name='Group')
        room.members.add(a, b)
        msg = RoomMessage.objects.create(sender=a, room=room, body='Retain this message')
        classroom = Classroom.objects.create(manager=self.staff, name='Class')
        class_room = ChatRoom.objects.create(classroom=classroom)
        for user in (a, b):
            self.login_as(user)
            self.assertEqual(self.client.post(reverse('community'), {'action': 'leave_group', 'group': room.pk}).status_code, 302)
            room.refresh_from_db()
            self.assertEqual(room.archived_at is not None, user == b)
            self.assertEqual(self.client.get(reverse('room_chat', args=[room.pk])).status_code, 404)
        self.assertTrue(RoomMessage.objects.filter(pk=msg.pk, room=room).exists())
        self.login_as(self.staff)
        self.assertEqual(self.client.post(reverse('community'), {'action': 'leave_group', 'group': class_room.pk}).status_code, 404)
        class_room.refresh_from_db()
        self.assertIsNone(class_room.archived_at)

    def test_consolidated_assets_are_resolvable_without_duplicate_sources(self):
        for name in ('javascript/header.js', 'javascript/filter_table.js', 'javascript/exam/TableFilter.min.js',
                     'javascript/registration/edit_profile.js', 'css/loginstyle.css', 'css/testee/answering.css',
                     'bootstrap/css/bootstrap.min.css', 'fontawesome/css/all.min.css'):
            paths = finders.find(name, find_all=True)
            self.assertEqual([Path(p) for p in paths], [Path(settings.BASE_DIR) / 'static' / name])


@skipUnlessDBFeature('has_select_for_update')
@override_settings(SESSION_REFRESH_ON_ACTIVITY=False)
class ConcurrentSubmissionTests(TransactionTestCase):
    def test_two_simultaneous_submits_only_grade_once(self):
        student = ExamWorkflowTests.account('concurrent')
        exam = Exam.objects.create(name='Simultaneous', exam_type=1, is_public=True, is_started=True,
                                   start_time=timezone.now() - timedelta(minutes=5),
                                   finish_time=timezone.now() + timedelta(minutes=5))
        exam.testeeList.add(student)
        sheet = AnswerSheet.objects.create(exam=exam, user=student, is_tested=True)
        question = Question.objects.create(q_content='Example', q_type=3, state=1)
        for label in 'ABCD':
            Choice.objects.create(question=question, c_content=label, is_answer=label == 'B')
        Answer.objects.create(answer_sheet=sheet, question=question, selected=2)
        self.client.force_login(student)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        User.objects.filter(pk=student.pk).update(browser=session.session_key)
        barrier = Barrier(2)

        def submit(route):
            try:
                client = Client()
                client.cookies.update(self.client.cookies)
                barrier.wait(timeout=10)
                return client.post(reverse(route, args=[exam.pk])).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(submit, ('submit_answersheet', 'testee_settle_exam')))
        self.assertEqual(responses, [302, 302])
        question.refresh_from_db()
        sheet.refresh_from_db()
        self.assertEqual((sheet.score, question.q_time, question.q_correct_time), (100, 1, 1))
        self.assertEqual(ExamResult.objects.get(exam=exam).tested, 1)
