from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from .definitions import ExamType
from .managerfuncs.practicemanager import availability
from .models import AnswerSheet, Exam, ExamAttempt, TestPaper as Paper
from .settlement import settle_due
from .test_exam_workflows import ExamWorkflowTests


class AttemptTests(ExamWorkflowTests):
    def setUp(self):
        self.student = self.account('candidate')
        self.login_as(self.student)
        self.question1 = self.question(correct='B')
        paper = Paper.objects.create(name='Frozen')
        paper.question_list.add(self.question1)
        self.exam = Exam.objects.create(name='Timed', testpaper=paper, exam_type=4,
                                        created_by=self.student, remaining_time=90)
        self.start = reverse('testee_start_practice', args=[self.exam.pk])
        self.url = self.client.post(self.start).url
        self.sheet = AnswerSheet.objects.get(exam=self.exam)
        self.answer = self.sheet.answer_set.get()
        self.submit = reverse('submit_answersheet', args=[self.exam.pk])
        self.review = reverse('view_answersheet_content', args=[self.sheet.pk])

    def save(self, selected, expected=-1):
        return self.client.post(self.url, {
            'autosave': '1', 'expected': expected, f'answer_{self.answer.pk}': selected,
        })

    def expire(self):
        Exam.objects.filter(pk=self.exam.pk).update(finish_time=timezone.now()-timedelta(seconds=1))

    def test_practice_actions_follow_the_individual_sheet(self):
        listing = reverse('testee_exam_list', args=[4])
        settle = reverse('testee_settle_exam', args=[self.exam.pk])
        other = Exam.objects.create(name='Not started', created_by=self.student, exam_type=4,
                                    testpaper=self.exam.testpaper)
        response = self.client.get(listing)
        self.assertContains(response, reverse('testee_start_practice', args=[other.pk]))
        self.assertNotContains(response, reverse('testee_settle_exam', args=[other.pk]))
        self.assertContains(response, self.start, count=1)
        buttons = ' '.join(response.content.decode().split())
        self.assertEqual(buttons.count('</i> 繼續 </button>'), 1)
        self.assertContains(response, f'action="{settle}"', count=1)
        self.assertContains(response, 'data-confirm="確定要交卷嗎？')
        self.assertContains(response, 'onsubmit="return confirm(this.dataset.confirm)"')
        self.assertIn('</i> 交卷 </button>', buttons)
        self.assertNotContains(response, reverse('testee_start_exam', args=[self.exam.pk]))
        self.assertContains(self.client.get(self.url), f'data-url="{listing}"')
        self.sheet.refresh_from_db()
        self.assertFalse(self.sheet.is_finished)

    def test_expired_practice_only_offers_settlement_then_no_action(self):
        listing = reverse('testee_exam_list', args=[4])
        settle = reverse('testee_settle_exam', args=[self.exam.pk])
        self.save(2)
        self.expire()
        response = self.client.get(listing)
        self.assertNotContains(response, self.start)
        self.assertContains(response, f'formaction="{settle}"')
        self.assertContains(response, '結算已儲存答案')
        self.client.post(settle)
        self.sheet.refresh_from_db()
        self.assertEqual(self.sheet.score, 100)
        response = self.client.get(listing)
        self.assertNotContains(response, settle)
        self.assertNotContains(response, self.start)

    def test_autosave_reselection_conflicts_and_server_deadline(self):
        self.assertEqual(self.save(2).json()['saved'], 2)
        self.assertEqual(self.save(2).status_code, 200)
        self.assertEqual(self.save(3, 2).status_code, 200)
        self.assertEqual(self.save(1, 2).status_code, 409)
        stale = self.client.post(self.url, {f'answer_{self.answer.pk}': 1, 'expected': 2, 'finish_after': 1})
        self.assertRedirects(stale, self.url, fetch_redirect_response=False)
        self.sheet.refresh_from_db()
        self.assertFalse(self.sheet.is_finished)
        self.assertEqual(self.save(5, 3).status_code, 400)
        remaining = self.client.get(self.url, {'clock': 1}).json()['remaining']
        self.assertTrue(0 < remaining <= 90000)
        self.expire()
        self.assertEqual(self.client.get(self.url, {'clock': 1}).json()['remaining'], 0)
        self.assertEqual(self.save(1, 3).status_code, 400)
        self.answer.refresh_from_db()
        self.assertEqual(self.answer.selected, 3)

    def test_frozen_version_grading_review_and_return(self):
        self.question1.q_content = 'New content'
        self.question1.save()
        self.question1.choice_set.update(c_content='Revised', is_answer=False)
        self.client.post(self.start)
        self.assertEqual(ExamAttempt.objects.count(), 1)
        self.assertContains(self.client.get(self.url), 'Example')
        self.assertEqual(self.save(2).status_code, 200)
        self.client.post(self.submit)
        self.sheet.refresh_from_db()
        self.assertEqual(self.sheet.score, 100)
        page = self.client.get(self.review)
        self.assertContains(page, '<li>B</li>')
        self.assertNotContains(page, 'Revised')
        self.assertNotContains(page, '此為舊版答案卷')
        self.assertContains(page, reverse('testee_score_list', args=[4]), count=2)
        self.assertEqual(self.save(3, 2).status_code, 302)

    def test_expiry_idempotent_and_never_regrades_or_enrolls_legacy(self):
        self.save(2)
        self.assertEqual(settle_due(), 0)
        legacy = AnswerSheet.objects.create(exam=self.exam, user=self.staff, is_tested=True)
        legacy.answer_set.create(question=self.question1, selected=2)
        self.expire()
        self.assertEqual(settle_due(), 1)
        self.assertEqual(settle_due(), 0)
        self.client.post(self.submit)
        self.sheet.refresh_from_db()
        self.assertEqual(self.sheet.score, 100)
        legacy.refresh_from_db()
        self.assertFalse(legacy.is_finished)
        self.assertIsNone(legacy.score)
        self.question1.refresh_from_db()
        self.assertEqual(self.question1.q_time, 1)

    def test_legacy_warning_and_listening_return(self):
        self.sheet.attempt.delete()
        Exam.objects.filter(pk=self.exam.pk).update(exam_type=3)
        AnswerSheet.objects.filter(pk=self.sheet.pk).update(score=42, is_finished=True)
        page = self.client.get(self.review)
        self.assertContains(page, '此為舊版答案卷')
        self.assertContains(page, reverse('testee_score_list', args=[3]), count=2)
        self.sheet.refresh_from_db()
        self.assertEqual(self.sheet.score, 42)

    def test_order_on_start_and_review(self):
        self.exam.testpaper.question_list.add(self.question(), self.question())
        other = Exam.objects.create(name='Other', created_by=self.student, exam_type=4,
                                    testpaper=self.exam.testpaper)
        url = self.client.post(reverse('testee_start_practice', args=[other.pk])).url
        sheet = AnswerSheet.objects.get(exam=other)
        ids = list(sheet.answer_set.order_by('pk').values_list('pk', flat=True))
        html = " ".join(self.client.get(url).content.decode().split())
        offsets = [html.index(f'data-answer-id="{pk}" data-selected') for pk in ids]
        self.assertEqual(offsets, sorted(offsets))
        self.client.post(reverse('submit_answersheet', args=[other.pk]))
        response = self.client.get(reverse('view_answersheet_content', args=[sheet.pk]))
        self.assertEqual(response.status_code, 200)
        review = response.content.decode()
        links = [reverse('favorite_question', args=[a.question_id, sheet.pk])
                 for a in sheet.answer_set.order_by('pk')]
        offsets = [review.index(link) for link in links]
        self.assertEqual(offsets, sorted(offsets))

    def test_practice_limits_match_eligible_pools(self):
        self.question(q_type=1, difficulty=1)
        self.question(q_type=1, difficulty=1, q_file='question_files/a.mp3')
        self.question(q_type=2, difficulty=2, correct='AB', q_file='question_files/b.mp3')
        self.assertEqual(availability(ExamType.Listening), {
            'levels': {'1': {'1': 1}, '2': {}, '3': {}}, 'total': 1})
        page = self.client.get(reverse('testee_practice_create', args=['listening']))
        self.assertContains(page, 'data-pools=')
