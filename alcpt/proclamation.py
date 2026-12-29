import secrets
from smtplib import SMTPRecipientsRefused
from django.core import signing
from django.core import mail
from django.views.decorators.cache import never_cache
import hashlib
import json

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.mail import EmailMessage
from alcpt.email import GmailError, gmail_access, send_gmail
from contextlib import contextmanager
from urllib3.exceptions import HTTPError
import logging
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.db import connection, transaction
from django.db.models import Q
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.utils.translation import gettext as _
from django.views.generic import View
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .decorators import permission_check, login_required
from .definitions import UserType
from .models import User, Proclamation, MailDispatch
from .views import OnlineUserStat


def requires_schema(check, migration):
    def decorator(view):
        @permission_check(UserType.SystemManager)
        def checked(request, *args, **kwargs):
            if not check():
                return HttpResponse(
                    _('This feature requires migration {migration}. Contact your administrator.').format(migration=migration),
                    status=503, content_type='text/plain; charset=utf-8')
            return view(request, *args, **kwargs)
        return checked
    return decorator


def manager(view):
    @permission_check(UserType.SystemManager)
    def checked(request, *args, **kwargs):
        state = Proclamation.schema_state()
        if state not in ('ready', 'without_pin'):
            return HttpResponse(_('The announcement schema is incomplete. Check migrations 0023 through 0025.'), status=503)
        request.announcement_state = state
        return view(request, *args, **kwargs)
    return checked


def mail_enabled():
    if settings.GMAIL_API_ENABLED:
        token = settings.GMAIL_REFRESH_TOKEN
        return bool(settings.GMAIL_CLIENT_ID and settings.GMAIL_CLIENT_SECRET
                    and token and not token.isdigit())
    return settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'


@contextmanager
def dispatch_sender():
    if settings.GMAIL_API_ENABLED:
        access = gmail_access()
        yield lambda subject, body, **kwargs: send_gmail(subject, body, access, **kwargs)
    else:
        with mail.get_connection(fail_silently=False) as connection:
            def send(subject, body, recipient=None, bcc=None):
                return EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL,
                                    to=[recipient] if recipient else None, bcc=bcc,
                                    connection=connection).send(fail_silently=False)
            yield send


def mail_receipts_ready():
    table = MailDispatch._meta.db_table
    if table not in connection.introspection.table_names():
        return False
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT * FROM {connection.ops.quote_name(table)} WHERE 1=0")
        columns = {field[0] for field in cursor.description}
    return all(field.column in columns for field in MailDispatch._meta.concrete_fields)


mail_manager = requires_schema(mail_receipts_ready, '0024')


@permission_check(UserType.SystemManager)
@require_GET
def manage(request):
    state = Proclamation.schema_state()
    if state == 'partial':
        return HttpResponse(_('The announcement schema is incomplete. Check migrations 0023 through 0025.'), status=503)
    if state == 'legacy':
        rows = Proclamation.basic_fields().filter(is_public=True, recipient__isnull=True)
    else:
        rows = Proclamation.announcements(state)
    ordering = ['-created_time', '-pk']
    if state == 'ready':
        ordering.insert(0, '-is_pinned')
    page = Paginator(rows.order_by(*ordering), 20)
    return render(request, 'proclamation/manage.html', {
        'page': page.get_page(request.GET.get('page')), 'schema': state,
    })


@method_decorator(manager, name='dispatch')
class ProclamationCreateView(View):
    def form(self, request, data, error='', proclamation_id=None):
        return render(request, 'proclamation/proclamation_create.html',
                      dict(data=data, error=error, is_edit=bool(proclamation_id),
                         supports_pin=request.announcement_state == 'ready'), status=400 if error else 200)

    def get(self, request, proclamation_id=None):
        if not proclamation_id and request.announcement_state != 'ready':
            return HttpResponse(_('Apply migration 0025 before creating announcements.'), status=503)
        data = {'audience': 'members', 'is_pinned': False}
        if proclamation_id:
            item = get_object_or_404(Proclamation.announcements(request.announcement_state), pk=proclamation_id)
            data = dict(p_title=item.title, p_text=item.text, audience=item.audience or 'public',
                        is_pinned=request.announcement_state == 'ready' and item.is_pinned,
                        accounts='\n'.join(item.targets.values_list('reg_id', flat=True)))
        return self.form(request, data, proclamation_id=proclamation_id)

    @transaction.atomic
    def post(self, request, proclamation_id=None):
        if not proclamation_id and request.announcement_state != 'ready':
            return HttpResponse(_('Apply migration 0025 before creating announcements.'), status=503)
        data = request.POST
        item = (get_object_or_404(Proclamation.announcements(request.announcement_state).select_for_update(), pk=proclamation_id)
                if proclamation_id else Proclamation(created_by=request.user))
        title = data.get('p_title', '').strip()
        body = data.get('p_text', '').strip()
        audience = data.get('audience', '')
        is_pinned = data.get('is_pinned') == '1'
        if not title or len(title) > 255 or '\n' in title or '\r' in title or not body:
            return self.form(request, data, _('Enter a single-line title and the announcement text.'), proclamation_id)
        if audience not in ('public', 'members', 'selected') or data.get('action') not in ('draft', 'publish'):
            return self.form(request, data, _('Check the publishing option and audience.'), proclamation_id)
        targets = []
        if audience == 'selected':
            keys = {line.strip() for line in data.get('accounts', '').splitlines() if line.strip()}
            if not 1 <= len(keys) <= 500:
                return self.form(request, data, _('Enter between 1 and 500 accounts.'), proclamation_id)
            targets = list(User.objects.filter(reg_id__in=keys))
            missing = keys - {u.reg_id for u in targets}
            if missing:
                error = _('Check the spelling and capitalization of these accounts: {accounts}')
                return self.form(request, data, error.format(accounts=', '.join(sorted(missing))), proclamation_id)
        if item.mail_status == 'sending':
            return self.form(request, data, _('You cannot edit this announcement while it is being sent.'), proclamation_id)
        item.title, item.text, item.audience = title, body, audience
        if request.announcement_state == 'ready':
            item.is_pinned = is_pinned
        elif is_pinned:
            return HttpResponseBadRequest(_('Apply migration 0025 before pinning announcements.'))
        item.is_public = audience == 'public'
        item.published = data['action'] == 'publish'
        item.save()
        item.targets.set(targets)
        messages.success(request, _('Announcement published.') if item.published else _('Announcement saved as unpublished.'))
        return redirect('proclamation_manage')


@manager
@require_POST
@transaction.atomic
def publish(request, proclamation_id):
    item = get_object_or_404(Proclamation.announcements(request.announcement_state).select_for_update(), pk=proclamation_id)
    action = request.POST.get('action')
    if action not in ('publish', 'hide') or item.mail_status == 'sending':
        return HttpResponseBadRequest(_('Unable to change the publication status.'))
    item.published = action == 'publish'
    item.save(update_fields=['published'])
    return redirect('proclamation_manage')


@manager
@require_POST
@transaction.atomic
def delete(request, proclamation_id):
    item = get_object_or_404(Proclamation.announcements(request.announcement_state).select_for_update(), pk=proclamation_id)
    if item.mail_status == 'sending':
        return HttpResponseBadRequest(_('You cannot delete this announcement while it is being sent.'))
    item.delete()
    messages.success(request, _('Announcement deleted.'))
    return redirect('proclamation_manage')


def verified_address(email):
    address = (email or '').strip().lower()
    try:
        validate_email(address)
    except ValidationError:
        return None
    return address


def recipient_choices():
    rows = User.objects.filter(email_is_verified=True).order_by('reg_id').values('reg_id', 'name', 'email')
    return [row for row in rows if verified_address(row['email'])]


def verified_addresses(users):
    addresses = set()
    skipped = 0
    for email, verified in users.values_list('email', 'email_is_verified'):
        address = verified_address(email) if verified else None
        if not address or address in addresses:
            skipped += 1
        else:
            addresses.add(address)
    return sorted(addresses), skipped


def mail_preview(item):
    users = item.targets if item.audience == 'selected' else User.objects
    addresses, _ = verified_addresses(users)
    payload = json.dumps([item.pk, item.title, item.text, item.audience, addresses])
    return addresses, hashlib.sha256(payload.encode()).hexdigest()


@manager
@require_http_methods(['GET', 'POST'])
def broadcast(request, proclamation_id):
    with transaction.atomic():
        item = get_object_or_404(Proclamation.announcements(request.announcement_state).select_for_update(),
                                 pk=proclamation_id, published=True)
        if item.mail_status:
            messages.warning(request, _('This announcement already has a delivery record. It was not sent again.'))
            return redirect('proclamation_manage')
        addresses, fingerprint = mail_preview(item)
        enabled = mail_enabled()
        if request.method == 'GET':
            return render(request, 'proclamation/manage.html', dict(
                preview=item, count=len(addresses), fingerprint=fingerprint, enabled=enabled))
        if not enabled or not addresses or request.POST.get('confirm') != fingerprint:
            return HttpResponseBadRequest(_('The recipients or content changed, or email is disabled. Preview the message again.'))
        item.mail_status = 'sending'
        item.save(update_fields=['mail_status'])

    # Never hold a database lock while waiting for the mail server.
    sent = 0
    try:
        with dispatch_sender() as send:
            for offset in range(0, len(addresses), 50):
                if not send(item.title, item.text, bcc=addresses[offset:offset+50]):
                    break
                sent += 1
    except Exception:
        messages.error(request, _('Email service error. Check the server logs before retrying to avoid duplicate messages.'))
    total = (len(addresses) + 49) // 50
    status = f'郵件服務接受 {sent}/{total} 批，預定 {len(addresses)} 個信箱'
    Proclamation.objects.filter(pk=item.pk).update(mail_status=status)
    return redirect('proclamation_manage')


def notify(title: str, text: str, is_read: bool, is_public: bool, exam_id: int, report_id: int, announcer: User, users):
    if is_public:
        Proclamation.objects.create(title=title,
                                         text=text,
                                         is_read=is_read,
                                         is_public=is_public,
                                         created_by=announcer)
    else:
        Proclamation.objects.bulk_create([Proclamation(title=title,
                                                       text=text,
                                                       is_read=is_read,
                                                       is_public=is_public,
                                                       recipient=user,
                                                       exam_id=exam_id,
                                                       report_id=report_id,
                                                       created_by=announcer) for user in users])


@login_required
@require_POST
def toggle(request, action):
    selected = _selected(request)
    if action == 'read':
        selected.update(is_read=True)
    elif action == 'delete':
        selected.delete()
    return redirect('notification_center')


def _selected(request):
    ids = [v for v in request.POST.getlist('proclamation') if v.isascii() and v.isdigit() and len(v) <= 18]
    return request.user.proclamation_set.filter(pk__in=ids, is_public=False)


@method_decorator(login_required, name='dispatch')
class ProclamationDetailView(View,OnlineUserStat):
    
    template_name='proclamation/proclamation_detail.html'
    
    def do_content_works(self,request,proclamation_id):
        try:
            proclamation = Proclamation.basic_fields().get(Q(pk__in=Proclamation.visible_to(request.user).values("pk")) | Q(recipient=request.user), pk=proclamation_id)
            if proclamation.recipient_id == request.user.pk:
                proclamation.is_read = True
                proclamation.save(update_fields=['is_read'])
            lines = proclamation.text.splitlines()
            time = lines[0][12:] if lines else ''
            duration = lines[1][10:-9] if len(lines) > 1 else ''
            return dict(proclamation=proclamation,time=time,duration=duration)
        except ObjectDoesNotExist:
            return redirect('Homepage')


@method_decorator(login_required, name='dispatch')
class NotificationCenterView(View,OnlineUserStat):
    
    template_name= 'proclamation/notification_center.html'
    
    def do_content_works(self,request):
        notifications = (
            Proclamation.objects.filter(recipient=request.user)
            .select_related('created_by')
            .only('title', 'text', 'is_read', 'audience', 'created_by__name', 'created_time')
        )
        return dict(notifications=notifications)
     
    def post(self,request):
        _selected(request).delete()
        return redirect('notification_center')


@login_required
@require_POST
def notification_delete(request, proclamation_id):
    request.user.proclamation_set.filter(pk=proclamation_id, is_public=False).delete()
    return redirect('notification_center')


@permission_check(UserType.SystemManager)
@never_cache
@require_http_methods(['GET', 'POST'])
def compose_mail(request):
    data = request.POST
    receipts_ready = mail_receipts_ready()
    service_enabled = mail_enabled()
    context = {
        'data': data, 'receipts_ready': receipts_ready, 'service_enabled': service_enabled,
        'enabled': receipts_ready and service_enabled,
        'selected_accounts': data.getlist('accounts'),
        'send_token': data.get('send_token') or signing.dumps(
            [request.user.pk, secrets.token_hex(16)], salt='compose-mail-direct'),
    }
    if data.get('action') in ('send', 'send_direct') and not receipts_ready:
        return HttpResponse(_('Nothing was sent. Apply migration 0024 to enable delivery records.'), status=503)

    def form(error=None):
        if 'token' not in context:
            context['account_choices'] = recipient_choices()
        return render(request, 'email/compose.html', dict(context, error=error), status=400 if error else 200)

    if request.method == 'GET' or data.get('action') == 'edit':
        return form()
    subject = data.get('subject', '').strip()
    body = data.get('body', '').strip()
    scope = data.get('scope')
    if not subject or len(subject) > 255 or '\n' in subject or '\r' in subject or not body:
        return form(_('Enter a single-line subject and a message.'))
    if scope == 'selected':
        ids = {v.strip() for entry in data.getlist('accounts') for v in entry.splitlines() if v.strip()}
        if not ids:
            return form(_('Select at least one recipient account.'))
        users = User.objects.filter(reg_id__in=ids)
        missing = ids - set(users.values_list('reg_id', flat=True))
        if missing:
            return form(_('Accounts not found. Check capitalization: {accounts}').format(accounts=', '.join(sorted(missing))))
    elif scope == 'all':
        users = User.objects.all()
    else:
        return form(_('Select a recipient group.'))

    addresses, skipped = verified_addresses(users)
    if not addresses:
        return form(_('No verified addresses are available for delivery. Choose different recipients.'))
    body = body.replace('\r\n', '\n').replace('\r', '\n')
    payload = json.dumps([request.user.pk, scope, subject, body, addresses, skipped])
    digest = hashlib.sha256(payload.encode()).hexdigest()
    if data.get('action') == 'preview':
        token = signing.dumps([secrets.token_hex(16), digest], salt='compose-mail')
        context.update(token=token, count=len(addresses), skipped=skipped, subject=subject, body=body)
        return form()
    if data.get('action') not in ('send', 'send_direct') or not context['enabled'] or not addresses:
        return form(_('Check the email service and recipients, then preview the message again.'))
    try:
        if data.get('action') == 'send_direct':
            owner, reference = signing.loads(data.get('send_token', ''), salt='compose-mail-direct', max_age=3600)
            if owner != request.user.pk:
                raise signing.BadSignature
            expected = digest
        else:
            reference, expected = signing.loads(data.get('token', ''), salt='compose-mail', max_age=600)
    except signing.BadSignature:
        context['send_token'] = signing.dumps(
            [request.user.pk, secrets.token_hex(16)], salt='compose-mail-direct')
        return form(_('The delivery authorization expired. Check the recipients again before sending.'))
    if not secrets.compare_digest(digest, expected):
        return form(_('The recipients or message changed. Preview the message again.'))

    # A unique preview reference prevents double-clicks and browser resubmits.
    receipt, created = MailDispatch.objects.get_or_create(
        reference=reference, defaults=dict(sender=request.user, total=len(addresses), skipped=skipped))
    if created:
        try:
            with dispatch_sender() as send:
                for address in addresses:
                    try:
                        accepted = send(subject, body, recipient=address)
                    except SMTPRecipientsRefused:
                        accepted = 0
                    if accepted:
                        receipt.accepted += 1
                    else:
                        receipt.refused += 1
                    receipt.save(update_fields=['accepted', 'refused'])
        except GmailError as exc:
            logging.getLogger(__name__).warning('Mail dispatch %s: %s', reference, exc)
            messages.error(request, _('Sending stopped. Check Gmail authorization and email settings. {error}').format(error=exc))
        except (OSError, ValueError, HTTPError):
            messages.error(request, _('Email connection or delivery failed. Check the server logs.'))
        receipt.finished = True
        receipt.save(update_fields=['finished'])
    return redirect('mail_receipt', reference=reference)


@mail_manager
@never_cache
@require_GET
def mail_receipt(request, reference):
    record = get_object_or_404(MailDispatch, reference=reference, sender=request.user)
    return render(request, 'email/compose.html', {
        'receipt': record, 'unknown': record.total - record.accepted - record.refused,
    })
