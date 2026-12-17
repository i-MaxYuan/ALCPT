from django.contrib import messages
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin

from .exceptions import BaseError
from .mfa import (
    MFA_PENDING_NEXT,
    MFA_PENDING_STARTED_AT,
    MFA_PENDING_USER_ID,
    MFA_SESSION_VERIFIED,
    is_remembered_device,
)


class EnglishExamSystemMiddleware(MiddlewareMixin):
    MFA_SETUP_EXEMPT_PREFIXES = (
        '/static/',
        '/media/',
        '/captcha/',
    )

    MFA_SETUP_EXEMPT_NAMES = {
        'mfa_verify',
        'logout',
    }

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
        if url_name in self.MFA_SETUP_EXEMPT_NAMES:
            return None

        if url_name in {'mfa_setup', 'mfa_backup_codes'} and (
                not user.mfa_enabled or request.session.get(MFA_SESSION_VERIFIED)):
            return None

        if getattr(user, 'mfa_enabled', False) and not request.session.get(MFA_SESSION_VERIFIED):
            # This also protects Django admin (which has its own login view): a
            # password-only admin session must still complete the MFA challenge.
            if is_remembered_device(user, request):
                request.session[MFA_SESSION_VERIFIED] = True
                request.session.modified = True
                return None
            request.session[MFA_PENDING_USER_ID] = user.id
            request.session[MFA_PENDING_NEXT] = request.get_full_path()
            request.session[MFA_PENDING_STARTED_AT] = timezone.now().timestamp()
            request.session.modified = True
            return redirect('mfa_verify')

        if getattr(user, 'mfa_enabled', False):
            return None

        return redirect('mfa_setup')

    def process_response(self, request, response):
        # 所有頁面加上 X-Robots-Tag，即使爬蟲無視 robots.txt 也不會被搜尋引擎收錄
        response.setdefault('X-Robots-Tag', 'noindex, nofollow')
        return response

    def process_exception(self, request, exception):
        if isinstance(exception, BaseError):
            messages.error(request, exception.message)
            return redirect(exception.redirect_url or '/')
        return None
