from .profile_forms import ProfileEditForm
from django.core.exceptions import PermissionDenied
from django.db.models.deletion import ProtectedError
from django.views.decorators.http import require_POST
from io import BytesIO
import secrets
from zipfile import ZipFile
from django.conf import settings
from django.db import transaction
from django.http import FileResponse, HttpResponseBadRequest
from django.templatetags.static import static
from django.views.decorators.cache import cache_control
from PIL import Image
from django.urls import reverse
from .email import issue_token
import re
import xlrd
import os
import json
import datetime

from string import punctuation
from django.contrib import auth
from django.core import serializers
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods

from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage
from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError
from django.contrib import messages


from alcpt.managerfuncs import systemmanager
from alcpt.models import Friendship, User, Student, Department, Squadron, ReportCategory, Report, Reply, UserAchievement, Achievement, OnlineStatus,Proclamation
from alcpt.proclamation import notify
from alcpt.definitions import UserType, Identity, AchievementCategory
from alcpt.decorators import permission_check, login_required
from alcpt.exceptions import IllegalArgumentError
from django.utils.translation import gettext as _
from django.apps import apps
from django.db import models


from django.views.generic import View
from alcpt.views import OnlineUserStat, FromWhere
from django.utils.decorators import method_decorator
from django.urls import reverse

from django.utils.http import urlencode
from django.db.models import Count

from alcpt.forms import AchievementForm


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
        with field.storage.open(field.name, 'rb') as source:
            with Image.open(source, formats=['PNG', 'JPEG', 'GIF', 'WEBP']) as image:
                mime = Image.MIME[image.format]
                image.verify()
        return FileResponse(field.storage.open(field.name, 'rb'), content_type=mime)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return redirect(fallback)


@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class AchievementList(View,OnlineUserStat):

    template_name = 'achievement/achievement_list.html'    
   
    def do_content_works(self,request): # list_achievements
        return {'achievements':Achievement.objects.all()}

# @permission_check(UserType.SystemManager)
# def achievement_list(request):
#     achievements = Achievement.objects.all()
#     return render(request, 'achievement/achievement_list.html', locals())

@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class AchievementCreate(View,OnlineUserStat):

    template_name = 'achievement/achievement_create.html'
   
    def do_content_works(self,request):
        return {'achievement_categories':AchievementCategory.__members__.values()}
   
    def post(self, request):
        trophy = request.FILES.get('trophy') or Achievement._meta.get_field('trophy').get_default()
        name = request.POST.get('name')
        key = request.POST.get('key')
        description = request.POST.get('description')
        category = request.POST.get('category')
        point = request.POST.get('point')
        level = request.POST.get('level')
        completion = request.POST.get('completion')

        try:
            Achievement.objects.get(name=name)
            messages.error(request, "Failed created, Achievement name had been used - {}".format(name))
            return redirect('achievement_create')

        except:
            achievement = Achievement.objects.create(trophy=trophy,
                                                     name=name,
                                                     key=key,
                                                     description=description,
                                                     category=category,
                                                     point=point,
                                                     level=level,
                                                     completion=completion)
           
            messages.success(request, _('Successfully created.'))
            return redirect('achievement_list')




# @permission_check(UserType.SystemManager)
# def achievement_create(request):
#     if request.method == 'POST':
#         trophy = request.FILES.get('trophy')
#         name = request.POST.get('name')
#         key = request.POST.get('key')
#         description = request.POST.get('description')
#         category = request.POST.get('category')
#         point = request.POST.get('point')
#         level = request.POST.get('level')
#         completion = request.POST.get('completion')

#         try:
#             Achievement.objects.get(name=name)
#             messages.error(request, "Failed created, Achievement name had been used - {}".format(name))
#             return redirect('achievement_create')

#         except:
#             achievement = Achievement.objects.create(trophy=trophy,
#                                                      name=name,
#                                                      key=key,
#                                                      description=description,
#                                                      category=category,
#                                                      point=point,
#                                                      level=level,
#                                                      completion=completion)
#             achievement.save()
#             messages.success(request, _('Successfully created.'))
#             return redirect('achievement_list')
#     else:
#         achievement_categories = AchievementCategory.__members__.values()
#         return render(request, 'achievement/achievement_create.html', locals())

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


# @permission_check(UserType.SystemManager)
# def user_list(request):
#     keywords = {
#         'name': request.GET.get('name')
#     }

#     if keywords['name'] and any(char in punctuation for char in keywords['name']):
#         keywords['name'] = None
#         messages.warning(request, "Name cannot contains any special character.")

#     for keyword in ['department', 'grade', 'squadron']:
#         try:
#             keywords[keyword] = int(request.GET.get(keyword))
#         except (KeyError, TypeError, ValueError):
#             keywords[keyword] = None

#     if keywords['department']:
#         try:
#             keywords['department'] = Department.objects.get(id=keywords['department'])
#         except ObjectDoesNotExist:
#             keywords['department'] = None

#     if keywords['squadron']:
#         try:
#             keywords['squadron'] = Squadron.objects.get(id=keywords['squadron'])
#         except ObjectDoesNotExist:
#             keywords['squadron'] = None

#     query_content, users = systemmanager.query_users(**keywords)
#     departments = Department.objects.all()
#     squadrons = Squadron.objects.all()
#     privileges = UserType.__members__

#     page = request.GET.get('page', 1)
#     paginator = Paginator(users, 8)  # the second parameter is used to display how many items. Now is display 10

#     try:
#         userList = paginator.page(page)
#     except PageNotAnInteger:
#         userList = paginator.page(1)
#     except EmptyPage:
#         userList = paginator.page(paginator.num_pages)

#     return render(request, 'user/index.html', locals())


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
            return HttpResponseBadRequest('請確認帳號、身分及角色。')
        try:
            identity = int(request.POST.get('identity'))
   
            if identity == 2:
               
                if stu_id:
                    #判斷stu_id是否存在
                    if Student.objects.all().filter(stu_id=stu_id):
                        messages.error(request, _('exist student ID._'+stu_id))
                        privileges = self.privileges
                        identities = self.identities
                        departments = self.departments
                        squadrons = self.squadrons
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
                    privileges = UserType.__members__
                    identities = self.identities
                    departments = self.departments
                    squadrons = self.squadrons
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
            messages.error(request, "Existed user, register ID - {}".format(reg_id))
            privileges = UserType.__members__
            identities = self.identities
            departments = self.departments
            squadrons = self.squadrons
            return redirect('user_create')


# @permission_check(UserType.SystemManager)
# def user_create(request):
#     if request.method == 'POST':
#         reg_id = request.POST.get('reg_id',)

#         privilege_value = 0
#         for privilege in UserType.__members__.values():
#             if privilege and request.POST.get('{}'.format(privilege)):
#                 privilege_value |= privilege.value[0]

#         try:
#             identity = int(request.POST.get('identity'))
#             if identity == 2:
#                 if request.POST.get('stu_id'):
#                     #判斷stu_id是否存在
#                     if Student.objects.all().filter(stu_id=request.POST.get('stu_id')):
#                         privileges = UserType.__members__.values()
#                         identities = Identity.__members__.values()
#                         departments = Department.objects.all()
#                         squadrons = Squadron.objects.all()
#                         messages.error(request, _('exist student ID.'))
#                         return render(request, 'user/create_user.html', locals())
#                     else:
#                         new_user = User.objects.create_user(reg_id=reg_id, privilege=privilege_value, password=reg_id)
#                         new_user.identity = identity

#                         new_user_stu = Student.objects.create(stu_id=request.POST.get('stu_id'), user=new_user)
#                         if request.POST.get('department'):
#                             new_user_stu.department = Department.objects.get(id=int(request.POST.get('department')))
#                         if request.POST.get('squadron'):
#                             new_user_stu.squadron = Squadron.objects.get(id=int(request.POST.get('squadron')))
#                         if request.POST.get('grade'):
#                             new_user_stu.grade = request.POST.get('grade')

#                         new_user.save()
#                         new_user_stu.save()
#                         messages.success(request, _('Successfully Created - User, Student'))
#                         return redirect('user_list')

#                 else:
#                     messages.warning(request, _('Please input the student ID.'))
#                     privileges = UserType.__members__
#                     identities = Identity.__members__.values()
#                     departments = Department.objects.all()
#                     squadrons = Squadron.objects.all()
#                     return render(request, 'user/create_user.html', locals())

#             else:
#                 new_user = User.objects.create_user(reg_id=reg_id, privilege=privilege_value, password=reg_id)
#                 new_user.identity = identity
#                 new_user.save()
#                 messages.success(request, _('Successfully Created - User'))

#                 if request.POST.get('stu_id'):
#                     messages.warning(request, _('You are not student.'))

#                 return redirect('user_list')

#         except IntegrityError:
#             messages.error(request, "Existed user, register ID - {}".format(reg_id))
#             privileges = UserType.__members__
#             identities = Identity.__members__.values()
#             departments = Department.objects.all()
#             squadrons = Squadron.objects.all()
#             return redirect('user_create')

#     else:
#         privileges = UserType.__members__.values()
#         identities = Identity.__members__.values()
#         departments = Department.objects.all()
#         squadrons = Squadron.objects.all()
        # return render(request, 'user/create_user.html', locals())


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
                return HttpResponseBadRequest('預覽已失效，請重新上傳。')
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
                return HttpResponseBadRequest('帳號或學號重複，本次未匯入任何資料。')

        request.session.pop('user_batch', None)
        upload = request.FILES.get('users_file')
        roles = [role for role in UserType if request.POST.get(str(role))]
        if not upload or upload.size > 5000000 or not roles:
            return HttpResponseBadRequest('請選擇角色與 5 MB 以內的試算表。')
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
            return HttpResponseBadRequest('無法讀取檔案，請使用有效的 .xls 或 .xlsx。')
        preview, valid, accounts, students = [], [], set(), set()
        for index, row in enumerate(rows, 1):
            values = [str(int(v) if isinstance(v, float) and v.is_integer() else v).strip()
                      if v is not None else '' for v in row]
            if not any(values):
                continue
            account, name, identity, student = (values + ['']*4)[:4]
            error = ''
            if index > 500:
                error = '超過 500 列'
            elif not re.fullmatch(r'[A-Za-z0-9_.-]{1,50}', account) or not 1 <= len(name) <= 20 or identity not in ('1','2','3'):
                error = '請檢查帳號、姓名或身分'
            elif account.casefold() in accounts or User.objects.filter(reg_id=account).exists():
                error = '帳號重複'
            elif identity == '2' and (not 1 <= len(student) <= 50 or student.casefold() in students or Student.objects.filter(stu_id=student).exists()):
                error = '學號空白、過長或重複'
            else:
                valid.append([account, name, identity, student])
            accounts.add(account.casefold())
            if identity == '2':
                students.add(student.casefold())
            preview.append([index, account, name, identity, student, error or '通過'])
        if not preview:
            return HttpResponseBadRequest('檔案沒有資料。')
        errors = len(valid) != len(preview)
        nonce = secrets.token_urlsafe()
        if not errors:
            request.session['user_batch'] = dict(rows=valid, nonce=nonce, privilege=sum(r.value[0] for r in roles))
        return render(request, 'user/activation.html', dict(preview=preview, errors=errors, nonce=nonce,
                                                          roles=[r.value[1] for r in roles]))


# @permission_check(UserType.SystemManager)
# def user_multiCreate(request):
#     if request.method == 'POST':
#         if request.FILES.get('users_file',):
#             wb = xlrd.open_workbook(filename=None, file_contents=request.FILES['users_file'].read())
#             table = wb.sheets()[0]
#             new_users = []

#             for i in range(table.nrows):
#                 row = table.row_values(i)
#                 if row[0]:  # account
#                     if isinstance(row[0], float):
#                         row[0] = int(row[0])
#                     if isinstance(row[0], str):
#                         if re.findall("[#*'”;/\\\ ,|+=-]", row[0]):
#                             continue
#                     if not isinstance(row[2], float) or row[2] == '':   # identity
#                         row[2] = 1
#                     if isinstance(row[2], float):
#                         row[2] = int(row[2])
#                         if row[2] < 1 or row[2] > 3:
#                             row[2] = 1
#                     new_users.append(row)   # valid user

#         else:
#             messages.warning(request, 'Must enter textarea or load a file.')
#             return redirect('user_multiCreate')

#         privilege_value = 0
#         if request.user.has_perm(UserType.SystemManager):
#             i = 0
#             for privilege in UserType.__members__.values():
#                 if privilege and request.POST.get('privilege_{}'.format(i)):
#                     privilege_value |= privilege.value[0]
#                 i += 1

#         else:
#             privilege_value = UserType.Testee.value[0]

#         for user in new_users:
#             new_user = User.objects.create_user(reg_id=user[0], privilege=privilege_value, password=user[0])
#             new_user.name = user[1]
#             new_user.identity = user[2]
#             new_user.save()

#         messages.success(request, 'Successfully Created users - {}'.format(len(new_users)))

#         return redirect('user_list')

#     else:
#         privileges = UserType.__members__

#         return render(request, 'user/multi_create_user.html', locals())






# 更改使用者
@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
class UserEdit(View):
    template_name = 'user/edit_user.html'

    def do_content_works(self, request, reg_id):
        try:
            edited_user = get_object_or_404(User, reg_id=reg_id)

            # 權限列舉轉為 dict list（含 checked 狀態）
            privileges = [
                {
                    "name": p.name,
                    "label": _(p.value[1]),
                    "checked": bool(edited_user.privilege & p.value[0]),
                }
                for p in UserType
            ]

            # 身分選項
            identities = [
                {"code": i.value[0], "label": i.value[1]} for i in Identity
            ]

            # 預設學生資料
            student = None
            #departments = Department.objects.none()
            #squadrons = Squadron.objects.none()
            departments = Department.objects.all()
            squadrons = Squadron.objects.all()

            # 若為學生身份，取資料
            if edited_user.identity == Identity.Student.value[0]:
                try:
                    #student = edited_user.student
                    student = getattr(edited_user, 'student', None)
                    departments = Department.objects.all()
                    squadrons = Squadron.objects.all()
                except Student.DoesNotExist:
                    student = None

            return {
                "edited_user": edited_user,
                #"user": edited_user,
                "student": student,
                "privileges": privileges,
                "identities": identities,
                "departments": departments,
                "squadrons": squadrons,
                "user_edit_url": reverse("user_edit", args=[reg_id]),
                "user_list_url": reverse("user_list"),
            }

        except User.DoesNotExist:
            messages.error(request, f"User doesn't exist, register id - {reg_id}")
            return {
                "edited_user": None,
                "user": None,
                "student": None,
                "privileges": [],
                "identities": [{"code": i.value[0], "label": i.value[1]} for i in Identity],
                "departments": Department.objects.none(),
                "squadrons": Squadron.objects.none(),
                "user_edit_url": "",
                "user_list_url": reverse("user_list"),
            }

    def get(self, request, reg_id):
        context = self.do_content_works(request, reg_id)
        return render(request, self.template_name, context)

    def post(self, request, reg_id):
        try:
            edited_user = get_object_or_404(User, reg_id=reg_id)

            identity = int(request.POST.get('identity') or edited_user.identity or 0)
            is_student = identity == Identity.Student.value[0]
            profile_form = ProfileEditForm(request.POST, request.FILES, user=edited_user, is_student=is_student)
            if not profile_form.is_valid():
                messages.error(request, ' '.join(error for errors in profile_form.errors.values() for error in errors))
                return redirect('user_edit', reg_id=reg_id)
            if profile_form.cleaned_data['cover_photo']:
                edited_user.cover_photo = profile_form.cleaned_data['cover_photo']
            if profile_form.cleaned_data['photo_file']:
                edited_user.photo = profile_form.cleaned_data['photo_file']

            # 更新權限
            selected_privs = request.POST.getlist("privileges") or []
            privilege_value = 0
            for p in UserType:
                if p.name in selected_privs:
                    privilege_value |= p.value[0]

            # 更新基本資料
            edited_user.name = request.POST.get("name", edited_user.name)
            new_email = request.POST.get("email", edited_user.email)
            if new_email != edited_user.email:
                edited_user.email_is_verified = False
                edited_user.email = new_email
            gender = request.POST.get("gender")
            if gender:
                edited_user.gender = int(gender)
            edited_user.identity = identity
            edited_user.privilege = privilege_value
            with transaction.atomic():
                edited_user.save()
                if is_student:
                    profile_form.save_student()
                else:
                    Student.objects.filter(user=edited_user).delete()

            messages.success(request, "Successfully updated user.")
            return redirect("user_list")

        except Exception as e:
            import traceback
            print(traceback.format_exc())
            messages.error(request, f"Failed to update user: {str(e)}")
            context = self.do_content_works(request, reg_id)
            return render(request, self.template_name, context)




# @permission_check(UserType.SystemManager)
# def user_edit(request, reg_id):
#     privileges = UserType.__members__.values()
#     identities = Identity.__members__.values()

#     if request.method == 'POST':

#         privilege_value = 0
#         for privilege in privileges:
#             if privilege and request.POST.get('{}'.format(privilege)):
#                 privilege_value |= privilege.value[0]

#         try:
#             edited_user = User.objects.get(reg_id=reg_id)

#             edited_user.name = request.POST.get('name')
#             edited_user.email = request.POST.get('email')
#             edited_user.gender = int(request.POST.get('gender'))
#             edited_user.privilege = privilege_value

#             if int(request.POST.get('identity')) == 2:
#                 edited_user.identity = request.POST.get('identity')
#                 edited_user.save()
#                 try:
#                     edited_student = edited_user.student
#                     edited_student.grade = request.POST.get('grade')
#                     if request.POST.get('department'):
#                         edited_student.department = Department.objects.get(id=request.POST.get('department'))
#                     if request.POST.get('squadron'):
#                         edited_student.squadron = Squadron.objects.get(id=request.POST.get('squadron'))
#                     edited_student.save()
#                     try:
#                         edited_user.reg_id = request.POST.get('reg_id')
#                         edited_student.stu_id = request.POST.get('stu_id')
#                         edited_user.save()
#                         edited_student.save()

#                         messages.success(request, _("Successfully updated user."))
#                         return redirect('user_list')

#                     except IntegrityError:
#                         messages.warning(request, _("This ID had been used."))
#                         departments = Department.objects.all()
#                         squadrons = Squadron.objects.all()
#                         return render(request, 'user/edit_user.html', locals())

#                 except ObjectDoesNotExist:
#                     Student.objects.create(stu_id=edited_user.reg_id, user=edited_user).save()
#                     messages.warning(request, _("Please update Student information."))
#                     return redirect('user_list')

#             else:
#                 try:
#                     edited_user.reg_id = request.POST.get('reg_id')
#                     edited_user.identity = request.POST.get('identity')
#                     edited_user.save()

#                     if edited_user.student:
#                         Student.objects.get(user=edited_user).delete()

#                     messages.success(request, _("Successfully updated user."))
#                     return redirect('user_list')

#                 except IntegrityError:
#                     messages.warning(request, _("This register ID had been used."))
#                     try:
#                         edited_user.student
#                         departments = Department.objects.all()
#                         squadrons = Squadron.objects.all()
#                     except ObjectDoesNotExist:
#                         pass

#                     return render(request, 'user/edit_user.html', locals())

#         except ObjectDoesNotExist:
#             messages.error(request, "User doesn't exist, user register id - {}".format(reg_id))
#             return redirect('user_list')
#     else:
#         try:
#             edited_user = User.objects.get(reg_id=reg_id)
#             try:
#                 edited_user.student
#                 departments = Department.objects.all()
#                 squadrons = Squadron.objects.all()
#             except ObjectDoesNotExist:
#                 pass

#             reg_ids = [_.reg_id for _ in User.objects.all().exclude(reg_id=reg_id)]
#             stu_ids = [_.stu_id for _ in Student.objects.all().exclude(stu_id=edited_user.reg_id)]
#             return render(request, 'user/edit_user.html', locals())

#         except:
#             messages.error(request, "User doesn't exist, user register id - {}".format(reg_id))
#             return redirect('user_list')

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
        

# @permission_check(UserType.SystemManager)
# @require_http_methods(["GET"])
# def unit(request):
#     departments = Department.objects.all()
#     squadrons = Squadron.objects.all()
#     return render(request, 'user/unit_list.html', locals())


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
       
        messages.success(request, _(f"Successfully add new unit: {name}."))
        return redirect('unit_list')

# @permission_check(UserType.SystemManager)
# @require_http_methods(["GET", "POST"])
# def create_unit(request):
#     name = request.POST.get('unit_name')

#     if request.method == 'POST':
#         try:
#             if request.POST.get('unit') == 'department':
#                 Department.objects.create(name=name)

#             elif request.POST.get('unit') == 'squadron':
#                 Squadron.objects.create(name=name)

#             else:
#                 messages.error(request, _('Choose the unit which you want to create.'))
#                 return redirect('unit_create')
#         except IntegrityError:
#             messages.error(request, _("This name had been used."))
#             return redirect('unit_create')

#         messages.success(request, 'Success insert new unit: {}.'.format(name))

#         return redirect('unit_list')

#     else:
        # return render(request, 'user/create_unit.html', locals())

#刪除單位（學系、中隊）
@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
class UnitDelete(View, OnlineUserStat):
    
    template_name = 'user/unit_edit.html'
    
    def post(self, request, unit_kind, unit_id):
        obj = get_object_or_404(get_unit_model(unit_kind), pk=unit_id)
        if not request.user.check_password(request.POST.get('password', '')):
            messages.error(request, '密碼錯誤，未刪除單位。')
        else:
            try:
                obj.delete()
                messages.success(request, '單位已刪除。')
            except ProtectedError:
                messages.error(request, '單位仍有成員，請先移轉成員。')
        return redirect('unit_list')


from django.http import JsonResponse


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

        if not new_name:
            messages.error(request, _("Unknown unit type."))
            return redirect('unit_edit', unit_kind=unit_kind, unit_name=unit_name)
        
        edited_unit.name = new_name
        edited_unit.save()

        messages.success(request, _("Update successfully."))
        return redirect('unit_list')

# @permission_check(UserType.SystemManager)
# def unit_edit(request, unit_kind, unit_name):
#     if request.method == "POST":
#         if unit_kind == 'squadron':
#             edited_unit = Squadron.objects.get(name=unit_name)
#             edited_unit.name = request.POST.get('name')
#             edited_unit.save()

#         elif unit_kind == 'department':
#             edited_unit = Department.objects.get(name=unit_name)
#             edited_unit.name = request.POST.get('name')
#             edited_unit.save()

#         messages.success(request, _("Update successfully."))
#         return redirect('unit_list')

#     else:
#         if unit_kind == 'squadron':
#             edited_unit = Squadron.objects.get(name=unit_name)

#         elif unit_kind == 'department':
#             edited_unit = Department.objects.get(name=unit_name)

#         else:
#             messages.warning(request, _("Unknown unit name."))
#             return redirect('unit_list')

#         return render(request, 'user/unit_edit.html', locals())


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


# @permission_check(UserType.SystemManager)
# def unit_member_list(request, unit_kind, unit_name):
#     if unit_kind == 'squadron':
#         try:
#             viewed_unit = Squadron.objects.get(name=unit_name)
#             unit_members = viewed_unit.student_set.all().order_by('stu_id')
#             return render(request, 'user/unit_member_list.html', locals())
#         except ObjectDoesNotExist:
#             messages.error(request, "Squadron doesn't exist, squadron name: {}".format(unit_name))
#     elif unit_kind == 'department':
#         try:
#             viewed_unit = Department.objects.get(name=unit_name)
#             unit_members = viewed_unit.student_set.all().order_by('stu_id')
#             return render(request, 'user/unit_member_list.html', locals())
#         except ObjectDoesNotExist:
#             messages.error(request, "Department doesn't exist, department name: {}".format(unit_name))
#     else:
#         messages.warning(request, "Unit kind doesn't exist, unit kind: {}".format(unit_kind))

#     return redirect('unit_list')


# 回報類別列表
@method_decorator(permission_check(UserType.SystemManager),name='dispatch')
class ReportCategoryList(View,OnlineUserStat):
   
    template_name = 'report/report_category_list.html'
   
    def do_content_works(self,request):
        return dict(report_categories = ReportCategory.objects.all(),
                    privileges = UserType.__members__)


# @permission_check(UserType.SystemManager)
# def report_category_list(request):
#     report_categories = ReportCategory.objects.all()
#     privileges = UserType.__members__
    # return render(request, 'report/report_category_list.html', locals())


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


# @permission_check(UserType.SystemManager)
# def report_category_create(request):
#     privileges = UserType.__members__.values()
#     if request.method == 'POST':
#         category_name = request.POST.get('category_name',)

#         responsibility_value = 0
#         for privilege in privileges:
#             if privilege and request.POST.get('{}'.format(privilege)):
#                 responsibility_value |= privilege.value[0]

#         try:
#             new_category = ReportCategory.objects.create(name=category_name,
#                                                          responsibility=responsibility_value)
#             new_category.save()
#         except IntegrityError:
#             messages.error(request, "Existed category name - {}".format(category_name))
#             return redirect('report_category_list')

#         messages.success(request, 'Successfully created report category - {}.'.format(new_category))

#         return redirect('report_category_list')
#     else:
#         categories_names = [_.name for _ in ReportCategory.objects.all()]
#         return render(request, 'report/report_category_create.html', locals())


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


# @permission_check(UserType.SystemManager)
# def report_category_detail(request, category_id):
#     try:
#         category = ReportCategory.objects.get(id=category_id)
#         return render(request, 'report/report_category_detail.html', locals())
#     except ObjectDoesNotExist:
#         messages.error(request, 'Report Category does not exist, report category id: {}'.format(category_id))
#         return redirect('report_category_list')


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


# @permission_check(UserType.SystemManager)
# def report_category_edit(request, category_id):
#     privileges = UserType.__members__.values()
#     try:
#         category = ReportCategory.objects.get(id=category_id)
#     except ObjectDoesNotExist:
#         messages.error(request, 'Report Category does not exist, report category id: {}'.format(category_id))
#         return redirect('report_category_list')

#     if request.method == 'POST':
#         category_name = request.POST.get('category_name')

#         responsibility_value = 0
#         for privilege in privileges:
#             if privilege and request.POST.get('{}'.format(privilege)):
#                 responsibility_value |= privilege.value[0]

#         try:
#             category.name = category_name
#             category.responsibility = responsibility_value
#             category.save()
#             messages.success(request, 'Update successfully.')
#             return redirect('report_category_list')
#         except IntegrityError:
#             messages.error(request, "Existed category name: {}".format(category_name))
#             return redirect('report_category_edit', category_id=category.id)
#     else:
#         categories_names = [_.name for _ in ReportCategory.objects.all().exclude(id=category_id)]
#         return render(request, 'report/report_category_edit.html', locals())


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


# @login_required
# def responsible_report_list(request, responsibility):
#     SM, TM, TBM = [], [], []
#     reports = []
#     for category in ReportCategory.objects.all():
#         if category.responsibility & UserType.SystemManager.value[0] > 0:
#             SM.append(category)
#         if category.responsibility & UserType.TestManager.value[0] > 0:
#             TM.append(category)
#         if category.responsibility & UserType.TBManager.value[0] > 0:
#             TBM.append(category)

#     if request.user.has_perm(UserType.SystemManager) and responsibility == 'SystemManager':
#         for category in SM:
#             reports.extend(category.report_set.all().order_by('-created_time'))
#     elif request.user.has_perm(UserType.TestManager) and responsibility == 'TestManager':
#         for category in TM:
#             reports.extend(category.report_set.all().order_by('-created_time'))
#     elif request.user.has_perm(UserType.TBManager) and responsibility == 'TBManager':
#         for category in TBM:
#             reports.extend(category.report_set.all().order_by('-created_time'))
#     else:
#         messages.success(request, 'Has no permission.')

#     return render(request, 'report/responsible_report_list.html', locals())


# 回報
@method_decorator(login_required,name='dispatch')
class ReportCreate(View,OnlineUserStat):
   
    template_name = 'report/report.html'

    def do_content_works(self,request):
        return dict(categories = ReportCategory.objects.all())

    def post(self,request):
        try:
            category = ReportCategory.objects.get(id=int(request.POST.get('category',)))

        except ObjectDoesNotExist:
            messages.error(request, 'Category does not exist, category name: {}'.format(category))
            return dict(categories = ReportCategory.objects.all())

        #若資料庫對這欄位有 null=False，可能拋錯。加 .strip() 去除空白
        supplement_note = request.POST.get('supplement_note', '').strip()

        user_report = Report.objects.create(category=category,
                                            supplement_note=supplement_note,
                                            staff_notification=True,
                                            created_by=request.user,
                                            state=1)

        messages.success(request, _('Thanks for your advise, we will help you to solve your problem as soon as possible.'))

        return redirect('report_list')


# @login_required
# def report(request):
#     if request.method == 'POST':
#         try:
#             category = ReportCategory.objects.get(id=int(request.POST.get('category',)))

#         except ObjectDoesNotExist:
#             messages.error(request, 'Category does not exist, category name: {}'.format(category))
#             categories = ReportCategory.objects.all()
#             return render(request, 'report/report.html', locals())

#         supplement_note = request.POST.get('supplement_note')

#         user_report = Report.objects.create(category=category,
#                                             supplement_note=supplement_note,
#                                             staff_notification=True,
#                                             created_by=request.user,
#                                             state=1)

#         user_report.save()

#         messages.success(request, _('Thanks for your advise, we will help you to solve your problem as soon as possible.'))

#         return redirect('report_list')
#     else:
#         categories = ReportCategory.objects.all()
#         return render(request, 'report/report.html', locals())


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


# @login_required
# def report_reply(request, report_id):

#     if request.user.has_perm(UserType.SystemManager):
#         permission = 'SystemManager'
#         pass
#     elif request.user.has_perm(UserType.TestManager):
#         permission = 'TestManager'
#         pass
#     elif request.user.has_perm(UserType.TBManager):
#         permission = 'TBManager'
#         pass
#     else:
#         messages.warning(request, _('Permission Denied.'))
#         return redirect('Homepage')

#     try:
#         replying_report = Report.objects.get(id=report_id)

#         if replying_report.category.responsibility & request.user.privilege == 0:
#             messages.warning(request, _('This report not belongs to your permission.'))
#             return redirect('responsible_report_list', responsibility=permission)
#         elif replying_report.state == 1:
#             replying_report.state = 2
#             replying_report.save()
#     except ObjectDoesNotExist:
#         messages.error(request, "Report doesn't exist, report id: {}".format(report_id))
#         return redirect('responsible_report_list', responsibility=permission)

#     if request.method == 'POST':
#         if replying_report.state == 3:
#             messages.warning(request, _('This report had been resolved.'))
#             return redirect('responsible_report_list', responsibility=permission)

#         reply = request.POST.get('reply')
#         new_reply = Reply.objects.create(source=replying_report, content=reply, created_by=request.user)

#         proclamation_content =  "問題類別 : "+str(replying_report.category.name) +"\n"+\
#                                 "問題 : "+replying_report.supplement_note+"\n"+\
#                                 "回覆 : "+reply+"\n"+\
#                                 "回覆人 : "+request.user.name

#         notify(title=_('Reply'),
#                text=proclamation_content,
#                is_read=False,
#                is_public=False,
#                announcer=request.user,
#                exam_id=0,
#                report_id=report_id,
#                users=[replying_report.created_by])

#         replying_report.user_notification = True
#         replying_report.save()
#         return redirect('responsible_report_list', responsibility=permission)
#     else:
#         Report.objects.filter(id=report_id).update(staff_notification=False)

#         replies = replying_report.reply_set.all().order_by('created_time')
#         return render(request, 'report/reply.html', locals())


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


# @permission_check(UserType.SystemManager)
# def view_report_detail(request, report_id):
#     try:
#         viewed_report = Report.objects.get(id=report_id)
#         if viewed_report.created_by == request.user:
#             pass
#         elif request.user.has_perm(UserType.SystemManager):
#             pass
#         else:
#             messages.warning(request, _('You have no permission'))
#             return redirect('Homepage')
#     except ObjectDoesNotExist:
#         messages.error(request, "Report doesn't exist, report id: {}".format(report_id))
#         return redirect('report_list')

#     replies = viewed_report.reply_set.all().order_by('created_time')
#     return render(request, 'report/report_detail.html', locals())


#把pass刪掉，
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


# @permission_check(UserType.SystemManager)
# def view_profile(request, reg_id):
#     try:
#         viewed_user = User.objects.get(reg_id=reg_id)
#         privileges = UserType.__members__
#         return render(request, 'user/view_profile.html', locals())
#     except ObjectDoesNotExist:
#         messages.error(request, "User doesn't exist, user id: {}".format(reg_id))
#         return redirect('unit_list')
