from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.http import HttpResponseRedirect
from .exceptions import PermissionWrongError
from . import registration


# Function's permission authorize user to use that function
def permission_check(required_privilege, *alternatives):
    def decorator(view):
        @login_required
        def check(request, *args, **kwargs):
            if not required_privilege:
                raise ValueError("Missing required_privilege")

            if not any(request.user.has_perm(role) for role in (required_privilege, *alternatives)):
                raise PermissionDenied

            # 檢查 session
            if request.COOKIES.get('sessionid') != getattr(request.user, 'browser', None):
                relogin = True
                registration.logout(request, relogin)
                return redirect('login')

            return view(request, *args, **kwargs)
        return check
    return decorator



# customized redirect
def custom_redirect(url_name, *args, **kwargs):
    from django.urls import reverse
    from urllib.parse import urlencode
    url = reverse(url_name, args=args)
    params = urlencode(kwargs)
    return HttpResponseRedirect(url + "?%s" % params)
