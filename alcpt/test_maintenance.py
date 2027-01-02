from datetime import datetime, timedelta, timezone as dt_timezone
from io import BytesIO, StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.messages import get_messages
from django.contrib.sessions.models import Session
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, CommandError
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from .cron import backup
from .definitions import UserType
from .email import reset_password_mail
from .models import (
    Achievement, AnswerSheet, Department, Exam, FriendMessage, Friendship, Group, Question, Report,
    ReportCategory, Student, TestPaper, UserAchievement, Word_library,
)
from .test_exam_workflows import ExamWorkflowTests
from .testee import request_achievement_signal


class StudentGradeTests(SimpleTestCase):
    def test_default_follows_taipei_new_year_without_restarting(self):
        before = datetime(2026, 12, 31, 15, 59, tzinfo=dt_timezone.utc)
        with timezone.override('UTC'), patch('django.utils.timezone.now') as now:
            now.return_value = before
            earlier = Student()
            self.assertEqual(earlier.grade, 115)
            now.return_value = before + timedelta(minutes=1)
            self.assertEqual(Student().grade, 116)
            self.assertEqual(earlier.grade, 115)
            self.assertEqual(Student(grade=111).grade, 111)


class DeploymentMigrationTests(SimpleTestCase):
    @patch('alcpt.management.commands.prepare_attempts.MigrationExecutor')
    def test_only_reviewed_forward_migrations_run_on_startup(self, factory):
        executor = factory.return_value
        attempts = ('alcpt', '0032_exam_attempt')
        grade = ('alcpt', '0033_alter_student_grade')
        for applied, expected in (([], [attempts, grade]), ([attempts], [grade]), ([attempts, grade], [])):
            with self.subTest(applied=applied):
                executor.reset_mock()
                executor.loader.applied_migrations = set(applied)
                plan = [(SimpleNamespace(app_label=app, name=name), False) for app, name in expected]
                executor.migration_plan.return_value = plan
                call_command('prepare_attempts', stdout=StringIO())
                if expected:
                    executor.migrate.assert_called_once_with([grade], plan=plan)
                else:
                    executor.migration_plan.assert_not_called()
                    executor.migrate.assert_not_called()

    @patch('alcpt.management.commands.prepare_attempts.MigrationExecutor')
    def test_rejects_rollback_or_unexpected_schema_change(self, factory):
        executor = factory.return_value
        executor.loader.applied_migrations = {('alcpt', '0032_exam_attempt')}
        for name, backwards in [('0033_alter_student_grade', True), ('0031_merge_audit_and_chat', False)]:
            with self.subTest(name=name, backwards=backwards):
                executor.migration_plan.return_value = [(SimpleNamespace(app_label='alcpt', name=name), backwards)]
                with self.assertRaisesMessage(CommandError, 'Unexpected migration plan'):
                    call_command('prepare_attempts')
                executor.migrate.assert_not_called()


class QuestionImportTests(ExamWorkflowTests):
    def upload(self, *rows):
        workbook = Workbook()
        workbook.active.append(['題幹', 'A', 'B', 'C', 'D', '答案', '題型', '難度'])
        for row in rows:
            workbook.active.append(row)
        buf = BytesIO()
        workbook.save(buf)
        return self.client.post(reverse('question_multiCreate'), {
            'questions_file': SimpleUploadedFile('questions.xlsx', buf.getvalue()),
        })

    def test_xlsx_import_creates_four_choices_and_preserves_numeric_options(self):
        response = self.upload(['測試', 0, 'two', 'three', 'four', 1, 3, 2],
                               ['Second', 'A', 'B', 'C', 'D', '4', 5, 1])
        self.assertEqual(response.status_code, 302)
        first = Question.objects.get(q_content='測試')
        self.assertEqual((first.state, first.difficulty, first.choice_set.count()), (6, 2, 4))
        self.assertEqual(first.choice_set.get(is_answer=True).c_content, '0')
        self.assertEqual(Question.objects.get(q_type=5).choice_set.get(is_answer=True).c_content, 'D')

    def test_bad_later_row_with_number_does_not_save_any_questions(self):
        for invalid in (['bad', 'a', 'b', '', 'd', 2, 3, 1], ['bad', 'a', 'b', 'c', 'd', 2.5, 3, 1],
                        ['bad', 'a', 'b', 'c', 'd', 2, 2, 1], ['bad', 'a', 'b', 'c', 'd', 2, 5, 4]):
            response = self.upload(['good', 'a', 'b', 'c', 'd', 2, 3, 1], invalid)
            self.assertIn('第 3 列', str(next(iter(get_messages(response.wsgi_request)))))
            self.assertFalse(Question.objects.exists())

    def test_corrupt_files_are_rejected(self):
        for ext in ('xlsx', 'xls', 'txt'):
            response = self.client.post(reverse('question_multiCreate'), {
                'questions_file': SimpleUploadedFile(f'bad.{ext}', b'not a workbook'),
            })
            self.assertRedirects(response, reverse('question_multiCreate'), fetch_redirect_response=False)
        self.assertFalse(Question.objects.exists())


class ScoreExportTests(ExamWorkflowTests):
    def setUp(self):
        super().setUp()
        self.start = timezone.localtime().replace(hour=1, minute=30, second=0, microsecond=0)
        self.exam = self.make_exam('中文測驗 A & B')
        self.other = self.make_exam('Other')
        self.hidden = self.make_exam('Private', public=False)
        self.excel = reverse('export_exam_list_excel')
        self.pdf = reverse('export_exam_list_pdf')

    def make_exam(self, name, public=True):
        return Exam.objects.create(name=name, exam_type=1, is_public=public, start_time=self.start,
                                   finish_time=self.start + timedelta(hours=1), duration=60)

    def workbook(self, **filters):
        response = self.client.get(self.excel, filters)
        self.assertEqual(response.status_code, 200)
        self.assertIn('.xlsx', response['Content-Disposition'])
        return load_workbook(BytesIO(response.content)).active

    def test_single_exam_only_has_registered_students_including_absent_and_zero(self):
        student = self.account('s01', name='=1+1')
        Student.objects.create(user=student, stu_id='00126000')
        self.exam.testeeList.add(student, self.account('s02', name='未考生'))
        AnswerSheet.objects.create(exam=self.exam, user=student, is_finished=True, is_tested=True, score=0)
        sheet = self.workbook(exam_id=self.exam.pk)
        self.assertEqual(sheet.max_row, 3)
        self.assertIn(0, list(sheet.values)[1])
        self.assertEqual(sheet['C2'].value, '00126000')
        self.assertIn('未交卷', list(sheet.values)[2])
        self.assertTrue(any(c.value == '=1+1' and c.data_type == 's' for c in sheet[2]))
        for url in (self.excel, self.pdf):
            for bad in (self.hidden.pk, 'bogus', '0'):
                self.assertIn(self.client.get(url, {'exam_id': bad}).status_code, (400, 404))

    def test_filtered_summary_and_navigation_preserve_sort_and_encoded_keyword(self):
        for n in range(21):
            self.make_exam(f'A & B {n}')
        filters = {'q': 'A & B', 'date': self.start.date().isoformat(), 'sort': 'start_asc'}
        listing = reverse('exam_score_list')
        first = self.client.get(listing, filters)
        self.assertNotContains(first, 'bound method')
        self.assertContains(first, 'page=2')
        self.assertContains(first, 'q=A+%26+B')
        self.assertContains(first, 'sort=start_asc')
        self.assertContains(self.client.get(listing, dict(filters, page=2)), '&laquo;')
        sheet = self.workbook(**filters, page=2)
        self.assertEqual(sheet.max_row, 23)
        self.assertTrue(all('A & B' in row[0] for row in list(sheet.values)[1:]))
        for url in (listing, self.excel, self.pdf):
            self.assertEqual(self.client.get(url, {'date': '2026-02-31'}).status_code, 400)

    def test_downloadable_pdf_for_list_and_single_exam(self):
        for params in ({'q': '中文'}, {'exam_id': self.exam.pk}):
            response = self.client.get(self.pdf, params)
            self.assertEqual(response['Content-Type'], 'application/pdf')
            self.assertIn('.pdf', response['Content-Disposition'])
            self.assertTrue(response.content.startswith(b'%PDF-'))
            self.assertTrue(response.content.rstrip().endswith(b'%%EOF'))


class ReportAndAccountTests(ExamWorkflowTests):
    def setUp(self):
        super().setUp()
        self.user = self.account('member', name='Member')
        self.login_as(self.user)

    def test_expired_category_preserves_input_and_question_state(self):
        category = ReportCategory.objects.create(name='問題')
        deleted = category.pk
        category.delete()
        question = self.question()
        for url in (reverse('report'), reverse('report_question', args=[question.pk])):
            for invalid in (deleted, '', 'wrong'):
                response = self.client.post(url, {'category': invalid, 'supplement_note': '保留內容'})
                self.assertContains(response, '保留內容', status_code=400)
        question.refresh_from_db()
        self.assertEqual(question.state, 1)
        self.assertFalse(Report.objects.exists())

    def test_question_report_is_atomic_and_repeat_does_not_duplicate(self):
        question = self.question()
        url = reverse('report_question', args=[question.pk])
        data = {'category': ReportCategory.objects.create(name='題目錯誤').pk, 'supplement_note': '請查核'}
        with patch('alcpt.models.Report.save', side_effect=RuntimeError('interrupted')):
            with self.assertRaises(RuntimeError):
                self.client.post(url, data)
        question.refresh_from_db()
        self.assertEqual(question.state, 1)
        for _ in range(2):
            self.assertEqual(self.client.post(url, data).status_code, 302)
        question.refresh_from_db()
        self.assertEqual(question.state, 4)
        self.assertEqual(Report.objects.filter(question=question).count(), 1)
        self.assertEqual(self.client.post(reverse('report'), data).status_code, 302)
        self.assertEqual(Report.objects.filter(question=None).count(), 1)

    def test_profile_links_to_verified_email_change(self):
        response = self.client.get(reverse('profile_edit'))
        self.assertNotContains(response, 'name="email"')
        self.assertContains(response, reverse('email_setting'))

    def test_polling_does_not_renew_session_but_explicit_activity_does(self):
        key = self.client.session.session_key
        before = (timezone.now() + timedelta(minutes=2)).replace(microsecond=0)
        Session.objects.filter(pk=key).update(expire_date=before)
        for url in ('chat_alerts', 'friend_presence'):
            self.client.get(reverse(url))
            self.assertEqual(Session.objects.get(pk=key).expire_date, before)
        self.client.post(reverse('renew_session'))
        self.assertGreater(Session.objects.get(pk=key).expire_date, before)

    @override_settings(SESSION_REFRESH_ON_ACTIVITY=True)
    def test_automatic_read_receipt_does_not_renew_session_but_sending_a_message_does(self):
        pair = Friendship.objects.create(first=self.staff, second=self.user, sender=self.staff, accepted=True)
        message = FriendMessage.objects.create(friendship=pair, sender=self.staff, body='Hello')
        url = reverse('friend_chat', args=[pair.pk])
        key = self.client.session.session_key
        before = (timezone.now() + timedelta(minutes=2)).replace(microsecond=0)
        Session.objects.filter(pk=key).update(expire_date=before)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(self.client.post(url, {'seen': message.pk}).json()['seen'])
        self.assertEqual(Session.objects.get(pk=key).expire_date, before)
        self.assertEqual(self.client.post(url, {'body': 'Hi'}).status_code, 201)
        self.assertGreater(Session.objects.get(pk=key).expire_date, before)

    @override_settings(GMAIL_API_ENABLED=True)
    @patch('alcpt.email.gmail_access', return_value='fake')
    @patch('alcpt.email.send_gmail')
    def test_password_reset_uses_configured_gmail_sender(self, sender, access):
        reset_password_mail(self.user.reg_id, self.user.email)
        sender.assert_called_once()
        self.assertEqual(sender.call_args.kwargs['recipient'], self.user.email)

    def test_achievement_acceptance_is_idempotent_and_only_counts_finished_work(self):
        achievement = Achievement.objects.create(name='Reading', level=1, category=4, completion=1, point=10)
        exam = Exam.objects.create(name='Practice', exam_type=4)
        sheet = AnswerSheet.objects.create(user=self.user, exam=exam)
        url = reverse('accept_achievement', args=[achievement.pk, achievement.category])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        criteria = dict(user=self.user, achievement=achievement)
        self.assertFalse(UserAchievement.objects.get(**criteria).unlock)
        AnswerSheet.objects.filter(pk=sheet.pk).update(is_tested=True, is_finished=True, score=90)
        for _ in range(2):
            self.assertEqual(self.client.post(url).status_code, 302)
        self.assertTrue(UserAchievement.objects.get(**criteria).unlock)
        self.user.refresh_from_db()
        self.assertEqual(self.user.experience, 10)
        with self.assertRaises(IntegrityError), transaction.atomic():
            UserAchievement.objects.create(**criteria)

    def test_available_achievement_has_post_form_and_higher_levels_are_blocked(self):
        visible = Achievement.objects.create(name='Reading', level=1, category=4, completion=1)
        locked = Achievement.objects.create(name='Advanced', level=2, category=3, completion=1)
        visible_url = reverse('accept_achievement', args=[visible.pk, visible.category])
        locked_url = reverse('accept_achievement', args=[locked.pk, locked.category])
        page = self.client.get(reverse('testee_achievement_list'))
        self.assertContains(page, f'<form method="post" action="{visible_url}">')
        self.assertNotContains(page, locked_url)
        self.assertEqual(self.client.post(locked_url).status_code, 404)
        self.assertEqual(self.client.post(reverse('accept_achievement', args=[visible.pk, 3])).status_code, 404)
        self.assertFalse(UserAchievement.objects.filter(user=self.user).exists())

    def test_repeated_submission_signal_awards_each_eligible_achievement_once(self):
        for category in (4, 7, 3):
            goal = Achievement.objects.create(name=f'Goal {category}', level=1, category=category,
                                              completion=1, point=100)
            UserAchievement.objects.get_or_create(achievement=goal, user=self.user)
        exam = Exam.objects.create(name='Practice', exam_type=4)
        AnswerSheet.objects.create(user=self.user, exam=exam, is_tested=True, is_finished=True, score=30)
        for _ in range(2):
            request_achievement_signal.send(sender=AnswerSheet, user=self.user.pk, exam_type=4)
        self.user.refresh_from_db()
        self.assertEqual((self.user.experience, self.user.level), (200, 2))
        unlocked = UserAchievement.objects.filter(user=self.user, unlock=True)
        self.assertCountEqual(unlocked.values_list('achievement__category', flat=True), [4, 7])

    def test_rates_with_and_without_answers(self):
        question = self.question()
        exam = Exam.objects.create(name='Stats')
        self.assertEqual((question.correct_rate, exam.correct_rate), (0, 0))
        question.q_time, question.q_correct_time = 4, 3
        AnswerSheet.objects.create(user=self.user, exam=exam, is_finished=True, is_tested=True, score=80)
        AnswerSheet.objects.create(user=self.staff, exam=exam)
        self.assertEqual((question.correct_rate, exam.correct_rate), (75, 80))

    def test_group_paging_handles_missing_page(self):
        self.login_as(self.staff)
        group = Group.objects.create(name='Classroom', created_by=self.staff)
        for route in ('testee_group_member_list', 'testee_group_edit'):
            for page in ('bad', '2'):
                self.assertEqual(self.client.get(reverse(route, args=[group.pk]), {'page': page}).status_code, 200)


class ManagementFormTests(ExamWorkflowTests):
    def setUp(self):
        super().setUp()
        self.staff.privilege |= UserType.SystemManager.value[0]
        self.staff.save(update_fields=['privilege'])

    def test_forms_do_not_reference_missing_handlers(self):
        for route in ('testee_group_create', 'testpaper_create', 'exam_create', 'word_library_create'):
            with self.subTest(route=route):
                page = self.client.get(reverse(route))
                for handler in ('data_unique(', 'unique_name(', 'unique_english(', 'unique_chinese('):
                    self.assertNotContains(page, handler)

    def test_unit_rename_rejects_blanks_and_collisions_and_saves_trimmed_name(self):
        unit = Department.objects.create(name='外語系')
        Department.objects.create(name='資工系')
        url = reverse('unit_edit', args=['department', unit.name])
        self.assertContains(self.client.get(url), 'javascript/user/unit_edit.js')
        for value in (' ', '資工系'):
            self.assertRedirects(self.client.post(url, {'name': value}), url, fetch_redirect_response=False)
            unit.refresh_from_db()
            self.assertEqual(unit.name, '外語系')
        self.assertRedirects(self.client.post(url, {'name': ' 英文系 '}), reverse('unit_list'),
                             fetch_redirect_response=False)
        unit.refresh_from_db()
        self.assertEqual(unit.name, '英文系')

    def test_word_edit_prefills_current_translation_and_rejects_duplicate(self):
        word = Word_library.objects.create(words='study', translations='學習')
        Word_library.objects.create(words='learn', translations='學習')
        url = reverse('word_library_edit', args=[word.words, word.translations])
        page = self.client.get(url)
        self.assertContains(page, 'value="study"')
        self.assertContains(page, 'value="學習"')
        self.assertEqual(self.client.post(url, {'word_english': 'learn', 'word_chinese': '研讀'}).status_code, 302)
        word.refresh_from_db()
        self.assertEqual((word.words, word.translations), ('study', '學習'))

    def test_duplicate_testpaper_returns_a_response(self):
        TestPaper.objects.create(name='Paper')
        url = reverse('testpaper_create')
        self.assertRedirects(self.client.post(url, {'testpaper_name': 'Paper'}), url)
        self.assertEqual(TestPaper.objects.count(), 1)

    def test_duplicate_group_does_not_create_another_record(self):
        Group.objects.create(name='班級', created_by=self.staff)
        response = self.client.post(reverse('testee_group_create'), {'group_name': '班級'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Group.objects.count(), 1)

    def test_exam_edit_preserves_local_time_and_rejects_duplicate_name(self):
        start = (timezone.localtime() + timedelta(days=2)).replace(hour=9, minute=5, second=0, microsecond=0)
        paper = TestPaper.objects.create(name='Paper', is_testpaper=True, valid=True)
        paper.question_list.add(self.question())
        exam = Exam.objects.create(name='First', is_public=True, testpaper=paper, start_time=start, duration=40)
        Exam.objects.create(name='Other')
        url = reverse('exam_edit', args=[exam.pk])
        page = self.client.get(url)
        for value in (start.date().isoformat(), 9, 5):
            self.assertContains(page, f'value="{value}" selected>')
        data = {'start_time_date': start.date().isoformat(), 'start_time_hour': '9', 'start_time_minute': '5',
                'duration': '40', 'selected_testpaper': paper.pk, 'exam_name': 'Other'}
        self.assertRedirects(self.client.post(url, data), url, fetch_redirect_response=False)
        exam.refresh_from_db()
        self.assertEqual(exam.name, 'First')
        data['exam_name'] = 'Renamed'
        self.assertRedirects(self.client.post(url, data), reverse('exam_list'), fetch_redirect_response=False)
        exam.refresh_from_db()
        self.assertEqual((exam.name, exam.start_time), ('Renamed', start))


class BackupTests(SimpleTestCase):
    @patch('alcpt.cron.management.call_command')
    def test_cleaning_is_opt_in(self, run):
        for clean in (False, True):
            with self.settings(DBBACKUP_AUTO_CLEAN=clean):
                backup()
                run.assert_called_with('dbbackup', clean=clean)

    @override_settings(DBBACKUP_ALERT_EMAIL='admin@example.test')
    @patch('alcpt.cron.send_account_mail')
    @patch('alcpt.cron.management.call_command', side_effect=RuntimeError('backup failed'))
    def test_failed_backup_alerts_and_propagates_error(self, run, send):
        with self.assertLogs('alcpt.cron', level='ERROR'), self.assertRaises(RuntimeError):
            backup()
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0], 'admin@example.test')
