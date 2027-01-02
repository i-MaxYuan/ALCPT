"""Checks for deployable assets and files shared by question revisions."""

from contextlib import closing
from datetime import timedelta
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, CommandError
from django.template import engines
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from jinja2 import nodes
from PIL import Image

from .forms import AchievementForm
from .managerfuncs.tboperator import delete_question
from .models import Answer, AnswerSheet, Exam, Question, TestPaper as Paper
from .test_exam_workflows import ExamWorkflowTests


class StaticFileTests(SimpleTestCase):
    def test_bundled_recordings_have_content(self):
        folder = Path(settings.BASE_DIR) / 'media' / 'question_files'
        self.assertTrue((folder / 'question_174.mp3').is_file())
        self.assertEqual([f.name for f in folder.glob('*.mp3') if f.stat().st_size == 0], [])

    def test_static_paths_have_one_source(self):
        sources = {}
        for finder in finders.get_finders():
            for name, storage in finder.list(['CVS', '.*', '*~']):
                path = str(Path(getattr(storage, 'prefix', '') or '') / name)
                self.assertNotIn(path, sources, f'Duplicate static file: {path}')
                sources[path] = storage

    def test_template_assets_exist(self):
        env = engines['jinja2'].env
        root = Path(settings.BASE_DIR) / 'templates'
        names = set()
        for template in root.rglob('*.html'):
            tree = env.parse(template.read_text(encoding='utf-8'))
            for call in tree.find_all(nodes.Call):
                if isinstance(call.node, nodes.Name) and call.node.name == 'static':
                    if call.args and isinstance(call.args[0], nodes.Const):
                        names.add(call.args[0].value.lstrip('/'))
        self.assertFalse(sorted(name for name in names if not finders.find(name)))


class DocumentTests(TransactionTestCase):
    def test_favicon_and_manual(self):
        self.assertRedirects(self.client.get('/favicon.ico'), '/static/logo/favicon.ico',
                             fetch_redirect_response=False)
        self.assertTrue(finders.find('logo/favicon.ico'))
        with closing(self.client.get(reverse('Download_OM_pdf'))) as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn('ALCPT-Operation-Manual.pdf', response['Content-Disposition'])
            self.assertTrue(next(iter(response.streaming_content)).startswith(b'%PDF-'))
        with patch('alcpt.views.finders.find', return_value=None):
            self.assertEqual(self.client.get(reverse('Download_OM_pdf')).status_code, 404)


class UploadTests(ExamWorkflowTests):
    def test_empty_audio_rejected_before_creating_a_draft_or_writing_a_file(self):
        storage = Question._meta.get_field('q_file').storage
        with patch.object(storage, 'save') as save:
            response = self.client.post(reverse('question_create', args=['listening']), {
                'question_type': '1', 'question_difficulty': '1',
                'choice1': 'A', 'choice2': 'B', 'choice3': 'C', 'choice4': 'D',
                'question_file': SimpleUploadedFile('empty.mp3', b'', content_type='audio/mpeg'),
            })
        self.assertContains(response, '空檔', status_code=400)
        self.assertFalse(Question.objects.exists())
        save.assert_not_called()

    def test_audio_audit_reports_missing_and_empty_files_without_changing_questions(self):
        storage = Question._meta.get_field('q_file').storage
        self.question(q_type=1)
        self.question(q_type=2, q_file='empty.mp3')
        self.question(q_type=1, q_file='missing.mp3')
        self.question(q_type=1, q_file='shared.mp3')
        self.question(q_type=2, q_file='shared.mp3')
        self.question(q_type=3)
        output = StringIO()
        with patch.object(storage, 'size', side_effect=[0, FileNotFoundError(), 100]) as size:
            with self.assertRaisesMessage(CommandError, '3 題需要檢查音檔'):
                call_command('check_question_audio', stdout=output)
        self.assertEqual(size.call_count, 3)
        self.assertEqual(Question.objects.count(), 6)
        for issue in ('未指定音檔', '空檔', '找不到檔案'):
            self.assertIn(issue, output.getvalue())

    def test_audio_audit_distinguishes_storage_errors(self):
        storage = Question._meta.get_field('q_file').storage
        self.question(q_type=1, q_file='private.mp3')
        with patch.object(storage, 'size', side_effect=PermissionError()):
            with self.assertRaisesMessage(CommandError, '儲存設定與權限'):
                call_command('check_question_audio')

    @override_settings(RENDER_EPHEMERAL_MEDIA=True)
    def test_render_requires_persistent_storage_for_uploads(self):
        image = BytesIO()
        Image.new('RGB', (2, 2)).save(image, format='PNG')
        form = AchievementForm({}, {'trophy': SimpleUploadedFile('t.png', image.getvalue())})
        self.assertIn('R2', str(form.errors['trophy']))
        response = self.client.post(reverse('question_create', args=['listening']), {
            'question_type': '1', 'question_difficulty': '1',
            'choice1': 'A', 'choice2': 'B', 'choice3': 'C', 'choice4': 'D',
            'question_file': SimpleUploadedFile('test.mp3', b'audio'),
        })
        self.assertContains(response, 'R2', status_code=503)
        self.assertFalse(Question.objects.exists())

    def test_delete_recording_only_after_last_reference_commits(self):
        original = self.question(q_type=1, q_file='question_files/test.mp3')
        copy = self.question(q_type=1, q_file=original.q_file.name)
        with patch.object(original.q_file.storage, 'delete') as delete:
            with self.captureOnCommitCallbacks(execute=True):
                delete_question(copy)
            delete.assert_not_called()
            with self.captureOnCommitCallbacks(execute=True):
                delete_question(original)
                delete.assert_not_called()
            delete.assert_called_once_with('question_files/test.mp3')

    def test_missing_audio_does_not_break_existing_paper_or_answer_page(self):
        question = self.question(q_type=1)
        paper = Paper.objects.create(name='Audio')
        paper.question_list.add(question)
        self.assertContains(self.client.get(reverse('view_testpaper_content', args=[paper.pk])),
                            '缺少聽力音檔')
        student = self.account('student')
        self.login_as(student)
        exam = Exam.objects.create(name='Audio', exam_type=4, created_by=student,
                                   is_started=True, finish_time=timezone.now() + timedelta(hours=1))
        sheet = AnswerSheet.objects.create(user=student, exam=exam, is_tested=True)
        answer = Answer.objects.create(answer_sheet=sheet, question=question)
        self.assertContains(self.client.get(reverse('testee_answering', args=[exam.pk, answer.pk])),
                            '這題缺少音檔')
