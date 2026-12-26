from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin

from .exceptions import BaseError
from .mfa import (
    MFA_NEW_BACKUP_CODES,
    MFA_PENDING_NEXT,
    MFA_PENDING_STARTED_AT,
    MFA_PENDING_USER_ID,
    MFA_SESSION_VERIFIED,
    is_remembered_device,
)


class EnglishExamSystemMiddleware(MiddlewareMixin):
    BACKGROUND_READS = {
        'chat_alerts', 'friend_presence', 'friend_chat', 'room_chat',
        'user_avatar', 'user_cover', 'achievement_image', 'health', 'plotly_js',
    }
    MFA_SETUP_EXEMPT_PREFIXES = (
        '/static/',
        '/media/',
        '/captcha/',
    )

    MFA_SETUP_EXEMPT_NAMES = {
        'mfa_verify',
        'logout',
    }

    EMAIL_VERIFICATION_ROUTES = {'email_setting', 'email_verification', 'verify_done'}

    def _path_without_language(self, request):
        path = request.path_info or '/'
        parts = path.split('/')
        if len(parts) > 2 and parts[1] in {'zh', 'en-us'}:
            return '/' + '/'.join(parts[2:])
        return path

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return None

        normalized_path = self._path_without_language(request)
        if any(normalized_path.startswith(prefix) for prefix in self.MFA_SETUP_EXEMPT_PREFIXES):
            return None

        resolver_match = getattr(request, 'resolver_match', None)
        url_name = getattr(resolver_match, 'url_name', None)
        polling = request.method in ('GET', 'HEAD') and url_name in self.BACKGROUND_READS
        # The chat poller can also acknowledge incoming messages without a user action.
        auto_seen = url_name == 'friend_chat' and request.method == 'POST' and 'seen' in request.POST
        if settings.SESSION_REFRESH_ON_ACTIVITY and not (polling or auto_seen):
            request.session.modified = True
        if url_name in self.MFA_SETUP_EXEMPT_NAMES:
            return None

        if not user.mfa_enabled:
            return None if url_name == 'mfa_setup' else redirect('mfa_setup')

        if not request.session.get(MFA_SESSION_VERIFIED):
            if not is_remembered_device(user, request):
                request.session[MFA_PENDING_USER_ID] = user.id
                request.session[MFA_PENDING_NEXT] = request.get_full_path()
                request.session[MFA_PENDING_STARTED_AT] = timezone.now().timestamp()
                return redirect('mfa_verify')
            request.session[MFA_SESSION_VERIFIED] = True

        # Show one-time recovery codes immediately after MFA enrollment.
        if (url_name == 'mfa_backup_codes' and request.method == 'GET'
                and request.session.get(MFA_NEW_BACKUP_CODES)):
            return None
        if not user.email_is_verified or not (user.email or '').strip():
            if url_name not in self.EMAIL_VERIFICATION_ROUTES:
                return redirect('email_setting')
        return None

    def process_response(self, request, response):
        # 所有頁面加上 X-Robots-Tag，即使爬蟲無視 robots.txt 也不會被搜尋引擎收錄
        response.setdefault('X-Robots-Tag', 'noindex, nofollow')
        return response

    def process_exception(self, request, exception):
        if isinstance(exception, BaseError):
            messages.error(request, exception.message)
            return redirect(exception.redirect_url or '/')
        return None


def login_cooldown(request, response, credentials=None):
    """Keep the existing login template and message area during cooldown."""
    from django.utils.translation import get_language

    if (get_language() or '').startswith('en'):
        notice = 'Too many sign-in attempts. Please try again in 15 minutes.'
    else:
        notice = '登入失敗次數過多，請於 15 分鐘後再試。'
    messages.error(request, notice)
    return redirect('login')
