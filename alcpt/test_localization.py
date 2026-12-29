"""Bilingual pages, including controls that only appear with real rows or dialogs."""

from html.parser import HTMLParser

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils.translation import override

from .mfa import MFA_SESSION_VERIFIED
from .models import Department, Proclamation, Question, Squadron, Student, User, Word_library


class InterfaceText(HTMLParser):
    """Read interface copy and labels, excluding fonts, comments and language choices."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.ignore = None

    def handle_starttag(self, tag, attrs):
        if tag in ('style', 'script'):
            self.ignore = tag
        for name, value in attrs:
            if value and name in ('aria-label', 'title', 'alt', 'placeholder', 'data-label', 'data-confirm'):
                self.parts.append(value)

    def handle_endtag(self, tag):
        if tag == self.ignore:
            self.ignore = None

    def handle_data(self, text):
        if not self.ignore and text.strip() not in ('繁體中文', 'English'):
            self.parts.append(text.strip())


class LocalizationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            reg_id='reader', name='Reader', privilege=63, identity=2, mfa_enabled=True,
            email='reader@example.test', email_is_verified=True,
        )
        Student.objects.create(
            user=cls.user, stu_id='000123', year_level=2,
            department=Department.objects.create(name='資管系'),
            squadron=Squadron.objects.create(name='學生一中隊'),
        )

    def sign_in(self):
        self.client.force_login(self.user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        self.user.browser = session.session_key
        self.user.save(update_fields=['browser'])

    def check_pages(self, pages):
        for path, english, chinese in pages:
            for language, expected in [('en-us', english), ('zh', chinese)]:
                with self.subTest(path=path, language=language):
                    response = self.client.get(f'/{language}/{path}')
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers['Content-Language'], language)
                    self.assertContains(response, f'class="site-brand" href="/{language}/"')
                    parser = InterfaceText()
                    parser.feed(response.content.decode())
                    self.assertIn(expected, ' '.join(parser.parts))
                    if language == 'en-us':
                        self.assertNotRegex(' '.join(parser.parts), '[一-龥]')

    def test_homepage_links_and_legacy_bookmarks_keep_language(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = 'en-us'
        self.assertContains(self.client.get('/', HTTP_ACCEPT_LANGUAGE='zh-TW'), 'Latest news')
        for code, title in [('zh', '最新消息'), ('en-us', 'Latest news')]:
            with override(code):
                self.assertEqual(reverse('Homepage'), f'/{code}/')
            root = self.client.get(f'/{code}/?page=2')
            self.assertContains(root, 'id="dashboard-title"')
            self.assertContains(root, title)
            self.assertContains(root, f'href="/{code}/accounts/login/"')
            self.assertContains(self.client.get(f'/{code}/about'), f'href="/{code}/"')
            self.assertRedirects(self.client.get(f'/{code}/proclamation?page=2'), f'/{code}/?page=2')

    def test_guest_forms(self):
        self.check_pages([
            ('accounts/login/', 'Verification code', '驗證碼'),
            ('accounts/register/', '1st Student Squadron', '學生一中隊'),
        ])

    def test_member_and_management_pages(self):
        self.sign_in()
        Proclamation.objects.create(title='Reminder', text='Starts today', is_public=True, is_pinned=True)
        Word_library.objects.create(words='study', translations='learn')
        for state in (1, 6):
            question = Question.objects.create(q_type=3, q_content='Practice', state=state, created_by=self.user)
            question.favorite.add(self.user)
        self.check_pages([
            ('', 'Start practice', '開始練習'),
            ('testee/exam/favorite_question_list', 'Listening/QA', '聽力/問答'),
            ('testee/word_library', 'Delete word', '刪除單字'),
            ('accounts/profile', 'Information Management', '資管系'),
            ('accounts/edit', 'Crop preview', '裁切預覽'),
            ('proclamation/notification_center', 'Delete selected notifications', '刪除勾選通知'),
            ('report/list', 'Report a problem', '新增問題回報'),
            ('reg_online_list', 'Registration List & Online Status', '註冊名單'),
            ('user/create', 'Question Bank Operator', '題庫操作員'),
            ('user/multiCreate', 'Start in row 1', '請從第一列開始填寫'),
            ('user/unit_list/', 'Administrator password', '管理員密碼'),
            ('user/achievement/create', 'Achievement category', '成就類別'),
            ('proclamation/manage', 'Unpublish', '下架'),
            ('proclamation/create', 'Announcement title', '公告標題'),
            ('mail/compose/', 'Email subject', '主旨'),
            ('question', 'Reading/Grammar', '閱讀/文法'),
            ('operator', 'Reading/Grammar', '閱讀/文法'),
        ])

    def test_translating_controls_preserves_authored_content(self):
        self.sign_in()
        Proclamation.objects.create(title='班級活動', text='明天見', is_public=True)
        Proclamation.objects.create(title='收到好友邀請', recipient=self.user,
                                    audience='friend_req', created_by=self.user)
        Proclamation.objects.create(title='收到好友邀請', text='原文', recipient=self.user)
        Word_library.objects.create(words='study', translations='學習')
        self.assertContains(self.client.get('/en-us/'), '班級活動')
        self.assertContains(self.client.get('/en-us/testee/word_library'), '學習')
        center = self.client.get('/en-us/proclamation/notification_center')
        self.assertContains(center, 'Reader sent you a friend request.')
        self.assertContains(center, '收到好友邀請')
        self.assertContains(center, '原文')
        self.assertContains(self.client.get('/zh/proclamation/notification_center'), '選取 收到好友邀請')

    def test_preview_and_validation_use_request_language(self):
        self.sign_in()
        path = '/en-us/mail/compose/'
        self.assertContains(self.client.post(path), 'Enter a single-line subject', status_code=400)
        self.assertContains(self.client.post('/en-us/proclamation/create'),
                            'Enter a single-line title', status_code=400)
        preview = self.client.post(path, dict(
            subject='課程', body='明天見', action='preview', scope='selected', accounts=['reader'],
        ))
        self.assertContains(preview, 'Confirm email delivery')
        self.assertContains(preview, '明天見')
        self.assertContains(preview, 'Accounts skipped: 0')
