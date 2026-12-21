from django.contrib.sessions.models import Session
from django.db.models import Exists, OuterRef
from django.utils import timezone

from .models import User


def users_with_online_status():
    active_sessions = Session.objects.filter(session_key=OuterRef('browser'), expire_date__gt=timezone.now())
    return User.objects.annotate(is_online=Exists(active_sessions))


def online_counts(request):
    if hasattr(request, '_online_counts'):
        return request._online_counts
    users = users_with_online_status()
    request._online_counts = {'online_num': users.filter(is_online=True).count(), 'reg_num': users.count()}
    return request._online_counts
