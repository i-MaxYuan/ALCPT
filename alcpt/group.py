from django.views.decorators.http import require_POST

from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render, redirect

from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist
from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage

from alcpt.decorators import permission_check
from alcpt.definitions import UserType
from alcpt.models import Group, User

from django.views.generic import View
from alcpt.views import OnlineUserStat
from django.utils.decorators import method_decorator

@method_decorator(permission_check(UserType.TestManager),name='dispatch')
@method_decorator(require_http_methods(["GET"]),name='get')
class GroupList(View,OnlineUserStat):

    template_name = 'group/testee_group_list.html'

    def do_content_works(self,request):
        group_name = request.GET.get('group_name')

        if group_name:
            groups = Group.objects.filter(name__contains=group_name)
        else:
            groups = Group.objects.all()

        page = request.GET.get('page', 1)
        paginator = Paginator(groups, 10)

        try:
            groupList = paginator.page(page)
        except PageNotAnInteger:
            groupList = paginator.page(1)
        except EmptyPage:
            groupList = paginator.page(paginator.num_pages)

        return dict(groupList=groupList, paginator=paginator)


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class GroupCreate(View,OnlineUserStat):

    template_name = 'group/testee_group_create.html'

    def do_content_works(self,request):
        return {}

    def post(self,request):
        group_name = request.POST.get('group_name', '').strip()
        if not group_name or len(group_name) > 255:
            return HttpResponseBadRequest('請輸入 1 到 255 字的群組名稱。')
        try:
            with transaction.atomic():
                group = Group.objects.create(name=group_name, created_by=request.user)
        except IntegrityError:
            if not Group.objects.filter(name=group_name).exists():
                raise
            messages.error(request, "Failed created, this name has existed.")
            return render(request, self.template_name)

        messages.success(request, 'Successfully created.')
        return redirect('testee_group_edit', group_id=group.id)


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class GroupEdit(View, OnlineUserStat):

    template_name = 'group/testee_group_edit.html'

    @staticmethod
    def testees():
        flag = UserType.Testee.value[0]
        return User.objects.alias(testee_flag=F('privilege').bitand(flag)).filter(testee_flag=flag)

    def do_content_works(self, request, group_id):
        group = get_object_or_404(Group, pk=group_id)
        paginator = Paginator(self.testees().select_related('student').order_by('pk'), 10)
        page = paginator.get_page(request.GET.get('page', 1))
        member_ids = set(group.member.filter(pk__in=[u.pk for u in page]).values_list('pk', flat=True))
        return dict(group=group, groupList=page, paginator=paginator, member_ids=member_ids)

    @transaction.atomic
    def post(self, request, group_id):
        group = get_object_or_404(Group.objects.select_for_update(), pk=group_id)
        initial = set(request.POST.getlist('initial_testee'))
        selected = set(request.POST.getlist('testee'))
        # Apply only changes from the rendered page. Other pages and concurrent additions stay intact.
        changed = initial ^ selected
        if any(not value.isascii() or not value.isdecimal() or len(value) > 18 for value in changed):
            return HttpResponseBadRequest('受測者編號無效。')
        eligible = {str(pk) for pk in self.testees().filter(pk__in=changed).values_list('pk', flat=True)}
        if eligible != changed:
            return HttpResponseBadRequest('受測資格已變更，請重新載入名單。')
        if changed:
            group.member.remove(*(initial - selected))
            group.member.add(*(selected - initial))
            group.save(update_fields=['update_time'])
        messages.success(request, 'Update group member successfully.')
        return redirect('testee_group_list')


@permission_check(UserType.TestManager)
@require_POST
def group_delete(request, group_id):
    try:
        group = Group.objects.get(id=group_id)
        group.member.clear()
        group.delete()
        messages.success(request, "Successfully deleted.")
        return redirect(request.META.get('HTTP_REFERER'))
    except ObjectDoesNotExist:
        messages.error(request, "Group does not exist, group id - {}".format(group_id))
        return redirect(request.META.get('HTTP_REFERER'))


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class GroupContent(View,OnlineUserStat):

    template_name = 'group/testee_group_member_list.html'

    def do_content_works(self,request,group_id):
        try:
            group = Group.objects.get(id=group_id)
            paginator = Paginator(group.member.order_by('pk'), 10)
            page = paginator.get_page(request.GET.get('page', 1))
            return dict(group_members=page, groupList=page, paginator=paginator)
        except ObjectDoesNotExist:
            messages.error(request, 'Group does not exist, group id: {}'.format(group_id))
            return redirect('testee_group_list')
