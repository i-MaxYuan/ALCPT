from django.db.models import Q
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist

from alcpt.decorators import permission_check, login_required
from alcpt.models import User, Proclamation
from alcpt.definitions import UserType
from django.utils.translation import gettext as _ #translation
from django.views.generic import View
from django.utils.decorators import method_decorator
from alcpt.views import OnlineUserStat

@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
# def create(request):
#     if request.method == 'POST':
#         title = request.POST.get('p_title')
#         text = request.POST.get('p_text')
#         Proclamation.objects.create(title=title, text=text, is_public=True, created_by=request.user)

#         messages.success(request, _("Create Successfully"))
#         return redirect('Homepage')
#     else:
#         return render(request, 'proclamation/proclamation_create.html', locals())
class ProclamationCreateView(View,OnlineUserStat):
    
    template_name = 'proclamation/proclamation_create.html'
    
    def do_content_works(self, request):
        return {}
    
    def post(self, request):
        title = request.POST.get('p_title')
        text = request.POST.get('p_text')
        Proclamation.objects.create(title=title,  
                                    text=text,
                                    is_public=True,
                                    created_by=request.user)
        messages.success(request, _("Create Successfully"))
        return redirect('Homepage')


@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
# def edit(request, proclamation_id):
#     try:
#         proclamation = Proclamation.objects.get(id=proclamation_id)
#     except ObjectDoesNotExist:
#         messages.error(request, _("Proclamation doesn't exist, proclamation id: ")+(proclamation_id))
#         return redirect(request.META.get('HTTP_REFERER'))

#     if request.method == 'POST':
#         proclamation.title = request.POST.get('p_title')
#         proclamation.text = request.POST.get('p_text')
#         proclamation.save()
#         messages.success(request, _('Update Successfully. proclamation title - ') + proclamation.title)
#         # return redirect(request.META.get('HTTP_REFERER'))
#         return redirect('Homepage')
#     else:
#         return render(request, 'proclamation/proclamation_edit.html', locals())
class ProclamationEditView(View,OnlineUserStat):
    
    template_name = 'proclamation/proclamation_edit.html'
    
    def do_content_works(self,request,proclamation_id):
        proclamation = Proclamation.objects.get(id=proclamation_id)
        return dict(proclamation=proclamation)
    
    def post(self,request,proclamation_id):
        try:
            proclamation = Proclamation.objects.get(id=proclamation_id)
        except ObjectDoesNotExist:
            messages.error(request, _("Proclamation doesn't exist, proclamation id: ")+(proclamation_id))
            return redirect(request.META.get('HTTP_REFERER'))
        proclamation.title=request.POST.get('p_title')
        proclamation.text=request.POST.get('p_text')
        proclamation.save()
        messages.success(request, _('Update Successfully. proclamation title - ') + proclamation.title)
        return redirect('Homepage')
    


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



@permission_check(UserType.SystemManager)
def delete(request, proclamation_id):
    try:
        proclamation = Proclamation.objects.get(id=proclamation_id)
        if proclamation.is_public:
            proclamation.delete()
            messages.success(request, _("Successfully deleted"))
        else:
            messages.warning(request, _("Failed deleted"))
    except ObjectDoesNotExist:
        messages.error(request, _("Proclamation doesn't exist, proclamation id: ")+proclamation_id)
        return redirect('Homepage')
    return redirect('Homepage')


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


@method_decorator(login_required,name='dispatch')
# def detail(request, proclamation_id):
#     try:
#         proclamation = Proclamation.objects.get(id=proclamation_id)
#         proclamation.is_read = True
#         proclamation.save()
#         time = proclamation.text.split('\n')[0][12:]
#         duration = proclamation.text.split('\n')[1][10:-9]
#         return render(request, 'proclamation/proclamation_detail.html', locals())
#     except ObjectDoesNotExist:
#         return redirect('Homepage')
class ProclamationDetailView(View,OnlineUserStat):
    
    template_name='proclamation/proclamation_detail.html'
    
    def do_content_works(self,request,proclamation_id):
        try:
            proclamation = Proclamation.objects.get(Q(is_public=True) | Q(recipient=request.user), pk=proclamation_id)
            if not proclamation.is_public:
                proclamation.is_read = True
                proclamation.save(update_fields=['is_read'])
            lines = proclamation.text.splitlines()
            time = lines[0][12:] if lines else ''
            duration = lines[1][10:-9] if len(lines) > 1 else ''
            return dict(proclamation=proclamation,time=time,duration=duration)
        except ObjectDoesNotExist:
            return redirect('Homepage')


@method_decorator(login_required,name='dispatch')
# def notification_center(request):
#     notifications = request.user.proclamation_set.all()

#     #   這樣寫總覺得不太對，期待後進學弟妹完善
#     if request.method == 'POST':
#         proclamations = request.POST.getlist('proclamation')
        
#         for proclamation_id in proclamations:
#             proclamation = Proclamation.objects.get(id=proclamation_id)
#             proclamation.delete()
    
#         messages.success(request, _("Successfully deleted"))
#     return render(request,'proclamation/notification_center.html',locals())
class NotificationCenterView(View,OnlineUserStat):
    
    template_name= 'proclamation/notification_center.html'
    
    def do_content_works(self,request):
        notifications=request.user.proclamation_set.all()
        return dict(notifications=notifications)
     
    def post(self,request):
        _selected(request).delete()
        return redirect('notification_center')


@login_required
@require_POST
def notification_delete(request, proclamation_id):
    request.user.proclamation_set.filter(pk=proclamation_id, is_public=False).delete()
    return redirect('notification_center')
