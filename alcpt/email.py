import hashlib
import logging
import secrets
import time
import urllib3
from django.urls import reverse
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from alcpt.models import EmailToken, User

logger = logging.getLogger(__name__)


def send_alcpt_mail(subject, message, recipients, html=None):
    if isinstance(recipients, str):
        recipients = [recipients]
    mail = EmailMultiAlternatives(subject, message, settings.DEFAULT_FROM_EMAIL, recipients)
    if html:
        mail.attach_alternative(html, 'text/html')
    started = time.monotonic()
    try:
        result = mail.send(fail_silently=False)
        logger.info('Email sent subject=%s count=%d elapsed_ms=%d', subject, len(recipients), int((time.monotonic() - started) * 1000))
        return result
    except Exception:
        logger.exception('Email failed subject=%s count=%d', subject, len(recipients))
        raise


def issue_token(user, kind, pending_email=''):
    selector = secrets.token_urlsafe(18)
    secret = secrets.token_urlsafe(32)
    with transaction.atomic():
        EmailToken.objects.filter(user=user, kind=kind, used_at__isnull=True).update(used_at=timezone.now())
        EmailToken.objects.create(user=user, kind=kind, selector=selector,
            token_hash=hashlib.sha256(secret.encode()).hexdigest(), pending_email=pending_email,
            expires_at=timezone.now() + timedelta(hours=24 if kind == 'reset' else 48))
    return f'{selector}.{secret}'


def inspect_token(token, kind):
    try:
        selector, secret = token.split('.', 1)
        record = EmailToken.objects.select_related('user').get(selector=selector, kind=kind)
        if record.used_at or record.expires_at <= timezone.now() or not secrets.compare_digest(record.token_hash, hashlib.sha256(secret.encode()).hexdigest()):
            return None
        return record
    except (ValueError, EmailToken.DoesNotExist):
        return None


def redeem_token(token, kind):
    try:
        selector, secret = token.split('.', 1)
        with transaction.atomic():
            record = EmailToken.objects.select_for_update().select_related('user').get(selector=selector, kind=kind)
            if record.used_at or record.expires_at <= timezone.now() or not secrets.compare_digest(record.token_hash, hashlib.sha256(secret.encode()).hexdigest()):
                return None
            record.used_at = timezone.now()
            record.save(update_fields=['used_at'])
            return record
    except (ValueError, EmailToken.DoesNotExist):
        return None


def email_verified(verified_user, verified_email, request_user=None):
    token = issue_token(verified_user, 'pending_verify', verified_email)
    context = {'reg_id': verified_user.reg_id, 'url': settings.SITE_URL + reverse('verify_done', args=[token])}
    subject = 'ALCPT 信箱驗證'
    text = render_to_string('email/verify_email.txt', context)
    html = render_to_string('email/verify_email.html', context)
    # Keep the previous link usable if delivery fails. Never hold a lock during I/O.
    pending = EmailToken.objects.filter(selector=token.split('.', 1)[0], kind='pending_verify')
    try:
        accepted = send_account_mail(verified_email, subject, text, html)
        if not accepted:
            return 0
        with transaction.atomic():
            current = User.objects.select_for_update().get(pk=verified_user.pk)
            if (current.email, current.email_is_verified) != (verified_user.email, verified_user.email_is_verified):
                return 0
            if not pending.filter(used_at__isnull=True).update(kind='verify'):
                return 0
            current.email_tokens.filter(kind='verify', used_at__isnull=True).exclude(
                selector=token.split('.', 1)[0]).update(used_at=timezone.now())
        return accepted
    finally:
        pending.delete()


def send_account_mail(recipient, subject, text, html=None):
    if settings.GMAIL_API_ENABLED:
        return send_gmail_verification(recipient, subject, text, html)
    if settings.EMAIL_BACKEND in ('django.core.mail.backends.console.EmailBackend',
                                  'django.core.mail.backends.dummy.EmailBackend'):
        raise RuntimeError('No delivery backend configured for account mail.')
    return send_alcpt_mail(subject, text, recipient, html)


class GmailError(RuntimeError):
    pass


def send_gmail_verification(recipient, subject, text, html):
    return send_gmail(subject, text, gmail_access(), recipient=recipient, html=html)


def send_gmail(subject, text, access, *, recipient=None, bcc=None, html=None):
    from base64 import urlsafe_b64encode
    from email.message import EmailMessage
    from email.policy import SMTP


    message = EmailMessage(policy=SMTP)
    message['From'] = f'ALCPT <{settings.GMAIL_SENDER}>'
    if bcc:
        message['Bcc'] = ', '.join(bcc)
    else:
        message['To'] = recipient
    message['Subject'] = subject
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype='html')
    options = dict(timeout=settings.EMAIL_TIMEOUT, retries=False, redirect=False)
    response = urllib3.request(
        'POST', f'https://gmail.googleapis.com/gmail/v1/users/{settings.GMAIL_SENDER}/messages/send',
        headers={'Authorization': 'Bearer ' + access},
        json={'raw': urlsafe_b64encode(message.as_bytes()).decode('ascii')},
        **options,
    )
    if response.status != 200 or not response.json().get('id'):
        hint = {
            401: '請重新授權官方 Gmail 帳戶。',
            403: '請檢查 Gmail API、gmail.send 權限及寄信配額。',
            429: '已達寄信限制，請稍後再試。',
        }.get(response.status, '請核對寄件帳戶與郵件服務狀態。')
        raise GmailError(f'Gmail HTTP {response.status}。{hint}')
    return 1


def gmail_access():
    from urllib.parse import urlencode

    auth = urllib3.request(
        'POST', 'https://oauth2.googleapis.com/token',
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        body=urlencode({'client_id': settings.GMAIL_CLIENT_ID,
                'client_secret': settings.GMAIL_CLIENT_SECRET,
                'refresh_token': settings.GMAIL_REFRESH_TOKEN,
                'grant_type': 'refresh_token'}).encode('ascii'), timeout=settings.EMAIL_TIMEOUT, retries=False, redirect=False,
    )
    access = auth.json().get('access_token') if auth.status == 200 else None
    if not access:
        try:
            reason = auth.json().get('error')
        except (ValueError, AttributeError):
            reason = None
        if reason == 'invalid_grant':
            raise GmailError('授權已失效或不符，請重新授權並更新 Render 的 GMAIL_REFRESH_TOKEN。')
        if reason == 'invalid_client':
            raise GmailError('請核對 Render 的 GMAIL_CLIENT_ID 和 GMAIL_CLIENT_SECRET。')
        raise GmailError(f'Gmail OAuth failed (HTTP {auth.status})')
    return access


def reset_password_mail(reg_id, email):
    from alcpt.models import User
    user = User.objects.get(reg_id=reg_id, email=email)
    token = issue_token(user, 'reset')
    context = {'reg_id': reg_id, 'url': settings.SITE_URL + '/accounts/password/reset/' + token}
    return send_account_mail(email, 'ALCPT Reset Password',
                             render_to_string('email/reset_password.txt', context),
                             render_to_string('email/reset_password.html', context))
