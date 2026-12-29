import json
import re
import secrets
from contextlib import ExitStack
from io import BytesIO
from string import punctuation
from zipfile import ZipFile

import xlrd
from botocore.exceptions import BotoCoreError, ClientError
from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.http import FileResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import View
from PIL import Image

from alcpt.decorators import login_required, permission_check
from alcpt.definitions import AchievementCategory, Identity, UserType
from alcpt.forms import AchievementForm, ReportForm
from alcpt.managerfuncs import systemmanager
from alcpt.models import (
    Achievement,
    Department,
    Friendship,
    OnlineStatus,
    Reply,
    Report,
    ReportCategory,
    Squadron,
    Student,
    User,
)
from alcpt.proclamation import notify
from alcpt.views import FromWhere, OnlineUserStat

from .email import issue_token


@permission_check(UserType.SystemManager, UserType.Testee)
@require_http_methods(['GET', 'HEAD'])
@cache_control(private=True, max_age=300)
def achievement_image(request, achievement_id):
    achievement = get_object_or_404(Achievement, pk=achievement_id)
    trophy = achievement.trophy
    fallback = static('images/achievement/trophy.png')
    if not trophy:
        return redirect(fallback)
    if trophy.name.startswith('photos/default_badge_'):
        fallback = static('images/achievement/badge.png')
    return _stored_image(trophy, fallback)


@login_required
@require_http_methods(['GET', 'HEAD'])
@cache_control(private=True, no_store=True)
def user_avatar(request, user_id):
    return _profile_image(request, user_id, 'photo')


@login_required
@require_http_methods(['GET', 'HEAD'])
@cache_control(private=True, no_store=True)
def user_cover(request, user_id):
    return _profile_image(request, user_id, 'cover_photo')


def _profile_image(request, user_id, field):
    if request.user.pk == user_id:
        owner = request.user
    else:
        if not request.user.has_perm(UserType.SystemManager):
            first, second = sorted((request.user.pk, user_id))
            if field != 'photo' or not Friendship.objects.filter(
                first_id=first, second_id=second, accepted=True, blocked=False
            ).exists():
                raise PermissionDenied
        owner = get_object_or_404(User.objects.only(field), pk=user_id)
    fallback = static('images/default-avatar.png')
    image = getattr(owner, field)
    if not image:
        return redirect(fallback)
    return _stored_image(image, fallback)


def _stored_image(field, fallback):
    # Never expose a client-supplied media path or serve arbitrary uploads as HTML.
    try:
        with ExitStack() as stack:
            source = stack.enter_context(field.storage.open(field.name, 'rb'))
            with Image.open(source, formats=['PNG', 'JPEG', 'GIF', 'WEBP']) as image:
                mime = Image.MIME[image.format]
                image.verify()
            source.seek(0)
            response = FileResponse(source, content_type=mime)
            stack.pop_all()  # FileResponse owns the handle until streaming completes.
            return response
    except (BotoCoreError, ClientError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return redirect(fallback)


@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class AchievementList(View,OnlineUserStat):

    template_name = 'achievement/achievement_list.html'    
   
    def do_content_works(self,request): # list_achievements
        return {'achievements':Achievement.objects.all()}


@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class AchievementCreate(View,OnlineUserStat):

    template_name = 'achievement/achievement_create.html'
   
    def do_content_works(self,request):
        return {'achievement_categories':AchievementCategory.__members__.values()}
   
    def post(self, request):
        form = AchievementForm(request.POST, request.FILES)
        if not form.is_valid():
            messages.error(request, form.errors.as_text())
            return redirect('achievement_create')
        name = form.cleaned_data['name']
        if Achievement.objects.filter(name=name).exists():
            messages.error(request, _('The achievement name {name} is already in use.').format(name=name))
            return redirect('achievement_create')
        with transaction.atomic():
            form.save()
        messages.success(request, _('Successfully created.'))
        return redirect('achievement_list')


# 使用者列表
@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
class UserList(View, OnlineUserStat):

    template_name = 'user/index.html'

    def do_content_works(self, request):
        # 關鍵字搜尋
        keywords = {
            'name': request.GET.get('name')
        }

        # 過濾特殊字符
        if keywords['name'] and any(char in punctuation for char in keywords['name']):
            keywords['name'] = None
            messages.warning(request, "Name cannot contain any special character.")

        # 其他篩選條件
        for keyword in ['department', 'grade', 'squadron']:
            try:
                keywords[keyword] = int(request.GET.get(keyword))
            except (KeyError, TypeError, ValueError):
                keywords[keyword] = None

        if keywords['department']:
            try:
                keywords['department'] = Department.objects.get(id=keywords['department'])
            except ObjectDoesNotExist:
                keywords['department'] = None

        if keywords['squadron']:
            try:
                keywords['squadron'] = Squadron.objects.get(id=keywords['squadron'])
            except ObjectDoesNotExist:
                keywords['squadron'] = None

        # 取得使用者列表
        query_content, users = systemmanager.query_users(**keywords)
        users = users.order_by('-last_login')  # 依最後登入時間排序

        # 分頁
        page_str = request.GET.get('page', '1')
        try:
            page = int(page_str)
            if page < 1:
                page = 1
        except (ValueError, TypeError):
            page = 1

        paginator = Paginator(users, 8)
        try:
            userList = paginator.page(page)
        except (PageNotAnInteger, EmptyPage):
            # 如果頁碼非法或超出範圍，顯示第一頁
            userList = paginator.page(1)

        # 產生 query string（排除 page）
        query_dict = request.GET.copy()
        query_dict.pop('page', None)
        query_content = urlencode(query_dict)

        return {
            'departments': Department.objects.all(),
            'squadrons': Squadron.objects.all(),
            'privileges': UserType.__members__,
            'keywords': keywords,
            'userList': userList,
            'query_content': query_content
        }


def activation_page(request, users):
    links = [(u.reg_id, settings.SITE_URL.rstrip('/') + reverse('password_reset', args=[issue_token(u, 'reset')]))
             for u in users]
    response = render(request, 'user/activation.html', {'links': links})
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response


# 新增使用者（單一）
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class UserCreate(View,OnlineUserStat):
   
    template_name = 'user/create_user.html'
   
    privileges = UserType.__members__.values()
    identities = Identity.__members__.values()
    departments = Department.objects.all()
    squadrons = Squadron.objects.all()
   
    def do_content_works(self,request):
        return dict(privileges = self.privileges,
                    identities = self.identities,
                    departments = self.departments,
                    squadrons = self.squadrons)
   
    @transaction.atomic
    def post(self, request):
        reg_id = request.POST.get('reg_id', '').strip()
        stu_id = request.POST.get('stu_id', '').strip()
        privilege_value = sum(role.value[0] for role in UserType
                              if str(role.value[0]) in request.POST.getlist('privileges'))
        if not privilege_value or not 1 <= len(reg_id) <= 50 or request.POST.get('identity') not in ('1','2','3'):
            return HttpResponseBadRequest(_('Check the account, identity and roles.'))
        try:
            identity = int(request.POST.get('identity'))
   
            if identity == 2:
               
                if stu_id:
                    #判斷stu_id是否存在
                    if Student.objects.all().filter(stu_id=stu_id):
                        messages.error(request, _('Student ID {id} is already in use.').format(id=stu_id))
                        return redirect('user_create')
                       
                    else:
                        new_user = User.objects.create_user(reg_id=reg_id, privilege=privilege_value, password=None)
                        new_user.identity = identity
                        new_user_stu = Student.objects.create(stu_id=stu_id, user=new_user)
                        OnlineStatus.objects.create(user=new_user)  #新增上線狀態欄位
                         
                        if request.POST.get('department'):
                            new_user_stu.department = Department.objects.get(id=int(request.POST.get('department')))
   
                        if request.POST.get('squadron'):
                            new_user_stu.squadron = Squadron.objects.get(id=int(request.POST.get('squadron')))
   
                        if request.POST.get('grade'):
                            new_user_stu.grade = request.POST.get('grade')

                        new_user.save()
                        new_user_stu.save()


                        messages.success(request, _('Successfully Created - User, Student'))
                        return activation_page(request, [new_user])

                else:
                    messages.warning(request, _('Please input the student ID.'))
                    return redirect('user_create')
                   

            else:
                new_user = User.objects.create_user(reg_id=reg_id, privilege=privilege_value, password=None)
                new_user.identity = identity
                new_user.save()
                OnlineStatus.objects.create(user=new_user)
                messages.success(request, _('Successfully Created - User'))

                if stu_id:
                    messages.warning(request, _('You are not student.'))

                return activation_page(request, [new_user])

        except IntegrityError:
            messages.error(request, _('Account {id} is already in use.').format(id=reg_id))
            return redirect('user_create')


# 新增使用者（多重）
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class UserMultiCreate(View,OnlineUserStat):

    template_name = 'user/multi_create_user.html'

    def do_content_works(self,request):
        return dict(privileges = UserType.__members__)

    def post(self, request):
        if 'confirm' in request.POST:
            batch = request.session.pop('user_batch', None)
            if not batch or batch['nonce'] != request.POST['confirm']:
                return HttpResponseBadRequest(_('The preview expired. Upload the file again.'))
            try:
                with transaction.atomic():
                    users = []
                    for account, name, identity, student in batch['rows']:
                        user = User.objects.create_user(account, name=name, identity=int(identity),
                                                        privilege=batch['privilege'])
                        OnlineStatus.objects.get_or_create(user=user)
                        if identity == '2':
                            Student.objects.create(user=user, stu_id=student)
                        users.append(user)
                    return activation_page(request, users)
            except IntegrityError:
                return HttpResponseBadRequest(_('Duplicate account or student ID. No rows were imported.'))

        request.session.pop('user_batch', None)
        upload = request.FILES.get('users_file')
        roles = [role for role in UserType if request.POST.get(str(role))]
        if not upload or upload.size > 5000000 or not roles:
            return HttpResponseBadRequest(_('Select at least one role and a spreadsheet no larger than 5 MB.'))
        try:
            if upload.name.lower().endswith('.xlsx'):
                from openpyxl import load_workbook
                stream = BytesIO(upload.read())
                with ZipFile(stream) as archive:
                    if sum(entry.file_size for entry in archive.infolist()) > 30000000:
                        raise ValueError
                book = load_workbook(stream, read_only=True, data_only=True)
                rows = list(book.worksheets[0].iter_rows(max_row=501, max_col=4, values_only=True))
                book.close()
            elif upload.name.lower().endswith('.xls'):
                table = xlrd.open_workbook(file_contents=upload.read()).sheet_by_index(0)
                rows = [table.row_values(i)[:4] for i in range(min(501, table.nrows))]
            else:
                raise ValueError
        except Exception:
            return HttpResponseBadRequest(_('Unable to read the file. Choose a valid .xls or .xlsx file.'))
        preview, valid, accounts, students = [], [], set(), set()
        for index, row in enumerate(rows, 1):
            values = [str(int(v) if isinstance(v, float) and v.is_integer() else v).strip()
                      if v is not None else '' for v in row]
            if not any(values):
                continue
            account, name, identity, student = (values + ['']*4)[:4]
            error = ''
            if index > 500:
                error = _('More than 500 rows')
            elif not re.fullmatch(r'[A-Za-z0-9_.-]{1,50}', account) or not 1 <= len(name) <= 20 or identity not in ('1','2','3'):
                error = _('Check the account, name or identity')
            elif account.casefold() in accounts or User.objects.filter(reg_id=account).exists():
                error = _('Duplicate account')
            elif identity == '2' and (not 1 <= len(student) <= 50 or student.casefold() in students or Student.objects.filter(stu_id=student).exists()):
                error = _('Missing, long or duplicate student ID')
            else:
                valid.append([account, name, identity, student])
            accounts.add(account.casefold())
            if identity == '2':
                students.add(student.casefold())
            preview.append([index, account, name, identity, student, error or _('Passed validation')])
        if not preview:
            return HttpResponseBadRequest(_('The file is empty.'))
        errors = len(valid) != len(preview)
        nonce = secrets.token_urlsafe()
        if not errors:
            request.session['user_batch'] = dict(rows=valid, nonce=nonce, privilege=sum(r.value[0] for r in roles))
        return render(request, 'user/activation.html', dict(preview=preview, errors=errors, nonce=nonce,
                                                          roles=[r.value[2] for r in roles]))


class AdminAccountForm(forms.Form):
    email = forms.EmailField(required=False, max_length=254)
    privileges = forms.MultipleChoiceField(
        required=False, choices=[(role.name, role.name) for role in UserType]
    )


@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
class UserEdit(View):
    def display(self, request, account, form):
        return render(request, 'user/edit_user.html', {
            'edited_user': account, 'form': form,
            'roles': [(role.name, _(role.value[1])) for role in UserType],
        })

    def get(self, request, reg_id):
        account = get_object_or_404(User, reg_id=reg_id)
        form = AdminAccountForm(initial={
            'email': account.email or '',
            'privileges': [r.name for r in UserType if account.privilege & r.value[0]],
        })
        return self.display(request, account, form)

    @transaction.atomic
    def post(self, request, reg_id):
        account = get_object_or_404(User.objects.select_for_update(), reg_id=reg_id)
        form = AdminAccountForm(request.POST)
        if not form.is_valid():
            return self.display(request, account, form)
        fields = []
        if 'privileges' in request.POST or 'roles_present' in request.POST:
            account.privilege = sum(r.value[0] for r in UserType
                                    if r.name in form.cleaned_data['privileges'])
            fields.append('privilege')
        email = form.cleaned_data['email']
        changed = 'email' in request.POST and email != (account.email or '')
        if changed:
            account.email = email or None
            account.email_is_verified = False
            fields.extend(['email', 'email_is_verified'])
            account.email_tokens.filter(used_at__isnull=True).update(used_at=timezone.now())
        account.save(update_fields=fields)
        if changed and email:
            messages.success(request, 'Email updated. The user must verify the new address.'
                             if request.LANGUAGE_CODE.startswith('en') else '信箱已更新，使用者須重新驗證新信箱。')
        else:
            messages.success(request, _('Successfully updated user.'))
        return redirect('user_list')


# 刪除使用者
@permission_check(UserType.SystemManager)
@require_POST
@transaction.atomic
def user_del(request, reg_id):
    user = get_object_or_404(User.objects.select_for_update(), reg_id=reg_id)
    if user.pk == request.user.pk or user.answersheet_set.exists() or user.exam_set.exists() or user.question_created.exists():
        messages.error(request, '不能刪除本人、已有受測紀錄或建立過題目的帳號。')
    else:
        try:
            with transaction.atomic():
                user.delete()
            messages.success(request, '已刪除使用者。')
        except IntegrityError:
            messages.error(request, '仍有關聯資料，請先檢查班級與管理職責。')
    return redirect('user_list')


# 單位列表unit_kind ==> Model
#根據傳入的 unit_kind（單位種類字串）回傳對應的 Model 類別。若 unit_kind 無效，則回傳 None
def get_unit_model(unit_kind):
    if unit_kind == 'squadron':
        return Squadron
    elif unit_kind == 'department':
        return Department
    else:
        return None

# 單位列表
@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
@method_decorator(require_http_methods(["GET"]), name='dispatch')
class Unit(View, OnlineUserStat):

    template_name = 'user/unit_list.html'

    def do_content_works(self, request):
        # 讀取 GET 參數，預設多→少
        dept_order = request.GET.get('dept_order', 'desc')
        squad_order = request.GET.get('squad_order', 'desc')

        departments = Department.objects.annotate(student_count=Count('student')).order_by('-student_count' if dept_order == 'desc' else 'student_count')
        squadrons = Squadron.objects.annotate(student_count=Count('student')).order_by('-student_count' if squad_order == 'desc' else 'student_count')

        return {
            'departments': departments,
            'squadrons': squadrons,
            'dept_order': dept_order,
            'squad_order': squad_order,
        }


# 新增單位（學系、中隊）
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
@method_decorator(require_http_methods(["GET", "POST"]),name='dispatch')
class CreateUnit(View,OnlineUserStat):
   
    template_name = 'user/create_unit.html'

    def do_content_works(self,request):
        return {}
   
    def post(self,request):
        name = request.POST.get('unit_name', '').strip()
        unit_type = request.POST.get('unit', '').strip()
        # 從 POST 取得使用者輸入的單位名稱與類型，並使用 .strip() 去除多餘空白。
        # 若名稱或類型為空，顯示錯誤訊息並導回建立頁面。

        if not name or not unit_type:
            messages.error(request, _("Unit name cannot be empty."))
            return redirect('unit_create')
        
        model = get_unit_model(unit_type) #根據選擇的 unit_type 取得對應的資料模型
        if not model:
            messages.error(request, _("choose the correct unit type."))
            return redirect('unit_create')

        try:
            model.objects.create(name=name) # 嘗試建立新單位，名稱由使用者輸入
        except IntegrityError: # 若名稱已存在（唯一性衝突），顯示錯誤訊息並導回表單
            messages.error(request, _("This name has already been used."))
            return redirect('unit_create')
       
        messages.success(request, _('Unit {name} added.').format(name=name))
        return redirect('unit_list')


#刪除單位（學系、中隊）
@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
class UnitDelete(View, OnlineUserStat):
    
    template_name = 'user/unit_edit.html'
    
    def post(self, request, unit_kind, unit_id):
        obj = get_object_or_404(get_unit_model(unit_kind), pk=unit_id)
        if not request.user.check_password(request.POST.get('password', '')):
            messages.error(request, _('Incorrect password. The unit was not deleted.'))
        else:
            try:
                obj.delete()
                messages.success(request, _('Unit deleted.'))
            except ProtectedError:
                messages.error(request, _('Transfer all members before deleting this unit.'))
        return redirect('unit_list')


@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
class VerifyAdminPassword(View):
    def post(self, request):
        try:
            password = json.loads(request.body).get('password')
        except (ValueError, AttributeError):
            password = None
        return JsonResponse({'valid': isinstance(password, str) and request.user.check_password(password)})


#編輯單位（學系、中隊）
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
@method_decorator(require_http_methods(["GET", "POST"]),name='dispatch')
class UnitEdit(View,OnlineUserStat):
   
    template_name = 'user/unit_edit.html'
   
    def do_content_works(self,request,unit_kind,unit_name):
        model = get_unit_model(unit_kind) # 根據 URL 參數取得對應模型
        if not model:
            messages.warning(request, _("Unknown unit type."))
            return redirect('unit_list')
        
        # 根據名稱取得要編輯的單位，若不存在則回傳 404
        edited_unit = get_object_or_404(model, name=unit_name)
        return {'edited_unit': edited_unit}
    
    def post(self,request,unit_kind,unit_name):
        model = get_unit_model(unit_kind) # 根據 URL 參數取得對應模型
        if not model:
            messages.warning(request, _("Unknown unit type."))
            return redirect('unit_list')
        
        # 取得目前要編輯的單位
        edited_unit = get_object_or_404(model, name=unit_name)
        
        # 透過 hidden input 來判斷是更新還是刪除
        action = request.POST.get('action', 'update')

        if action == 'delete':
            edited_unit.delete()
            messages.success(request, _("Unit deleted successfully."))
            return redirect('unit_list')

        # 從 POST 請求中取得新的名稱並去除多餘空白
        # 更新單位名稱並儲存變更
        new_name = request.POST.get('name', '').strip()

        if not re.fullmatch(r'\w{1,10}', new_name):
            messages.error(request, '單位名稱請填 1 到 10 個文字、數字或底線。')
            return redirect('unit_edit', unit_kind=unit_kind, unit_name=unit_name)

        edited_unit.name = new_name
        try:
            with transaction.atomic():
                edited_unit.save(update_fields=['name'])
        except IntegrityError:
            if not model.objects.filter(name=new_name).exclude(pk=edited_unit.pk).exists():
                raise
            messages.error(request, '單位名稱已使用。')
            return redirect('unit_edit', unit_kind=unit_kind, unit_name=unit_name)

        messages.success(request, _("Update successfully."))
        return redirect('unit_list')


# 顯示單位人員
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
@method_decorator(require_http_methods(["GET"]),name='dispatch')
class UnitMemberList(View,OnlineUserStat):
   
    template_name = 'user/unit_member_list.html'
   
    def do_content_works(self,request,unit_kind,unit_name):
        model = get_unit_model(unit_kind) # 根據 URL 參數取得對應模型
        if not model:
            messages.warning(request, _(f"Unknown unit kind: {unit_kind}"))
            return redirect('unit_list')
        
        # 取得指定名稱的單位實例，若不存在則回傳 404
        viewed_unit = get_object_or_404(model, name=unit_name)
        # 取得該單位下的所有學生，依學號排序
        unit_members = viewed_unit.student_set.all().order_by('stu_id')
        
        # 回傳給模板使用
        return {
            'viewed_unit': viewed_unit,
            'unit_members':unit_members
        }


# 回報類別列表
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class ReportCategoryList(View,OnlineUserStat):
   
    template_name = 'report/report_category_list.html'
   
    def do_content_works(self,request):
        return dict(report_categories = ReportCategory.objects.all(),
                    privileges = UserType.__members__)


# 新增回報類別
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
@method_decorator(permission_check(UserType.SystemManager),name='post')
class ReportCategoryCreate(View,OnlineUserStat):
   
    template_name = 'report/report_category_create.html'

    def do_content_works(self,request):
        return dict(privileges = UserType.__members__.values())
                    # categories_names = [_.name for _ in ReportCategory.objects.all()]

    def post(self,request):
        privileges = UserType.__members__.values()
        category_name = request.POST.get('category_name',)
        responsibility_value = 0
        for privilege in privileges:
            if privilege and request.POST.get('{}'.format(privilege)):
                responsibility_value |= privilege.value[0]

        try:
            new_category = ReportCategory.objects.create(name=category_name,
                                                         responsibility=responsibility_value)
            messages.success(request, 'Successfully created report category - {}.'.format(new_category))

        except IntegrityError:
            messages.error(request, "Existed category name - {}".format(category_name))
            # return redirect('report_category_list')

        return redirect('report_category_list')


# 回報類別內容
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class ReportCategoryDetail(View,OnlineUserStat):
   
    template_name = 'report/report_category_detail.html'
   
    def do_content_works(self,request,category_id):
        try:
            return dict(category = ReportCategory.objects.get(id=category_id))
   
        except ObjectDoesNotExist:
            messages.error(request, 'Report Category does not exist, report category id: {}'.format(category_id))
            return redirect('report_category_list')


# 更改回報類別
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class ReportCategoryEdit(View,OnlineUserStat):
   
    template_name = 'report/report_category_edit.html'
   
    def do_content_works(self,request,category_id):
        try:
            return dict(category = ReportCategory.objects.get(id=category_id),
                        privileges = UserType.__members__.values())
                        # categories_names = [_.name for _ in ReportCategory.objects.all().exclude(id=category_id)])
   
        except ObjectDoesNotExist:
            messages.error(request, 'Report Category does not exist, report category id: {}'.format(category_id))
            return redirect('report_category_list')

    def post(self,request,category_id):
        privileges = UserType.__members__.values()
        category = ReportCategory.objects.get(id=category_id)
        category_name = request.POST.get('category_name')

        responsibility_value = 0
   
        for privilege in privileges:
   
            if privilege and request.POST.get('{}'.format(privilege)):
                responsibility_value |= privilege.value[0]

        try:
            category.name = category_name
            category.responsibility = responsibility_value
            category.save()
            messages.success(request, 'Update successfully.')
            return redirect('report_category_list')
   
        except IntegrityError:
            messages.error(request, "Existed category name: {}".format(category_name))
            return redirect('report_category_edit', category_id=category.id)


# 負責單位的回報列表
@method_decorator(login_required,name='get')
class ResponsibleReportList(View,FromWhere,OnlineUserStat):

    template_name = 'report/responsible_report_list.html'

    def do_content_works(self,request,responsibility):
        role = UserType[responsibility]
        if not request.user.has_perm(role):
            raise PermissionDenied
        categories = [c.pk for c in ReportCategory.objects.all() if c.responsibility & role.value[0]]
        reports = Report.objects.filter(category_id__in=categories).order_by('-created_time')
        return dict(reports=reports)


# 回報
@method_decorator(login_required,name='dispatch')
class ReportCreate(View,OnlineUserStat):
   
    template_name = 'report/report.html'

    def do_content_works(self,request):
        return dict(categories = ReportCategory.objects.all())

    @transaction.atomic
    def post(self, request):
        form = ReportForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {
                'categories': ReportCategory.objects.all(), 'form': form,
            }, status=400)
        Report.objects.create(created_by=request.user, staff_notification=True, state=1, **form.cleaned_data)
        messages.success(request, _('Thanks for your advise, we will help you to solve your problem as soon as possible.'))
        return redirect('report_list')


# 負責單位對回報的回應
@method_decorator(login_required,name='dispatch')
class ReportReply(View,OnlineUserStat,FromWhere):

    template_name = 'report/reply.html'
   
    def do_content_works(self, request, report_id):

        replying_report = get_object_or_404(Report, pk=report_id)
        permission = report_role(request.user, replying_report)
        Report.objects.filter(pk=report_id).update(staff_notification=False)
        return dict(replying_report = replying_report, permission=permission)

   
    @transaction.atomic
    def post(self, request, report_id):
        replying_report = get_object_or_404(Report.objects.select_for_update(), pk=report_id)
        permission = report_role(request.user, replying_report)
        reply = request.POST.get('reply', '').strip()
        if not reply or replying_report.state not in (1, 2):
            return HttpResponseBadRequest('請確認回覆內容與案件狀態。')
        replying_report.state = 2
        Reply.objects.create(source=replying_report, content=reply, created_by=request.user)

        proclamation_content =  (
            f"問題類別 : {replying_report.category.name}\n"
            f"問題 : {replying_report.supplement_note}\n"
            f"回覆 : {reply}\n"
            f"回覆人 : {request.user.name}")
       
        notify(title=_('Reply'),
               text=proclamation_content,
               is_read=False,
               is_public=False,
               announcer=request.user,
               exam_id=0,
               report_id=report_id,
               users=[replying_report.created_by])

        replying_report.user_notification = True
        replying_report.save()
        
        return redirect('responsible_report_list', responsibility=permission)


def report_role(user, report):
    for role in (UserType.SystemManager, UserType.TestManager, UserType.TBManager):
        if user.has_perm(role) and report.category.responsibility & role.value[0]:
            return role.name
    raise PermissionDenied


@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class ViewReportDetail(View,OnlineUserStat):
   
    template_name = 'report/report_detail.html'
   
    def do_content_works(self,request,report_id):
        try:
            viewed_report = Report.objects.get(id=report_id)
   
            if viewed_report.created_by == request.user:
                pass
   
            elif request.user.has_perm(UserType.SystemManager):
                pass
   
            else:
                messages.warning(request, _('You have no permission'))
                return redirect('Homepage')
   
        except ObjectDoesNotExist:
            messages.error(request, "Report doesn't exist, report id: {}".format(report_id))
            return redirect('report_list')

        return dict(viewed_report = viewed_report,
                    replies = viewed_report.reply_set.all().order_by('created_time'))


@login_required
@require_POST
@transaction.atomic
def report_done(request, report_id):
    replying_report = get_object_or_404(Report.objects.select_for_update(), pk=report_id)
    permission = report_role(request.user, replying_report)
    if replying_report.state == 3:
        messages.warning(request, _('This report has already been resolved.'))
    elif replying_report.state == 2:
        replying_report.resolved_by = request.user
        replying_report.state = 3
        replying_report.user_notification = True
        replying_report.staff_notification = False
        replying_report.save()
        messages.success(request, _('This report has been resolved.'))

    return redirect('responsible_report_list', responsibility=permission)


# 系統管理員檢視使用者個人基本資料
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class ViewProfile(View, OnlineUserStat):
   
    template_name = 'user/view_profile.html'
   
    def do_content_works(self,request,reg_id):
        try:
            profile_user = User.objects.get(reg_id=reg_id)
            return dict(
                 profile_user=profile_user,
                privileges=UserType.__members__
            )
        except ObjectDoesNotExist:
            messages.error(request, "User doesn't exist, user id: {}".format(reg_id))
            return redirect('unit_list')
