import secrets
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.cache import never_cache
from .online_status import users_with_online_status
from .models import ChatRoom, FriendCode, FriendMessage, RoomMessage
from django.db.models import F, OuterRef, Q, Subquery
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from .definitions import UserType
from .friendship import FriendshipManager, clear_request_notice, signals
from .models import Classroom, ClassroomEvent, Friendship, Proclamation, User


def peers(user):
    users = User.objects.exclude(pk=user.pk)
    if getattr(settings, 'ALLOW_CROSS_CLASS_FRIENDS', False):
        return users
    return users.filter(rooms__in=user.rooms.filter(archived=False)).distinct()


def identifier(value):
    if not value or not value.isascii() or not value.isdigit() or len(value) > 18:
        raise Http404
    return int(value)


def class_chat(pk):
    for _ in range(6):
        try:
            with transaction.atomic():
                room, _ = ChatRoom.objects.get_or_create(
                    classroom_id=pk, defaults={'code': lambda: ''.join(
                        secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))})
                return room
        except IntegrityError:
            continue
    raise RuntimeError('Unable to allocate class code')


def share_code(kind, pk):
    if kind == 'room':
        return class_chat(pk).code
    if kind == 'friend':
        for _ in range(5):
            try:
                record, _created = FriendCode.objects.get_or_create(
                    user_id=pk, defaults={'code': lambda: ''.join(
                        secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(8))})
                return record.code
            except IntegrityError:
                continue
        raise RuntimeError('Unable to allocate friend code')
    return signing.dumps(pk, salt='community-' + kind)


def code_id(kind, value):
    if kind == 'room' and ':' not in value:
        code = value.strip().replace('-', '').upper()
        if len(code) != 6 or not code.isascii() or not code.isalnum():
            return None
        return ChatRoom.objects.filter(code=code, classroom__archived=False).values_list(
            'classroom_id', flat=True).first()
    if kind == 'friend' and ':' not in value:
        code = value.strip().replace('-', '').upper()
        if len(code) != 8 or not code.isascii() or not code.isalnum():
            return None
        return FriendCode.objects.filter(code=code).values_list('user_id', flat=True).first()
    try:
        result = signing.loads(value.strip(), salt='community-' + kind)
        return result if isinstance(result, int) and not isinstance(result, bool) and result > 0 else None
    except (signing.BadSignature, TypeError, ValueError):
        return None


def friend_action(request, action):
    uid = request.user.pk
    if action == 'invite_code':
        other = code_id('friend', request.POST.get('friend_code', ''))
        if not other:
            messages.error(request, _('Invalid friend code. Check the code and try again.'))
            return redirect('community')
    else:
        other = identifier(request.POST.get('person'))
    if uid == other:
        messages.error(request, _('You cannot invite yourself.'))
        return redirect('community')
    low, high = sorted((uid, other))
    locked = {u.pk: u for u in User.objects.select_for_update().filter(pk__in=[low, high]).order_by('pk')}
    if other not in locked:
        messages.error(request, _('User not found.'))
        return redirect('community')
    me, target = locked[uid], locked[other]
    pair = Friendship.objects.select_for_update().filter(first_id=low, second_id=high).first()
    if action == 'unblock':
        if not pair or not pair.blocked or pair.sender_id != uid:
            raise Http404
        if FriendMessage.objects.filter(friendship=pair).exists() and request.POST.get('clear_history') != 'yes':
            return HttpResponseBadRequest(_('Confirm that you want to delete the chat history for both people.'))
        pair.delete()
        messages.success(request, _('User unblocked. Send a new friend request to chat again.'))
        return redirect('community')
    if action in ('invite', 'invite_code'):
        if pair:
            if pair.blocked:
                messages.warning(request, _('You cannot send a friend request right now.'))
            elif pair.accepted:
                messages.warning(request, _('You are already friends.'))
            elif pair.sender_id == uid:
                messages.warning(request, _('You already sent a request. Wait for a reply.'))
            else:
                messages.warning(request, _('This person has already sent you a friend request. Check your incoming requests.'))
            return redirect('community')
        if action == 'invite' and not peers(me).filter(pk=other).exists():
            raise Http404
        now = timezone.now()
        if not me.invitation_window or now >= me.invitation_window + timedelta(minutes=10):
            me.invitation_window, me.invitation_count = now, 0
        if me.invitation_count >= 10:
            return HttpResponseBadRequest(_('Too many invitations. Try again later.'))
        me.invitation_count += 1
        me.save(update_fields=['invitation_window', 'invitation_count'])
        pair = Friendship.objects.create(first_id=low, second_id=high, sender=me)
        signals.friendship_request_created.send(sender=pair, actor=me, target=target)
        messages.success(request, _('Friend request sent.'))
    elif not pair or pair.blocked:
        raise Http404
    elif action in ('remove', 'block') and (action == 'block' or pair.accepted):
        Proclamation.objects.filter(audience='friend_chat', is_read=False).filter(
            Q(recipient=me, created_by=target) | Q(recipient=target, created_by=me)
        ).update(is_read=True)
        if action == 'remove':
            pair.delete()
            return redirect('community')
        pair.blocked = True
        pair.accepted = False
        pair.sender = me
        pair.save()
        clear_request_notice(me, target)
        messages.success(request, _('User blocked. You can manage blocked users in your block list.'))
    elif not FriendshipManager.resolve(pair, me, target, action):
        raise Http404
    else:
        messages.success(request, {
            'accept': _('You are now friends.'),
            'decline': _('Friend request declined.'),
            'withdraw': _('Friend request withdrawn.'),
        }[action])
    return redirect('community')


def room_action(request, action):
    data, me = request.POST, request.user
    admin = me.has_perm(UserType.SystemManager)
    name = data.get('name', '').strip()
    targets = []
    if action == 'join_code':
        room_id = code_id('room', data.get('room_code', ''))
        room = Classroom.objects.select_for_update().filter(pk=room_id, archived=False).first() if room_id else None
        if not room:
            messages.error(request, _('The class code is invalid or the class has been archived.'))
            return redirect('classrooms')
        if room.members.filter(pk=me.pk).exists() or room.manager_id == me.pk:
            messages.info(request, _('You are already in this class.'))
            return redirect('classrooms')
        room.members.add(me)
        ClassroomEvent.objects.create(room=room, actor=me, action='join_code', targets=[me.pk])
        messages.success(request, _('You joined the class.'))
        return redirect('classrooms')
    if action == 'create':
        if not admin:
            raise Http404
        room = Classroom(manager=me)
    else:
        room = get_object_or_404(Classroom.objects.select_for_update(), pk=identifier(data.get('room')), archived=False)
        if not admin and room.manager_id != me.pk:
            raise Http404
    if action in ('create', 'edit'):
        if not name or len(name) > 80 or Classroom.objects.exclude(pk=room.pk).filter(name=name).exists():
            return HttpResponseBadRequest(_('Enter a unique class name of up to 80 characters.'))
        room.name = name
        room.description = data.get('description', '').strip()
        room.notice = data.get('notice', '').strip()
        if admin and data.get('manager'):
            room.manager = get_object_or_404(User, reg_id=data['manager'].strip())
        targets = [room.manager_id]
        room.save()
        class_chat(room.pk)
    elif action == 'archive':
        room.archived = True
        room.save(update_fields=['archived'])
    elif action == 'remove_member':
        member = get_object_or_404(room.members, pk=identifier(data.get('person')))
        targets = [member.pk]
        room.members.remove(member)
    elif action in ('preview', 'import'):
        raw = data.get('accounts', '')
        rows = [line.strip() for line in raw.splitlines()]
        if not 1 <= len(rows) <= 500:
            return HttpResponseBadRequest(_('Enter 1 to 500 accounts, one per line.'))
        users = User.objects.in_bulk(rows, field_name='reg_id')
        existing = set(room.members.values_list('pk', flat=True))
        preview, errors = [], False
        for index, key in enumerate(rows, 1):
            user = users.get(key)
            error = ''
            if not user:
                error = _('Account not found')
            elif user.pk in existing:
                error = _('Duplicate or already a member')
            errors |= bool(error)
            preview.append((index, key, error or user.name or _('Ready to add')))
            if not error:
                existing.add(user.pk)
                targets.append(user.pk)
        if action == 'preview' or errors or request.session.pop('room_preview', None) != [room.pk, rows, targets]:
            if not errors:
                request.session['room_preview'] = [room.pk, rows, targets]
            return render(request, 'community.html', dict(preview=preview, errors=errors, raw=raw, room=room))
        room.members.add(*targets)
    else:
        raise Http404
    ClassroomEvent.objects.create(room=room, actor=me, action=action, targets=targets)
    messages.success(request, _('Class updated.'))
    return redirect('classrooms')


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
@transaction.atomic
def community(request):
    me = request.user
    if request.method == 'POST':
        action = request.POST.get('action')
        if action in ('guide_done', 'preferences'):
            if action == 'preferences':
                me.guide_enabled = 'guide' in request.POST
                me.friend_alerts = 'alerts' in request.POST
            me.guide_done = True
            me.save(update_fields=['guide_enabled', 'guide_done', 'friend_alerts'])
            if action == 'guide_done':
                return redirect('Homepage')
            return redirect('community')
        if action in ('invite', 'invite_code', 'withdraw', 'decline', 'accept', 'remove', 'block', 'unblock'):
            return friend_action(request, action)
        if action == 'new_group':
            name = request.POST.get('name', '').strip()
            ids = {identifier(v) for v in request.POST.getlist('friends')}
            if not name or len(name) > 60 or len(ids) < 2:
                messages.error(request, _('Enter a group name and select at least two friends.'))
                return redirect('community')
            pairs = Friendship.objects.select_for_update().filter(
                Q(first=me, second_id__in=ids) | Q(second=me, first_id__in=ids),
                accepted=True, blocked=False)
            if {b if a == me.pk else a for a, b in pairs.values_list('first_id', 'second_id')} != ids:
                raise Http404
            group = ChatRoom.objects.create(name=name)
            group.members.add(me, *ids)
            return redirect(reverse('community') + '?group=' + str(group.pk))
        if action == 'leave_group':
            group = get_object_or_404(
                me.chat_groups.select_for_update(), pk=identifier(request.POST.get('group')),
                classroom=None, archived_at=None,
            )
            group.members.remove(me)
            if not group.members.exists():
                # Keep the message history until a retention policy is agreed.
                group.archived_at = timezone.now()
                group.save(update_fields=['archived_at'])
            return redirect('community')
        return room_action(request, action)

    classes = request.resolver_match.url_name == 'classrooms'
    admin = me.has_perm(UserType.SystemManager)
    rooms = Classroom.objects.filter(archived=False)
    if not admin:
        rooms = rooms.filter(Q(manager=me) | Q(members=me)).distinct()
    if classes:
        rooms = list(rooms.select_related('manager', 'chatroom').prefetch_related('members'))
        for room in rooms:
            room.chat = getattr(room, 'chatroom', None) or class_chat(room.pk)
            room.join_code = room.chat.code
            room.can_chat = me.pk == room.manager_id or me in room.members.all()
        return render(request, 'community.html', dict(classes=True, admin=admin, rooms=rooms))
    links = ordered_links(me).select_related('first', 'second')
    contacts = FriendshipManager(me, links)
    online = online_friends(me)
    for person in contacts.friends:
        person.online = person.pk in online
    query = request.GET.get('q', '').strip()[:50]
    matches = []
    if query:
        matches = peers(me).exclude(pk__in=contacts.linked_ids).filter(
            Q(name__icontains=query) | Q(reg_id__iexact=query)
        ).order_by('name', 'pk')[:20]
    return render(request, 'community.html', dict(friend_code=share_code('friend', me.pk),
                  groups=me.chat_groups.filter(classroom=None, archived_at=None).prefetch_related('members').order_by('-pk'),
                  contacts=contacts, matches=matches, query=query, replay='guide' in request.GET))


def ordered_links(me):
    latest = FriendMessage.objects.filter(friendship_id=OuterRef('pk')).order_by('-pk')
    return Friendship.objects.filter(Q(first=me) | Q(second=me)).annotate(
        last_activity=Subquery(latest.values('created')[:1])
    ).order_by('-accepted', F('last_activity').desc(nulls_last=True), '-pk')


def online_friends(me):
    pairs = Friendship.objects.filter(accepted=True, blocked=False)
    return set(users_with_online_status().filter(is_online=True).filter(
        Q(pk__in=pairs.filter(first=me).values('second_id')) |
        Q(pk__in=pairs.filter(second=me).values('first_id'))
    ).values_list('pk', flat=True))


@login_required
@never_cache
@require_http_methods(['GET'])
def friend_presence(request):
    me = request.user
    pairs = ordered_links(me).filter(accepted=True, blocked=False)
    if request.GET.get('contacts') == '1':
        contacts = []
        for pair in pairs.select_related('first', 'second').only(
                'first__name', 'second__name', 'first__photo', 'second__photo', 'first_id', 'second_id'):
            friend = pair.second if pair.first_id == me.pk else pair.first
            contacts.append({'id': friend.pk, 'name': friend.name or _('User'),
                             'avatar': friend.avatar_url, 'url': reverse('friend_chat', args=[pair.pk])})
        groups = accessible_chats(me).select_related('classroom').order_by('-pk')
        return JsonResponse({'online': list(online_friends(me)), 'contacts': contacts, 'groups': [
            {'id': g.pk, 'name': g.classroom.name if g.classroom_id else g.name,
             'classroom': bool(g.classroom_id), 'url': reverse('room_chat', args=[g.pk])}
            for g in groups]})
    order = [b if a == me.pk else a for a, b in pairs.values_list('first_id', 'second_id')]
    return JsonResponse({'online': list(online_friends(me)), 'order': order})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
@transaction.atomic
def friend_chat(request, pair_id):
    me = request.user
    pairs = Friendship.objects.filter(Q(first=me) | Q(second=me), accepted=True, blocked=False)
    if request.method == 'POST':
        pairs = pairs.select_for_update()
    pair = get_object_or_404(pairs, pk=pair_id)
    if request.method == 'POST':
        other = pair.second_id if pair.first_id == me.pk else pair.first_id
        if 'seen' in request.POST:
            seen = identifier(request.POST['seen'])
            latest = FriendMessage.objects.filter(friendship=pair, sender_id=other).order_by('-pk').first()
            if latest and latest.pk == seen:
                Proclamation.objects.filter(recipient=me, created_by_id=other, audience='friend_chat',
                                            is_read=False).update(is_read=True)
                return JsonResponse({'seen': True})
            return JsonResponse({'seen': False})
        body = request.POST.get('body', '').strip()
        if not body or len(body) > 1000:
            return JsonResponse({'error': _('Enter 1 to 1000 characters.')}, status=400)
        FriendMessage.objects.create(friendship=pair, sender=me, body=body)
        if User.objects.filter(pk=other, friend_alerts=True).exists():
            Proclamation.objects.get_or_create(
                recipient_id=other, created_by=me, audience='friend_chat', is_read=False,
                defaults={'title': '好友新訊息', 'text': f'{me.name or "好友"} 傳來新訊息，點選查看對話。'})
        return JsonResponse({'sent': True}, status=201)
    return message_page(request, FriendMessage.objects.filter(friendship=pair))


def accessible_chats(user):
    classes = Classroom.objects.filter(Q(manager=user) | Q(members=user), archived=False)
    return ChatRoom.objects.filter(Q(classroom__in=classes) |
                                   Q(classroom=None, archived_at=None, pk__in=user.chat_groups.all()))


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
@transaction.atomic
def room_chat(request, room_id):
    rooms = accessible_chats(request.user)
    if request.method == 'POST':
        rooms = rooms.select_for_update()
    room = get_object_or_404(rooms, pk=room_id)
    if request.method == 'POST':
        body = request.POST.get('body', '').strip()
        if not body or len(body) > 1000:
            return JsonResponse({'error': _('Enter 1 to 1000 characters.')}, status=400)
        RoomMessage.objects.create(room=room, sender=request.user, body=body)
        return JsonResponse({'sent': True}, status=201)
    return message_page(request, room.roommessage_set.select_related('sender'), group=True)


def message_page(request, history, group=False):
    me = request.user
    if request.GET.get('before'):
        history = history.filter(pk__lt=identifier(request.GET['before']))
    after = request.GET.get('after')
    if after:
        history = history.filter(pk__gt=identifier(after))
    rows = list(history.order_by('pk' if after else '-pk')[:51])
    page = rows[:50] if after else reversed(rows[:50])
    return JsonResponse({'more': len(rows) > 50, 'messages': [
        {'id': m.pk, 'mine': m.sender_id == me.pk, 'body': m.body, 'time': m.created.isoformat(),
         **({'sender': m.sender.name or f'#{m.sender_id}'} if group else {})}
        for m in page]})


@login_required
@never_cache
@require_http_methods(['GET'])
def chat_alerts(request):
    me = request.user
    if not me.friend_alerts:
        return JsonResponse({'alerts': []})
    unread = Proclamation.objects.filter(
        recipient=me, audience='friend_chat', is_read=False).order_by()
    notices = dict(unread.values_list('created_by_id', 'pk'))
    pairs = Friendship.objects.filter(accepted=True, blocked=False).filter(
        Q(first=me, second_id__in=list(notices)) | Q(second=me, first_id__in=list(notices))
    ).select_related('first', 'second')
    alerts = []
    for pair in pairs:
        sender = pair.second if pair.first_id == me.pk else pair.first
        alerts.append({'id': notices[sender.pk], 'sender': sender.pk, 'name': sender.name or _('Friend')})
    return JsonResponse({'alerts': alerts})
