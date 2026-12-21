from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .definitions import UserType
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


def share_code(kind, pk):
    return signing.dumps(pk, salt='community-' + kind)


def code_id(kind, value):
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
            messages.error(request, '好友代碼無效，請確認後再試。')
            return redirect('community')
    else:
        other = identifier(request.POST.get('person'))
    if uid == other:
        messages.error(request, '不能邀請自己。')
        return redirect('community')
    low, high = sorted((uid, other))
    locked = {u.pk: u for u in User.objects.select_for_update().filter(pk__in=[low, high]).order_by('pk')}
    if other not in locked:
        messages.error(request, '找不到此使用者。')
        return redirect('community')
    me, target = locked[uid], locked[other]
    pair = Friendship.objects.select_for_update().filter(first_id=low, second_id=high).first()
    if action == 'invite_code' and pair:
        messages.info(request, '已有好友關係或邀請，請查看好友清單。')
        return redirect('community')
    if action in ('invite', 'invite_code') and not pair and (action == 'invite_code' or peers(me).filter(pk=other).exists()):
        now = timezone.now()
        if not me.invitation_window or now >= me.invitation_window + timedelta(minutes=10):
            me.invitation_window, me.invitation_count = now, 0
        if me.invitation_count >= 10:
            return HttpResponseBadRequest('邀請次數過多，請稍後再試。')
        me.invitation_count += 1
        me.save(update_fields=['invitation_window', 'invitation_count'])
        Friendship.objects.create(first_id=low, second_id=high, sender=me)
        notice = '收到好友邀請'
    elif not pair or pair.blocked:
        raise Http404
    elif action == 'block':
        pair.blocked = True
        pair.accepted = False
        pair.sender = me
        pair.save()
        notice = None
    elif action == 'remove' and pair.accepted:
        pair.delete()
        notice = None
    elif not pair.accepted and action == 'withdraw' and pair.sender_id == uid:
        pair.delete()
        notice = '已撤回好友邀請'
    elif not pair.accepted and pair.sender_id == other and action in ('accept', 'decline'):
        if action == 'accept':
            pair.accepted = True
            pair.save(update_fields=['accepted'])
            notice = '已接受好友邀請'
        else:
            pair.delete()
            notice = '已婉拒好友邀請'
    else:
        raise Http404
    if notice and target.friend_alerts:
        Proclamation.objects.create(title=notice, text=f'{me.name or "使用者"} {notice}',
                                    recipient=target, created_by=me, is_read=False)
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
            messages.error(request, '班群代碼無效，或班群已封存。')
            return redirect('community')
        if room.members.filter(pk=me.pk).exists() or room.manager_id == me.pk:
            messages.info(request, '你已在這個班群中。')
            return redirect('community')
        room.members.add(me)
        ClassroomEvent.objects.create(room=room, actor=me, action='join_code', targets=[me.pk])
        messages.success(request, '已加入班群。')
        return redirect('community')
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
            return HttpResponseBadRequest('請輸入未重複的班級名稱，最多 80 字。')
        room.name = name
        room.description = data.get('description', '').strip()
        room.notice = data.get('notice', '').strip()
        if admin and data.get('manager'):
            room.manager = get_object_or_404(User, reg_id=data['manager'].strip())
        targets = [room.manager_id]
        room.save()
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
            return HttpResponseBadRequest('請輸入 1 至 500 列帳號。')
        users = User.objects.in_bulk(rows, field_name='reg_id')
        existing = set(room.members.values_list('pk', flat=True))
        preview, errors = [], False
        for index, key in enumerate(rows, 1):
            user = users.get(key)
            error = '查無帳號' if not user else '重複或已加入' if user.pk in existing else ''
            errors |= bool(error)
            preview.append((index, key, error or user.name or '可加入'))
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
    messages.success(request, '班級資料已更新。')
    return redirect('community')


@login_required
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
        if action in ('invite', 'invite_code', 'withdraw', 'decline', 'accept', 'remove', 'block'):
            return friend_action(request, action)
        return room_action(request, action)

    admin = me.has_perm(UserType.SystemManager)
    rooms = Classroom.objects.filter(archived=False)
    if not admin:
        rooms = rooms.filter(Q(manager=me) | Q(members=me)).distinct()
    links = Friendship.objects.filter(Q(first=me) | Q(second=me)).select_related('first', 'second')
    people, linked = [], []
    for link in links:
        person = link.second if link.first_id == me.pk else link.first
        linked.append(person.pk)
        if not link.blocked:
            state = '好友' if link.accepted else '已送出' if link.sender_id == me.pk else '待回覆'
            people.append((person, state))
    query = request.GET.get('q', '').strip()
    matches = peers(me).exclude(pk__in=linked).filter(Q(name=query) | Q(reg_id=query))[:20] if query else []
    rooms = list(rooms.select_related('manager').prefetch_related('members'))
    for room in rooms:
        room.join_code = share_code('room', room.pk)
    return render(request, 'community.html', dict(admin=admin, rooms=rooms, friend_code=share_code('friend', me.pk),
                  people=people, matches=matches, query=query, replay='guide' in request.GET))
