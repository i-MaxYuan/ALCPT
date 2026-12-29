from django.contrib.auth.hashers import make_password
from django.test import TestCase, SimpleTestCase, override_settings
from unittest.mock import patch
from urllib.parse import urlparse
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from alcpt.mfa import (
    MFA_PENDING_NEXT,
    MFA_PENDING_STARTED_AT,
    MFA_PENDING_USER_ID,
    MFA_REMEMBER_COOKIE,
    MFA_SESSION_VERIFIED,
    backup_code_count,
    encode_backup_codes,
    generate_totp_secret,
    get_totp,
    verify_mfa_code,
)
from alcpt.models import MfaRememberedDevice, User
from alcpt.models import EmailToken
from alcpt.email import issue_token, inspect_token, redeem_token


class CommunityShareCodeTests(TestCase):
    def test_codes_are_bound_to_type_and_cannot_be_modified(self):
        from alcpt.community import code_id, share_code
        pk = User.objects.create_user(reg_id='code-test', password='test-password').pk
        friend = share_code('friend', pk)
        self.assertEqual(len(friend), 8)
        self.assertEqual(share_code('friend', pk), friend)
        self.assertEqual(code_id('friend', friend.lower()), pk)
        from alcpt.models import Classroom
        from django.core import signing
        cls = Classroom.objects.create(name='Sample', manager_id=pk)
        room = share_code('room', cls.pk)
        self.assertEqual(len(room), 6)
        self.assertEqual(share_code('room', cls.pk), room)
        self.assertEqual(code_id('room', signing.dumps(cls.pk, salt='community-room')), cls.pk)
        self.assertEqual(code_id('friend', friend), pk)
        self.assertEqual(code_id('room', room.lower()), cls.pk)
        self.assertIsNone(code_id('room', friend))
        self.assertIsNone(code_id('friend', friend + 'x'))


class OnlineStatusTests(TestCase):
    def test_online_status_tracks_live_session_and_logout(self):
        from django.contrib.sessions.backends.db import SessionStore
        from alcpt.online_status import users_with_online_status
        user = User.objects.create_user(reg_id='online-status-test', password='test-password')
        session = SessionStore()
        session.create()
        user.browser = session.session_key
        user.save(update_fields=['browser'])
        self.assertTrue(users_with_online_status().get(pk=user.pk).is_online)
        session.delete()
        self.assertFalse(users_with_online_status().get(pk=user.pk).is_online)


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'email-tests'}})
class EmailTokenTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.user = User.objects.create_user(reg_id='email-token-user', email='old@example.test', password='old-password')

    def test_reset_token_is_single_use_and_route_resolves(self):
        from django.urls import resolve
        token = issue_token(self.user, 'reset')
        self.assertEqual(resolve('/accounts/password/reset/' + token).url_name, 'password_reset')
        self.assertEqual(redeem_token(token, 'reset').user_id, self.user.pk)
        self.assertIsNone(redeem_token(token, 'reset'))

    def test_new_request_invalidates_old_token_and_expiry_is_enforced(self):
        old = issue_token(self.user, 'reset')
        new = issue_token(self.user, 'reset')
        self.assertIsNone(inspect_token(old, 'reset'))
        self.assertIsNotNone(inspect_token(new, 'reset'))
        EmailToken.objects.filter(user=self.user, kind='reset', used_at__isnull=True).update(expires_at=timezone.now() - timezone.timedelta(seconds=1))
        self.assertIsNone(inspect_token(new, 'reset'))

    def test_verification_keeps_existing_email_until_redeemed(self):
        from django.urls import resolve
        token = issue_token(self.user, 'verify', 'new@example.test')
        self.assertEqual(resolve('/email_verification_done/' + token).url_name, 'verify_done')
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'old@example.test')
        self.assertEqual(redeem_token(token, 'verify').pending_email, 'new@example.test')

    @override_settings(GMAIL_API_ENABLED=True, GMAIL_CLIENT_ID='client', GMAIL_CLIENT_SECRET='secret',
                       GMAIL_REFRESH_TOKEN='refresh', SITE_URL='https://alcpt.onrender.com')
    @patch('alcpt.email.urllib3.request', autospec=True)
    def test_gmail_verification(self, post):
        from base64 import urlsafe_b64decode
        from email import message_from_bytes, policy
        self.user.mfa_enabled = True
        self.user.save(update_fields=['mfa_enabled'])
        self.client.force_login(self.user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        post.return_value.status = 200
        post.return_value.json.side_effect = [{'access_token': 'access'}, {'id': 'test'}]
        self.client.post('/zh/email_verification', {'action': 'verify_current'})
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer access')
        raw = urlsafe_b64decode(post.call_args.kwargs['json']['raw'])
        msg = message_from_bytes(raw, policy=policy.default)
        self.assertEqual(msg['From'].addresses[0].addr_spec, 'mcndumisctf@gmail.com')
        self.assertEqual(msg['To'], 'old@example.test')
        text = msg.get_body(('plain',)).get_content()
        link = next(line for line in text.splitlines() if line.startswith('https://'))
        self.assertEqual(urlparse(link).hostname, 'alcpt.onrender.com')
        self.client.get(urlparse(link).path)
        self.user.refresh_from_db()
        self.assertTrue(self.user.email_is_verified)

    @patch('alcpt.email.urllib3.request', autospec=True)
    def test_gmail_stops_on_auth_failure(self, post):
        from alcpt.email import send_gmail_verification
        post.return_value.status = 400
        with self.assertRaisesRegex(RuntimeError, 'Gmail OAuth failed'):
            send_gmail_verification('old@example.test', 'test', 'text', '<p>text</p>')
        self.assertEqual(post.call_count, 1)

    def test_anonymous_email_setting_redirects_to_login(self):
        response = self.client.get('/email_setting')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response['Location'])

    def test_get_verification_cannot_change_email(self):
        self.user.mfa_enabled = True
        self.user.save(update_fields=['mfa_enabled'])
        self.client.force_login(self.user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        response = self.client.get('/email_verification', {'verified_email': 'attacker@example.test'})
        self.assertEqual(response.status_code, 405)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'old@example.test')

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend')
    def test_verify_current_email_sends_to_existing_address(self):
        self.user.mfa_enabled = True
        self.user.save(update_fields=['mfa_enabled'])
        self.client.force_login(self.user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        with patch('alcpt.registration.email_verified', return_value=1) as send:
            response = self.client.post('/email_verification', {'action': 'verify_current'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(send.call_args.args[1], 'old@example.test')
        self.user.refresh_from_db()
        self.assertFalse(self.user.email_is_verified)

    def test_forget_password_same_response_for_unknown_account_and_smtp_failure(self):
        with patch('alcpt.registration.reset_password_mail', side_effect=RuntimeError('smtp down')):
            known = self.client.post('/accounts/password/forget', {'reg_id': self.user.reg_id, 'email': self.user.email})
        unknown = self.client.post('/accounts/password/forget', {'reg_id': 'unknown', 'email': 'unknown@example.test'})
        self.assertEqual(known.status_code, 302)
        self.assertEqual(known['Location'], unknown['Location'])
        self.assertEqual(unknown.status_code, 302)

    def test_forget_password_limits_mail_to_five_requests(self):
        with patch('alcpt.registration.reset_password_mail') as send:
            responses = [self.client.post('/accounts/password/forget', {'reg_id': self.user.reg_id, 'email': self.user.email}) for _ in range(6)]
        self.assertEqual(send.call_count, 5)
        self.assertTrue(all(response.status_code == 302 for response in responses))

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_email_link_allows_password_reset_once(self):
        response = self.client.post('/accounts/password/forget', {
            'reg_id': self.user.reg_id, 'email': self.user.email,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        url = next(line for line in mail.outbox[0].body.splitlines() if line.startswith('http'))
        path = urlparse(url).path
        self.assertEqual(self.client.get(path).status_code, 200)
        response = self.client.post(path, {
            'new_password': 'CorrectHorseBatteryStaple42!',
            'verification_password': 'CorrectHorseBatteryStaple42!',
        })
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('CorrectHorseBatteryStaple42!'))
        self.assertEqual(self.client.get(path).status_code, 302)


class MfaSecurityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            reg_id='mfa-test-user', email='mfa@example.test', email_is_verified=True, password='old-password'
        )
        self.user.mfa_enabled = True
        self.user.mfa_totp_secret = generate_totp_secret()
        self.user.save(update_fields=['mfa_enabled', 'mfa_totp_secret'])

    def password_login(self, user=None, password='old-password'):
        from captcha.models import CaptchaStore

        captcha = CaptchaStore.objects.create(challenge='test', response='test')
        return self.client.post('/zh/accounts/login/', {
            'reg_id': (user or self.user).reg_id, 'password': password,
            'captcha_0': captcha.hashkey, 'captcha_1': captcha.response,
            'next': '/en-us/community/',
        })

    def verify_and_logout(self, remember=True):
        self.assertRedirects(self.password_login(), '/zh/accounts/mfa/verify')
        data = {'code': get_totp(self.user.mfa_totp_secret).now()}
        if remember:
            data['remember_device'] = 'on'
        verified = self.client.post('/zh/accounts/mfa/verify', data)
        self.assertRedirects(verified, '/en-us/community/')
        self.assertEqual(MFA_REMEMBER_COOKIE in verified.cookies, remember)
        self.client.get('/zh/accounts/logout/')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_trusted_browser_skips_challenge_only_after_password_login(self):
        self.verify_and_logout()
        device = MfaRememberedDevice.objects.get(user=self.user)
        self.assertRedirects(self.password_login(password='wrong'), '/zh/accounts/login/')
        self.assertNotIn('_auth_user_id', self.client.session)
        login = self.password_login()
        self.assertRedirects(login, '/en-us/community/')
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)
        self.assertTrue(self.client.session[MFA_SESSION_VERIFIED])
        self.assertNotIn(MFA_PENDING_USER_ID, self.client.session)
        self.assertNotIn(MFA_REMEMBER_COOKIE, login.cookies)
        self.assertEqual(MfaRememberedDevice.objects.get(user=self.user).expires_at, device.expires_at)

        self.client.post(reverse('mfa_remove_remembered_device', args=[device.pk]))
        self.client.get('/zh/accounts/logout/')
        self.assertRedirects(self.password_login(), '/zh/accounts/mfa/verify')

    def test_untrusted_browser_requires_mfa_again(self):
        self.verify_and_logout(remember=False)
        self.assertRedirects(self.password_login(), '/zh/accounts/mfa/verify')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_trust_is_account_specific_and_requires_valid_unexpired_cookie(self):
        self.verify_and_logout()
        other = User.objects.create_user(reg_id='another-account', password='old-password', mfa_enabled=True)
        self.assertRedirects(self.password_login(other), '/zh/accounts/mfa/verify')
        self.assertEqual(self.client.session[MFA_PENDING_USER_ID], other.pk)
        original = self.client.cookies[MFA_REMEMBER_COOKIE].value
        self.client.cookies[MFA_REMEMBER_COOKIE] = original + 'x'
        self.assertRedirects(self.password_login(), '/zh/accounts/mfa/verify')
        self.client.cookies[MFA_REMEMBER_COOKIE] = original
        MfaRememberedDevice.objects.filter(user=self.user).update(expires_at=timezone.now())
        self.assertRedirects(self.password_login(), '/zh/accounts/mfa/verify')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_backup_code_is_single_use(self):
        self.user.mfa_backup_codes = encode_backup_codes(['ABCDE-23456'])
        self.user.save(update_fields=['mfa_backup_codes'])

        self.assertEqual(verify_mfa_code(self.user, 'ABCDE-23456'), 'backup')
        self.assertEqual(backup_code_count(self.user), 0)
        self.assertIsNone(verify_mfa_code(self.user, 'ABCDE-23456'))

    def test_mfa_challenge_logs_in_only_after_valid_code(self):
        session = self.client.session
        session[MFA_PENDING_USER_ID] = self.user.pk
        session[MFA_PENDING_NEXT] = '/'
        session[MFA_PENDING_STARTED_AT] = timezone.now().timestamp()
        session.save()

        challenge = self.client.get(reverse('mfa_verify'))
        self.assertContains(challenge, 'verify-code-cells')
        self.assertContains(challenge, 'id="code-mode"')
        self.assertContains(challenge, 'name="remember_device"')
        invalid = self.client.post(reverse('mfa_verify'), {'code': '000000'})
        self.assertRedirects(invalid, reverse('mfa_verify'))
        self.assertNotIn('_auth_user_id', self.client.session)

        valid_code = get_totp(self.user.mfa_totp_secret).now()
        valid = self.client.post(reverse('mfa_verify'), {'code': valid_code})
        self.assertRedirects(valid, '/')
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)
        self.assertTrue(self.client.session[MFA_SESSION_VERIFIED])

    def test_password_change_requires_mfa_and_revokes_remembered_devices(self):
        MfaRememberedDevice.objects.create(
            user=self.user,
            selector='selector-for-test',
            token_hash=make_password('token'),
            expires_at=timezone.now() + timezone.timedelta(days=1),
        )
        self.client.force_login(self.user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()

        missing_code = self.client.post(reverse('password_change'), {
            'old_password': 'old-password',
            'new_password': 'new-password',
            'verification_password': 'new-password',
        })
        self.assertRedirects(missing_code, reverse('password_change'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('old-password'))

        changed = self.client.post(reverse('password_change'), {
            'old_password': 'old-password',
            'mfa_code': get_totp(self.user.mfa_totp_secret).now(),
            'new_password': 'new-password',
            'verification_password': 'new-password',
        })
        self.assertRedirects(changed, reverse('login'))
        self.assertEqual(MfaRememberedDevice.objects.filter(user=self.user).count(), 0)


@override_settings(GMAIL_API_ENABLED=True, GMAIL_CLIENT_ID='test', GMAIL_CLIENT_SECRET='test',
                   GMAIL_REFRESH_TOKEN='test', EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
class DispatchTests(SimpleTestCase):
    @patch('alcpt.email.urllib3.request', autospec=True)
    def test_private_messages_and_announcement(self, post):
        from alcpt.proclamation import dispatch_sender, mail_enabled
        from base64 import urlsafe_b64decode
        from email import message_from_bytes, policy
        self.assertTrue(mail_enabled())
        post.return_value.status = 200
        post.return_value.json.side_effect = [{'access_token': 'test'}, {'id': '1'}, {'id': '2'}, {'id': '3'}]
        people = ['a@example.test', 'b@example.test']
        with dispatch_sender() as send:
            for address in people:
                self.assertEqual(send('主旨', '內容', recipient=address), 1)
            self.assertEqual(send('公告', '內容', bcc=people), 1)
        self.assertEqual(post.call_count, 4)
        sent = [message_from_bytes(urlsafe_b64decode(c.kwargs['json']['raw']), policy=policy.default)
                for c in post.call_args_list[1:]]
        self.assertEqual([str(m['To']) for m in sent[:2]], people)
        self.assertIsNone(sent[2]['To'])
        self.assertEqual(str(sent[2]['Bcc']), ', '.join(people))

    @override_settings(GMAIL_REFRESH_TOKEN='604799')
    def test_expiry_is_not_a_refresh_token(self):
        from alcpt.proclamation import mail_enabled
        self.assertFalse(mail_enabled())


class FriendChatTests(TestCase):
    def test_latest_conversation_first(self):
        from alcpt.models import Friendship, FriendMessage
        me, a, b, c = [User.objects.create_user(reg_id='order'+x, email='order'+x+'@example.test', email_is_verified=True, mfa_enabled=True) for x in 'mabc']
        self.client.force_login(me)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        first, second, silent = [Friendship.objects.create(first=me, second=u, sender=me, accepted=True)
                                 for u in (a, b, c)]
        def check_order(x, y):
            expected = [x.pk, y.pk, c.pk]
            self.assertEqual(self.client.get(reverse('friend_presence')).json()['order'], expected)
            html = self.client.get(reverse('community')).content.decode()
            positions = [html.index(f'data-person="{pk}"') for pk in expected]
            self.assertEqual(positions, sorted(positions))
        FriendMessage.objects.create(friendship=second, sender=b, body='Hello')
        FriendMessage.objects.create(friendship=first, sender=me, body='Hi')
        check_order(a, b)
        FriendMessage.objects.create(friendship=second, sender=b, body='Hello again')
        check_order(b, a)

    def test_private_chat(self):
        from alcpt.models import Friendship
        a,b,c = [User.objects.create_user(reg_id='chat'+x, email='chat'+x+'@example.test', email_is_verified=True, mfa_enabled=True) for x in 'abc']
        def login(user):
            self.client.force_login(user)
            session = self.client.session
            session[MFA_SESSION_VERIFIED] = True
            session.save()
        pair = Friendship.objects.create(first=a, second=b, sender=a)
        path = reverse('friend_chat', args=[pair.pk])
        a.photo = 'photos/chat-a.png'
        a.save(update_fields=['photo'])
        avatar = a.avatar_url
        login(b)
        self.assertEqual(self.client.get(avatar).status_code, 403)
        login(a)
        self.assertEqual(self.client.post(path, {'body':'Hi'}).status_code, 404)
        pair.accepted = True
        pair.save()
        self.assertContains(self.client.get(reverse('community')), 'friend-chat.js')
        self.assertEqual(self.client.post(path, {'body':'  '}).status_code, 400)
        self.assertEqual(self.client.post(path, {'body':'Hi'}).status_code, 201)
        login(c)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(path, {'body':'Hi'}).status_code, 404)
        login(b)
        page = self.client.get(reverse('classrooms'))
        self.assertContains(page, '我的班級')
        self.assertContains(page, 'id="quick-chat"', count=1)
        self.assertContains(page, 'id="friend-dialog"', count=1)
        roster = reverse('friend_presence') + '?contacts=1'
        contacts = self.client.get(roster).json()['contacts']
        self.assertEqual(contacts[0]['avatar'], avatar)
        self.assertContains(self.client.get(reverse('community')), f'src="{avatar}"')
        self.assertEqual(self.client.get(reverse('user_cover', args=[a.pk])).status_code, 403)
        from django.http import HttpResponse
        with patch('alcpt.system._stored_image', return_value=HttpResponse(b'photo')):
            self.assertEqual(self.client.get(avatar).content, b'photo')
        self.assertEqual([(x['id'], x['url']) for x in contacts], [(a.pk, path)])
        alerts = reverse('chat_alerts')
        self.assertEqual(self.client.get(alerts).json()['alerts'][0]['sender'], a.pk)
        msg = self.client.get(path).json()['messages'][0]
        self.assertTrue(self.client.post(path, {'seen':msg['id']}).json()['seen'])
        self.assertEqual(self.client.get(alerts).json()['alerts'], [])
        self.assertEqual(msg['body'], 'Hi')
        self.assertFalse(msg['mine'])
        self.assertEqual(self.client.post(path, {'body':'你好'}).status_code, 201)
        latest = self.client.get(path, {'after':msg['id']}).json()['messages']
        self.assertEqual([m['body'] for m in latest], ['你好'])
        self.assertEqual(self.client.get(path, {'before':latest[0]['id']}).json()['messages'], [msg])
        self.assertEqual(self.client.get(reverse('friend_presence')).json(), {'online': [], 'order': [a.pk]})
        pair.blocked = True
        pair.save()
        self.assertEqual(self.client.get(avatar).status_code, 403)
        self.assertEqual(self.client.get(roster).json()['contacts'], [])
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(path, {'body':'Hi'}).status_code, 404)


class UserListTests(TestCase):
    def test_email_account_links_render_for_manager(self):
        from django.urls import resolve
        manager = User.objects.create_user(reg_id='manager', privilege=32, email='manager'+'@example.test', email_is_verified=True, mfa_enabled=True)
        account = 'student+test@example.com'
        from datetime import datetime, timezone as tz
        from alcpt.models import Proclamation
        student = User.objects.create_user(reg_id=account, photo='photos/student.png', last_login=datetime(2026, 12, 21, 19, 34, tzinfo=tz.utc))
        Proclamation.objects.create(recipient=manager, title='Notice title', text='Notice body', is_read=False)
        self.client.force_login(manager)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        manager.browser = session.session_key
        manager.save(update_fields=['browser'])
        response = self.client.get('/zh/user/list')
        self.assertContains(response, account)
        self.assertContains(response, f'src="{student.avatar_url}"')
        self.assertContains(response, f'src="{manager.avatar_url}"')
        self.assertContains(response, '2026/12/22 03:34')
        self.assertContains(response, 'notice-card is-unread')
        self.assertContains(response, 'Notice body')
        own = self.client.get('/zh/user/view_profile')
        self.assertContains(own, 'profile-view-card')
        self.assertContains(own, reverse('profile_edit'))
        viewed = self.client.get(reverse('view_profile', args=[account]))
        self.assertContains(viewed, 'profile-view-card')
        self.assertContains(viewed, student.avatar_url)
        self.assertContains(viewed, reverse('user_edit', args=[account]))
        self.assertNotContains(viewed, '驗證信箱')
        for route in ('view_profile', 'user_edit', 'user_del', 'view_testee_info'):
            args = [1, account] if route == 'view_testee_info' else [account]
            url = reverse(route, args=args)
            self.assertEqual(resolve(url).kwargs['reg_id'], account)


class HeaderLanguageTests(TestCase):
    def test_taipei_time_and_traditional_chinese(self):
        from datetime import datetime, timezone
        from django.template import engines

        stamp = datetime(2026, 12, 31, 16, 5, tzinfo=timezone.utc)
        template = engines['jinja2'].from_string("{{ (stamp|localtime).strftime('%Y/%m/%d %H:%M') }}")
        self.assertEqual(template.render({'stamp': stamp}), '2027/01/01 00:05')
        self.assertContains(self.client.get('/zh/about'), 'lang="zh-Hant-TW"')

    def test_about_sidebar_tracks_language_for_guests_and_all_roles(self):
        import re

        def sidebar(code):
            response = self.client.get(f'/{code}/about')
            self.assertEqual(response.status_code, 200)
            return response.content.decode().split('<nav id="sidebar"', 1)[1].split('</nav>', 1)[0]

        self.assertIn('Download PDF', sidebar('en-us'))
        self.assertIn('離線下載', sidebar('zh'))
        user = User.objects.create_user(reg_id='menu-language', privilege=63, email='menu-language'+'@example.test', email_is_verified=True, mfa_enabled=True)
        self.client.force_login(user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        for code in ('en-us', 'zh', 'en-us'):
            menu = sidebar(code)
            if code == 'zh':
                for label in ('好友聊天', '我的班級', '題庫管理員', '題庫操作員', '成績檢閱'):
                    self.assertIn(label, menu)
            else:
                self.assertNotRegex(menu, re.compile('[一-龥]'))
                for label in ('Friend Chat', 'My Classes', 'Question Bank Manager',
                              'Question Bank Operator', 'View Scores', 'Manage Announcements'):
                    self.assertIn(label, menu)


    def test_label_tracks_page_language(self):
        user = User.objects.create_user(reg_id='language', email='language'+'@example.test', email_is_verified=True, mfa_enabled=True)
        self.client.force_login(user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        for code, label in [('zh', '繁體中文'), ('en-us', 'English'), ('zh', '繁體中文')]:
            response = self.client.get(f'/{code}/community/')
            self.assertContains(response, f'fa-globe" aria-hidden="true"></i><span>{label}</span>')


@override_settings(GMAIL_API_ENABLED=True, GMAIL_CLIENT_ID='test', GMAIL_CLIENT_SECRET='test',
                   GMAIL_REFRESH_TOKEN='test')
@patch('alcpt.email.urllib3.request')
class ComposeMailTests(TestCase):
    def setUp(self):
        manager = User.objects.create_user(reg_id='manager', privilege=32, email='manager'+'@example.test', email_is_verified=True, mfa_enabled=True)
        self.client.force_login(manager)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        manager.browser = session.session_key
        manager.save(update_fields=["browser"])
        for name in ('alice', 'bob', 'pending-user', 'invalid-user'):
            User.objects.create_user(reg_id=name, email='bad' if name == 'invalid-user' else name+'@example.org',
                                     email_is_verified=name != 'pending-user')
        self.path = '/zh/mail/compose/'
        self.data = dict(subject='測試', body='第一行\r\n第二行', scope='selected', accounts=['alice', 'bob'])

    def field(self, response, name):
        import re
        return re.search(f'name="{name}" value="([^"]+)"', response.content.decode()).group(1)

    def test_preview_multiple(self, post):
        page = self.client.get(self.path)
        self.assertContains(page, 'id="account-list" role="region"')
        self.assertContains(page, 'value="alice"')
        self.assertNotContains(page, 'pending-user')
        self.assertNotContains(page, 'invalid-user')
        preview = self.client.post(self.path, dict(self.data, action='preview'))
        self.assertContains(preview, 'name="accounts"', count=2)
        post.return_value.status = 200
        post.return_value.json.side_effect = [{'access_token': 'test'}, {'id': '1'}, {'id': '2'}]
        data = dict(self.data, action='send', token=self.field(preview, 'token'))
        result = self.client.post(self.path, data, follow=True)
        self.assertContains(result, '郵件寄送結果')
        self.client.post(self.path, data)
        self.assertEqual(post.call_count, 3)

    def test_direct_rechecks_verification(self, post):
        token = self.field(self.client.get(self.path), 'send_token')
        User.objects.filter(reg_id__in=self.data['accounts']).update(email_is_verified=False)
        result = self.client.post(self.path, dict(self.data, action='send_direct', send_token=token))
        self.assertContains(result, '沒有可寄送', status_code=400)
        post.assert_not_called()

    def test_interrupted_batch_is_not_reported_as_success(self, post):
        preview = self.client.post(self.path, dict(self.data, action='preview'))
        post.return_value.status = 200
        post.return_value.json.side_effect = [{'access_token': 'test'}, {'id': '1'}, OSError()]
        data = dict(self.data, action='send', token=self.field(preview, 'token'))
        result = self.client.post(self.path, data, follow=True)
        self.assertContains(result, '寄送中止，部分結果未確認')
        self.client.post(self.path, data)
        self.assertEqual(post.call_count, 3)

    def test_expired_grant(self, post):
        token = self.field(self.client.get(self.path), 'send_token')
        post.return_value.status = 400
        post.return_value.json.return_value = {'error': 'invalid_grant'}
        result = self.client.post(self.path, dict(self.data, action='send_direct', send_token=token), follow=True)
        self.assertContains(result, 'GMAIL_REFRESH_TOKEN')


class OnlineListAccessTests(TestCase):
    paths = ('/zh/reg_online_list', '/en-us/reg_online_list/', '/reg_online_list')

    def sign_in(self, privilege):
        user = User.objects.create_user(reg_id='list-access', privilege=privilege, email='list-access'+'@example.test', email_is_verified=True, mfa_enabled=True)
        self.client.force_login(user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        user.browser = session.session_key
        user.save(update_fields=['browser'])

    def test_guest_redirect(self):
        for path in self.paths:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertIn('login', response.url)
        self.assertNotContains(self.client.get(reverse('login')), 'href="/zh/reg_online_list')

    def test_member_denied(self):
        self.sign_in(1)
        for path in self.paths:
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertNotContains(self.client.get('/zh/community/'), 'header-online-item')

    def test_recent_logins_sort_before_pagination(self):
        self.sign_in(32)
        now = timezone.now()
        User.objects.filter(reg_id='list-access').update(last_login=now - timezone.timedelta(days=2))
        User.objects.create_user(reg_id='never-signed-in')
        for i in range(11):
            User.objects.create_user(reg_id=f'recent-{i:02}', last_login=now - timezone.timedelta(minutes=i))
        first = self.client.get(self.paths[0])
        second = self.client.get(self.paths[0], {'page': 2})
        self.assertContains(first, 'recent-00')
        self.assertContains(first, 'recent-09')
        self.assertNotContains(first, 'recent-10')
        html = second.content.decode()
        self.assertContains(second, 'recent-10')
        self.assertLess(html.index('recent-10'), html.index('never-signed-in'))

    def test_manager_access(self):
        self.sign_in(32)
        for path in self.paths:
            response = self.client.get(path)
            self.assertContains(response, 'header-online-item')
            self.assertContains(response, 'list-access')
            self.assertIn('no-store', response['Cache-Control'])


@override_settings(RENDER_EPHEMERAL_MEDIA=False, STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class FrontendProfileTests(TestCase):
    def sign_in(self, user):
        self.client.force_login(user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()
        user.browser = session.session_key
        user.save(update_fields=['browser'])

    def cover(self):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        data = BytesIO()
        Image.new('RGB', (10, 5)).save(data, 'PNG')
        return SimpleUploadedFile('cover.png', data.getvalue(), 'image/png')

    def test_student_registration(self):
        from alcpt.models import Department, Squadron
        dept = Department.objects.create(name='資訊管理學系')
        squad = Squadron.objects.create(name='學生一中隊')
        path = reverse('register')
        self.assertContains(self.client.get(path), dept.name)
        data = dict(username='student22', email='student22@example.org', password='Test-123456',
                    confirm='Test-123456', identity=2, department=dept.pk, squadron=squad.pk,
                    class_year=116, year_level=5)
        self.client.post(path, data)
        self.assertFalse(User.objects.filter(reg_id='student22').exists())
        self.client.post(path, dict(data, year_level=3))
        student = User.objects.get(reg_id='student22').student
        self.assertEqual((student.department, student.squadron, student.grade, student.year_level),
                         (dept, squad, 116, 3))

    def test_cover_and_permissions(self):
        owner = User.objects.create_user(reg_id='owner22', email='owner22'+'@example.test', email_is_verified=True, mfa_enabled=True)
        self.sign_in(owner)
        path = reverse('profile_edit')
        edit_page = self.client.get(path)
        self.assertContains(edit_page, 'name="cover_photo"')
        self.assertContains(edit_page, 'id="image-crop-dialog"')
        self.assertContains(edit_page, 'profile-crop.js')
        self.assertContains(edit_page, 'image-crop.css')
        data = dict(name='Owner', gender=3)
        with self.settings(RENDER_EPHEMERAL_MEDIA=True):
            self.client.post(path, dict(data, cover_photo=self.cover()))
        owner.refresh_from_db()
        self.assertFalse(owner.cover_photo)
        self.client.post(path, dict(data, cover_photo=self.cover()))
        owner.refresh_from_db()
        self.assertTrue(owner.cover_photo.name.startswith('covers/'))
        url = reverse('user_cover', args=[owner.pk])
        self.assertContains(self.client.get(reverse('profile')), url)
        self.assertEqual(self.client.get(url)['Content-Type'], 'image/png')
        self.sign_in(User.objects.create_user(reg_id='other22', email='other22'+'@example.test', email_is_verified=True, mfa_enabled=True))
        self.assertEqual(self.client.get(url).status_code, 403)
        self.sign_in(User.objects.create_user(reg_id='manager22', email='manager22'+'@example.test', email_is_verified=True, mfa_enabled=True, privilege=32))
        self.assertEqual(self.client.get(url).status_code, 200)
        admin = reverse('user_edit', args=[owner.reg_id])
        page = self.client.get(admin)
        self.assertContains(page, 'name="email"')
        self.assertContains(page, 'name="privileges"')
        for key in ('cover_photo', 'photo_file', 'identity', 'name', 'gender'):
            self.assertNotContains(page, f'name="{key}"')
        previous = owner.cover_photo.name
        self.client.post(admin, dict(name='Forged', identity=2, privileges=['Testee'], cover_photo=self.cover()))
        owner.refresh_from_db()
        self.assertEqual(owner.cover_photo.name, previous)
        self.assertEqual(owner.name, 'Owner')

    def test_manager_email_change(self):
        from alcpt.email import issue_token, inspect_token
        account = User.objects.create_user(reg_id='mail23', email='old@example.test',
                                           email_is_verified=True, mfa_enabled=True)
        url = reverse('user_edit', args=[account.reg_id])
        self.sign_in(account)
        self.assertEqual(self.client.post(url, {'privileges': 'SystemManager'}).status_code, 403)
        self.sign_in(User.objects.create_user(reg_id='admin23', privilege=32, email='admin23'+'@example.test', email_is_verified=True, mfa_enabled=True))
        token = issue_token(account, 'verify', account.email)
        reset = issue_token(account, 'reset')
        self.client.post(url, {'email': account.email, 'privileges': ['Viewer', 'Testee']})
        account.refresh_from_db()
        self.assertEqual(account.privilege, 3)
        self.assertTrue(account.email_is_verified)
        self.assertIsNotNone(inspect_token(token, 'verify'))
        self.client.post(url, {'email': 'invalid', 'privileges': ['Testee']})
        account.refresh_from_db()
        self.assertEqual(account.email, 'old@example.test')
        self.assertTrue(account.email_is_verified)
        self.client.post(url, {'email': 'new@example.test'})
        account.refresh_from_db()
        self.assertEqual(account.privilege, 3)
        self.assertEqual(account.email, 'new@example.test')
        self.assertFalse(account.email_is_verified)
        self.assertIsNone(inspect_token(token, 'verify'))
        self.assertIsNone(inspect_token(reset, 'reset'))
        self.sign_in(account)
        self.client.get(reverse('verify_done', args=[token]))
        account.refresh_from_db()
        self.assertFalse(account.email_is_verified)
        fresh = issue_token(account, 'verify', account.email)
        self.client.get(reverse('verify_done', args=[fresh]))
        account.refresh_from_db()
        self.assertTrue(account.email_is_verified)
        self.assertEqual(account.email, 'new@example.test')


class FriendshipWorkflowTests(TestCase):
    def setUp(self):
        from alcpt.models import Classroom
        self.a, self.b, self.c = [
            User.objects.create_user(reg_id='member'+key, name='Friend'+key, email='member'+key+'@example.test', email_is_verified=True, mfa_enabled=True)
            for key in 'ABC'
        ]
        room = Classroom.objects.create(name='test room', manager=self.a)
        room.members.add(self.a, self.b)
        self.path = '/zh/community/'
        self.login_as(self.a)

    def login_as(self, user):
        self.client.force_login(user)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()

    def action(self, verb, other, **kwargs):
        return self.client.post(self.path, dict(action=verb, person=other.pk, **kwargs))

    def community_content(self, response):
        self.assertEqual(response.status_code, 200)
        return response.content.decode().split('<main', 1)[1].split('</main>', 1)[0]

    def test_community_language_follows_url_including_friends_and_guide(self):
        from alcpt.models import Friendship

        empty = self.client.get('/en-us/community/')
        self.assertContains(empty, 'Add a friend')
        self.assertContains(empty, 'My Classes')
        self.assertNotRegex(self.community_content(empty), '[一-龥]')
        Friendship.objects.create(first=self.a, second=self.b, sender=self.a, accepted=True)
        Friendship.objects.create(first=self.a, second=self.c, sender=self.c)
        for code in ('en-us', 'zh', 'en-us'):
            page = self.client.get(f'/{code}/community/?guide=1')
            self.assertContains(page, f'data-chat="/{code}/community/chat/')
            html = page.content.decode()
            main = self.community_content(page)
            guide = html.split('<dialog id="guide"')[1].split('</dialog>')[0]
            if code == 'zh':
                for label in ('好友聊天', '我的班級', '收到的邀請', '移除好友', '離線', '封鎖'):
                    self.assertIn(label, main)
                self.assertIn('新手操作引導', guide)
            else:
                self.assertNotRegex(main + guide, '[一-龥]')
                for label in ('Friend Chat', 'My Classes', 'Accept', 'Decline', 'Remove friend', 'Offline'):
                    self.assertIn(label, main)

    def test_class_and_import_preview_use_request_language(self):
        room = self.a.rooms.get()
        for code, title, error in (('en-us', 'Manage class', 'Account not found'),
                                   ('zh', '管理班級', '查無帳號')):
            url = f'/{code}/community/classes/'
            page = self.client.get(url)
            self.assertContains(page, title)
            preview = self.client.post(url, {'action': 'preview', 'room': room.pk, 'accounts': 'missing'})
            self.assertContains(preview, error)
            if code == 'en-us':
                for response in (page, preview):
                    self.assertNotRegex(self.community_content(response), '[一-龥]')

    def test_community_feedback_and_chat_preserve_user_content(self):
        from alcpt.models import Friendship

        self.b.name = '王小明'
        self.b.save(update_fields=['name'])
        pair = Friendship.objects.create(first=self.a, second=self.b, sender=self.a, accepted=True)
        chat = f'/en-us/community/chat/{pair.pk}/'
        invalid = self.client.post('/en-us/community/', {'action': 'invite_code', 'friend_code': '?'}, follow=True)
        self.assertContains(invalid, 'Invalid friend code')
        self.assertContains(invalid, self.b.name)
        self.assertContains(self.client.post('/zh/community/', {'action': 'invite_code', 'friend_code': '?'},
                                             follow=True), '好友代碼無效')
        self.assertEqual(self.client.post(chat, {'body': ''}).json()['error'], 'Enter 1 to 1000 characters.')
        self.assertEqual(self.client.post(chat, {'body': '你好'}).status_code, 201)
        self.assertEqual(self.client.get(chat).json()['messages'][0]['body'], '你好')

    def test_friend_notifications_follow_the_recipient_language(self):
        from alcpt.models import Friendship, Proclamation

        self.action('invite', self.b)
        self.login_as(self.b)
        self.assertContains(self.client.get('/en-us/community/'), 'FriendA sent you a friend request.')
        self.assertContains(self.client.get('/zh/community/'), '收到好友邀請')
        self.action('accept', self.a)
        pair = Friendship.objects.get()
        self.client.post(reverse('friend_chat', args=[pair.pk]), {'body': '你好'})
        Proclamation.objects.create(recipient=self.a, title='班級活動', text='明天見')
        self.login_as(self.a)
        page = self.client.get('/en-us/community/')
        for text in ('FriendB accepted your friend request.', 'FriendB sent you a message.', '班級活動', '明天見'):
            self.assertContains(page, text)
        self.assertNotContains(page, '好友新訊息')
        self.assertContains(self.client.get('/zh/community/'), '好友新訊息')

    def test_class_chat_follows_membership(self):
        from alcpt.models import Classroom
        from alcpt.community import share_code
        cls = Classroom.objects.get(manager=self.a)
        code = share_code('room', cls.pk)
        endpoint = reverse('room_chat', args=[cls.chatroom.pk])
        self.assertContains(self.client.get(reverse('classrooms')), endpoint)
        self.assertEqual(self.client.post(endpoint, {'body': 'Welcome'}).status_code, 201)
        self.login_as(self.c)
        self.assertEqual(self.client.get(endpoint).status_code, 404)
        self.assertEqual(self.client.post(endpoint, {'body': 'No'}).status_code, 404)
        self.client.post(reverse('classrooms'), {'action':'join_code', 'room_code':code.lower()})
        self.assertEqual(self.client.get(endpoint).json()['messages'][0]['sender'], self.a.name)
        cls.members.remove(self.c)
        self.assertEqual(self.client.get(endpoint).status_code, 404)
        cls.archived = True
        cls.save()
        self.login_as(self.a)
        self.assertEqual(self.client.get(endpoint).status_code, 404)

    def test_group_membership_and_history(self):
        from alcpt.models import ChatRoom, Friendship
        data = {'action':'new_group', 'name':'Group', 'friends':[self.b.pk, self.c.pk]}
        self.assertEqual(self.client.post(self.path, data).status_code, 404)
        for friend in (self.b, self.c):
            Friendship.objects.create(first=self.a, second=friend, sender=self.a, accepted=True)
        self.assertEqual(self.client.post(self.path, data).status_code, 302)
        group = ChatRoom.objects.get(name='Group')
        url = reverse('room_chat', args=[group.pk])
        self.assertContains(self.client.get(self.path), url)
        self.assertEqual(self.client.post(url, {'body':'  '}).status_code, 400)
        self.assertEqual(self.client.post(url, {'body':'Hello'}).status_code, 201)
        self.login_as(self.b)
        roster = self.client.get(reverse('friend_presence'), {'contacts':1}).json()
        self.assertIn(url, [g['url'] for g in roster['groups']])
        item = self.client.get(url).json()['messages'][0]
        self.assertEqual(item['body'], 'Hello')
        self.assertFalse(item['mine'])
        self.assertEqual(self.client.get(url, {'after':item['id']}).json()['messages'], [])
        self.client.post(self.path, {'action':'leave_group', 'group':group.pk})
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {'body':'No'}).status_code, 404)

    def test_search_and_requests(self):
        from alcpt.models import Friendship, Proclamation
        page = self.client.get(self.path, {'q': 'rie'})
        self.assertContains(page, 'FriendB')
        self.assertNotContains(page, 'FriendC')
        self.assertEqual(self.action('invite', self.c).status_code, 404)
        self.action('invite', self.b)
        self.action('invite', self.b)
        self.assertContains(self.client.get(self.path), '已送出 1')
        self.assertEqual(self.action('accept', self.b).status_code, 404)
        self.login_as(self.b)
        self.action('invite', self.a)
        self.assertEqual(Friendship.objects.count(), 1)
        self.assertEqual(Proclamation.objects.filter(audience='friend_req').count(), 1)
        page = self.client.get(self.path)
        self.assertContains(page, '收到 1')
        self.assertContains(page, '#friend-requests')
        self.assertEqual(self.action('withdraw', self.a).status_code, 404)
        self.action('accept', self.a)
        self.assertTrue(Friendship.objects.get().accepted)
        self.assertFalse(Proclamation.objects.filter(audience='friend_req', is_read=False).exists())
        self.assertContains(self.client.get(self.path), 'id="filter-friends"')

    def test_block_owner_and_history_confirmation(self):
        from alcpt.models import Friendship, FriendMessage
        from alcpt.community import share_code
        pair = Friendship.objects.create(first=self.a, second=self.b, sender=self.b, accepted=True)
        FriendMessage.objects.create(friendship=pair, sender=self.a, body='keep')
        self.action('block', self.b)
        self.assertContains(self.client.get(self.path), '封鎖名單（1）')
        self.login_as(self.b)
        self.assertNotContains(self.client.get(self.path), '封鎖名單（1）')
        self.assertEqual(self.action('unblock', self.a, clear_history='yes').status_code, 404)
        self.action('invite_code', self.a, friend_code=share_code('friend', self.a.pk))
        self.assertTrue(Friendship.objects.get().blocked)
        self.login_as(self.a)
        self.assertEqual(self.action('unblock', self.b).status_code, 400)
        self.assertTrue(FriendMessage.objects.filter(friendship=pair).exists())
        self.action('unblock', self.b, clear_history='yes')
        self.assertFalse(Friendship.objects.exists())
        self.action('invite', self.b)
        self.assertFalse(Friendship.objects.get().accepted)

    def test_withdraw_decline_and_reinvite(self):
        from alcpt.models import Friendship, Proclamation
        self.action('invite', self.b)
        self.action('withdraw', self.b)
        self.assertFalse(Friendship.objects.exists())
        self.action('invite', self.b)
        self.login_as(self.b)
        self.action('decline', self.a)
        self.assertFalse(Friendship.objects.exists())
        self.assertFalse(Proclamation.objects.filter(audience='friend_req', is_read=False).exists())
        self.action('invite', self.a)
        self.assertEqual(Friendship.objects.get().sender, self.b)


class RequiredEmailTests(TestCase):
    def setUp(self):
        self.account = User.objects.create_user(
            reg_id='required-email', privilege=32, mfa_enabled=True)
        self.client.force_login(self.account)
        session = self.client.session
        session[MFA_SESSION_VERIFIED] = True
        session.save()

    def test_no_email_blocks_pages_and_writes_until_verified(self):
        from alcpt.email import issue_token
        for path in ('/zh/about', '/zh/user/list', '/zh/community/', '/en-us/about'):
            response = self.client.get(path, follow=True)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.redirect_chain), 1)
            self.assertTrue(response.redirect_chain[0][0].endswith('/email_setting'))
            self.assertContains(response, 'name="verified_email"')
            self.assertNotContains(response, 'id="quick-chat"')
        self.assertEqual(self.client.post('/zh/community/', {'action': 'remove'}).status_code, 302)
        self.assertEqual(self.client.get('/zh/community/presence/').status_code, 302)
        token = issue_token(self.account, 'verify', 'verified@example.test')
        self.client.get(reverse('verify_done', args=[token]))
        self.assertEqual(self.client.get('/zh/about').status_code, 200)
        User.objects.filter(pk=self.account.pk).update(email_is_verified=False)
        self.assertContains(self.client.get('/zh/about', follow=True), 'value="verify_current"')
        self.client.get(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_trusted_device_still_requires_email(self):
        session = self.client.session
        del session[MFA_SESSION_VERIFIED]
        session.save()
        with patch('alcpt.middleware.is_remembered_device', return_value=True):
            response = self.client.get('/zh/about')
        self.assertEqual(response.url, '/zh/email_setting')
