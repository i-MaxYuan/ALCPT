import hashlib
import logging
import secrets
import time
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from alcpt.models import EmailToken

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
    token = issue_token(verified_user, 'verify', verified_email)
    context = {'reg_id': verified_user.reg_id, 'url': settings.SITE_URL + '/email_verification_done/' + token}
    return send_alcpt_mail('ALCPT Email Verification', render_to_string('email/verify_email.txt', context), verified_email, render_to_string('email/verify_email.html', context))


def reset_password_mail(reg_id, email):
    from alcpt.models import User
    user = User.objects.get(reg_id=reg_id, email=email)
    token = issue_token(user, 'reset')
    context = {'reg_id': reg_id, 'url': settings.SITE_URL + '/accounts/password/reset/' + token}
    return send_alcpt_mail('ALCPT Reset Password', render_to_string('email/reset_password.txt', context), email, render_to_string('email/reset_password.html', context))
