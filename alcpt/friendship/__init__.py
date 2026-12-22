"""ALCPT adaptation of django-friendship 1.12.0 (BSD-3-Clause).

https://github.com/revsys/django-friendship/tree/671301a3a9fa998853d65a9286bc3f546233f566
See LICENSE.txt. signals.py contains the invitation signals from upstream.
FriendshipManager and request transitions are adapted from friendship/models.py.
ALCPT stores one ordered pair per relationship, including pending and blocked
pairs, so reads use a single snapshot instead of separate tables and caches.
"""
from django.dispatch import receiver

from ..models import Proclamation
from . import signals


class FriendshipManager:
    def __init__(self, user, pairs):
        self.friends = []
        self.requests = []
        self.sent_requests = []
        self.blocking = []
        self.linked_ids = set()
        for pair in pairs:
            other = pair.second if pair.first_id == user.pk else pair.first
            self.linked_ids.add(other.pk)
            outgoing = pair.sender_id == user.pk
            if pair.blocked:
                if outgoing:
                    other.has_history = pair.last_activity is not None
                    self.blocking.append(other)
            elif pair.accepted:
                other.chat_id = pair.pk
                self.friends.append(other)
            elif outgoing:
                self.sent_requests.append(other)
            else:
                self.requests.append(other)

    @staticmethod
    def resolve(pair, actor, target, action):
        # The caller locks both accounts and the relationship in one transaction.
        if pair.accepted or pair.blocked:
            return False
        if action == 'withdraw' and pair.sender_id == actor.pk:
            event = signals.friendship_request_canceled
        elif action == 'accept' and pair.sender_id == target.pk:
            pair.accepted = True
            pair.save(update_fields=['accepted'])
            event = signals.friendship_request_accepted
        elif action == 'decline' and pair.sender_id == target.pk:
            event = signals.friendship_request_rejected
        else:
            return False
        event.send(sender=pair, actor=actor, target=target)
        if not pair.accepted:
            pair.delete()
        return True


@receiver(signals.friendship_request_created)
@receiver(signals.friendship_request_rejected)
@receiver(signals.friendship_request_canceled)
@receiver(signals.friendship_request_accepted)
def notify_request(sender, signal, actor, target, **kwargs):
    title = {
        signals.friendship_request_created: '收到好友邀請',
        signals.friendship_request_rejected: '已婉拒好友邀請',
        signals.friendship_request_canceled: '已撤回好友邀請',
        signals.friendship_request_accepted: '已接受好友邀請',
    }[signal]
    if signal is not signals.friendship_request_created:
        clear_request_notice(actor, target)
    if target.friend_alerts:
        Proclamation.objects.create(
            title=title, text=f'{actor.name or "使用者"} {title}',
            audience='friend_req' if signal is signals.friendship_request_created else 'friend_event',
            recipient=target, created_by=actor, is_read=False,
        )


def clear_request_notice(a, b):
    Proclamation.objects.filter(
        audience='friend_req', recipient__in=[a, b], created_by__in=[a, b], is_read=False
    ).update(is_read=True)
