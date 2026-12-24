from .profile_forms import ProfileEditForm, StudentRegistrationForm
from django.views.decorators.cache import never_cache
from django.http import JsonResponse
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.http import url_has_allowed_host_and_scheme
from django.shortcuts import render, redirect
from django.utils import timezone
from django.contrib import auth
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.contrib.auth.password_validation import validate_password
from django.conf import settings
from botocore.exceptions import BotoCoreError, ClientError
from django.core.cache import cache

from Online_Exam.settings import LOGIN_REDIRECT_URL, LOGOUT_REDIRECT_URL
from alcpt.definitions import UserType, Identity
from alcpt.forms import CaptchaForm
from alcpt.models import User, Department, Squadron, Report, Reply, OnlineStatus, Student
from alcpt.email import email_verified, reset_password_mail, inspect_token, redeem_token
from django.views.decorators.http import require_POST
from alcpt.managerfuncs import systemmanager
from django.utils.translation import gettext as _

from django.views.generic import View
from alcpt.views import OnlineUserStat
from django.utils.decorators import method_decorator
from django.contrib.auth import login, authenticate
from alcpt.mfa import (
    MFA_NEW_BACKUP_CODES,
    MFA_PENDING_NEXT,
    MFA_PENDING_STARTED_AT,
    MFA_PENDING_USER_ID,
    MFA_REMEMBER_COOKIE,
    MFA_SESSION_VERIFIED,
    MFA_SETUP_SECRET,
    MFA_SETUP_STARTED_AT,
    backup_code_count,
    clear_remembered_devices,
    encode_backup_codes,
    generate_backup_codes,
    generate_totp_secret,
    get_totp,
    get_provisioning_uri,
    get_qr_data_uri,
    remember_device_cookie_value,
    set_remembered_device_cookie,
    verify_mfa_code,
)

# 註冊
class Register(View):
    template_name = 'registration/register.html'

    def get(self, request):
        # 傳入 Identity Enum 供前端自動生成下拉選單
        return render(request, self.template_name, {
            'Identity': Identity, 'departments': Department.objects.all(),
            'squadrons': Squadron.objects.all(),
        })

    @transaction.atomic
    def post(self, request):
        reg_id = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm = request.POST.get('confirm')
        identity = request.POST.get('identity')  # 1=Visitor, 2=Student, 3=Teacher

        # ---------- 基本驗證 ----------
        if not reg_id or not email or not password or not confirm:
            messages.error(request, _('All fields are required.'))
            return redirect('register')

        if password != confirm:
            messages.error(request, _('Passwords do not match.'))
            return redirect('register')

        if User.objects.filter(reg_id=reg_id).exists():
            messages.error(request, _('Account already exists.'))
            return redirect('register')

        if User.objects.filter(email=email).exists():
            messages.error(request, _('Email already registered.'))
            return redirect('register')

        # ---------- 建立新帳號 ----------
        if identity not in {str(role.value[0]) for role in Identity}:
            messages.error(request, '請選擇身分。')
            return redirect('register')
        identity_value = int(identity)
        if identity_value == Identity.Student.value[0]:
            form = StudentRegistrationForm(request.POST)
            if not form.is_valid():
                messages.error(request, '請選擇有效中隊、系別、年級並填寫年班。')
                return redirect('register')
            details = form.cleaned_data

        user = User.objects.create_user(
            reg_id=reg_id,
            email=email,
            password=password,
            identity=identity_value
        )

        # ---------- 指定權限 (privilege) ----------
        if identity_value in [Identity.Visitor.value[0], Identity.Student.value[0]]:
            # 訪客與學生 → 受測者
            privilege_value = UserType.Testee.value[0]
        elif identity_value == Identity.Teacher.value[0]:
            # 老師 → 成績檢閱者
            privilege_value = UserType.Viewer.value[0]
        else:
            privilege_value = UserType.Testee.value[0]

        # 強制更新 privilege 欄位
        user.privilege = privilege_value
        user.save(update_fields=['privilege'])

        # ---------- 如果是學生，建立 Student ----------
        if identity_value == Identity.Student.value[0]:
            Student.objects.create(
                user=user, stu_id=f"S{user.id:04d}",
                department=details['department'], squadron=details['squadron'],
                grade=details['class_year'], year_level=details['year_level'],
            )

        # ---------- 建立在線狀態紀錄 ----------
        OnlineStatus.objects.create(user=user, online_status=False)

        # ---------- 自動登入並強制設定 MFA ----------
        auth_user = auth.authenticate(request, username=reg_id, password=password)
        if auth_user is not None:
            messages.success(request, _('Welcome! Please enable multi-factor authentication.'))
            return complete_login(request, auth_user, 'mfa_setup', force_next=True)

        messages.success(request, _('Register success, please login.'))
        return redirect('login')



def complete_login(request, user, next_page=LOGIN_REDIRECT_URL, force_next=False):
    login_user, created = OnlineStatus.objects.get_or_create(user=user)
    login_user.online_status = True
    login_user.save()

    if user.last_login is None and not force_next:
        request.session[MFA_SESSION_VERIFIED] = user.mfa_enabled
        auth.login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        user.browser = request.session.session_key
        user.save(update_fields=['browser'])

        departments = Department.objects.all()
        squadrons = Squadron.objects.all()
        messages.warning(request, _('Fist login, please edit your data'))
        privileges = UserType.__members__
        identities = Identity.__members__.values()
        return render(request, 'registration/edit_profile.html',
                      dict(user=user,
                           privileges=privileges,
                           identities=identities,
                           departments=departments,
                           squadrons=squadrons))

    request.session[MFA_SESSION_VERIFIED] = user.mfa_enabled
    auth.login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    user.browser = request.session.session_key
    user.save(update_fields=['browser'])
    messages.success(request, _('Login Success.'))
    if next_page == LOGIN_REDIRECT_URL:
        return redirect('Homepage')
    if not url_has_allowed_host_and_scheme(next_page, {request.get_host()}, require_https=request.is_secure()):
        next_page = '/'
    return redirect(next_page)


def user_is_active(user):
    return getattr(user, 'is_active', True)


def clear_pending_mfa(request):
    for key in (MFA_PENDING_USER_ID, MFA_PENDING_NEXT, MFA_PENDING_STARTED_AT):
        request.session.pop(key, None)


def start_mfa_challenge(request, user, next_page):
    request.session[MFA_PENDING_USER_ID] = user.id
    request.session[MFA_PENDING_NEXT] = next_page
    request.session[MFA_PENDING_STARTED_AT] = timezone.now().timestamp()
    request.session.modified = True
    return redirect('mfa_verify')


# 登入
class Login(View,OnlineUserStat):
    
    template_name = 'registration/login.html'
    
    def do_content_works(self,request):  
        captcha = CaptchaForm()
        if request.user.is_authenticated:
            return redirect('/')

        else:
            return dict(captcha=captcha)
    
    def post(self,request):
        captcha = CaptchaForm(request.POST)
        if captcha.is_valid():  # 驗證通過
            reg_id = request.POST.get('reg_id', '')
            password = request.POST.get('password', '')
            next_page = request.POST.get('next') or request.GET.get('next') or LOGIN_REDIRECT_URL

            try:
                user = auth.authenticate(request, username=reg_id, password=password)
                
                if user is None or not user_is_active(user):
                    messages.error(request, _('Wrong Password or User unexist.'))
                    return redirect('login')
                    #return render(request,self.template_name,dict(captcha=captcha))

                # Every successful password login must pass the MFA challenge.
                # The remember-device option is still available after verification
                # for session/device management, but it must not skip this screen.
                if user.mfa_enabled:
                    return start_mfa_challenge(request, user, next_page)

                if not user.mfa_enabled:
                    clear_pending_mfa(request)
                    messages.warning(request, _('Please enable multi-factor authentication.'))
                    return complete_login(request, user, 'mfa_setup', force_next=True)

                clear_pending_mfa(request)
                return complete_login(request, user, next_page)

            except ObjectDoesNotExist:
                return redirect('login')
        else:
            # online_num = OnlineStatus.objects.filter(online_status=True).count()
            messages.error(request, _('Verification code error'))
            return redirect('login')


@method_decorator(never_cache, name='dispatch')
class MfaVerify(View):
    template_name = 'registration/mfa_verify.html'

    def get_pending_user(self, request):
        user_id = request.session.get(MFA_PENDING_USER_ID)
        started_at = request.session.get(MFA_PENDING_STARTED_AT)
        if not user_id or not started_at:
            clear_pending_mfa(request)
            return None
        if timezone.now().timestamp() - started_at > settings.MFA_CHALLENGE_TIMEOUT_SECONDS:
            clear_pending_mfa(request)
            return None
        try:
            user = User.objects.get(id=user_id, mfa_enabled=True)
        except User.DoesNotExist:
            clear_pending_mfa(request)
            return None
        if not user_is_active(user):
            clear_pending_mfa(request)
            return None
        return user

    def get(self, request):
        user = self.get_pending_user(request)
        if user is None:
            if request.user.is_authenticated:
                return redirect('/')
            messages.error(request, _('Please login first.'))
            return redirect('login')

        return render(request, self.template_name)

    def post(self, request):
        user = self.get_pending_user(request)
        if user is None:
            messages.error(request, _('Please login first.'))
            return redirect('login')

        if verify_mfa_code(user, request.POST.get('code')):
            next_page = request.session.get(MFA_PENDING_NEXT, LOGIN_REDIRECT_URL)
            clear_pending_mfa(request)
            response = complete_login(request, user, next_page, force_next=True)
            if request.POST.get('remember_device'):
                cookie_value = remember_device_cookie_value(user, request)
                set_remembered_device_cookie(response, cookie_value)
            return response

        messages.error(request, _('Verification code error'))
        return redirect('mfa_verify')


@method_decorator(login_required, name='dispatch')
class MfaSecurity(View, OnlineUserStat):
    template_name = 'registration/security.html'

    def do_content_works(self, request):
        remembered_devices = request.user.mfa_remembered_devices.filter(
            expires_at__gt=timezone.now()
        )
        return {
            'backup_code_count': backup_code_count(request.user),
            'remembered_device_count': remembered_devices.count(),
            'remembered_devices': remembered_devices,
        }


@method_decorator(login_required, name='dispatch')
@method_decorator(never_cache, name='dispatch')
class MfaSetup(View, OnlineUserStat):
    template_name = 'registration/mfa_setup.html'

    def do_content_works(self, request):
        if request.user.mfa_enabled:
            messages.info(request, _('Multi-factor authentication is already enabled.'))
            return redirect('account_security')

        secret = request.session.get(MFA_SETUP_SECRET)
        started_at = request.session.get(MFA_SETUP_STARTED_AT)
        if secret and (not started_at or timezone.now().timestamp() - started_at > settings.MFA_SETUP_TIMEOUT_SECONDS):
            request.session.pop(MFA_SETUP_SECRET, None)
            request.session.pop(MFA_SETUP_STARTED_AT, None)
            secret = None
        if not secret:
            secret = generate_totp_secret()
            request.session[MFA_SETUP_SECRET] = secret
            request.session[MFA_SETUP_STARTED_AT] = timezone.now().timestamp()
            request.session.modified = True

        uri = get_provisioning_uri(request.user, secret)
        return {
            'qr_data_uri': get_qr_data_uri(uri),
            'manual_secret': secret,
        }

    @transaction.atomic
    def post(self, request):
        request.user = User.objects.select_for_update().get(pk=request.user.pk)
        if request.user.mfa_enabled:
            return redirect('account_security')

        secret = request.session.get(MFA_SETUP_SECRET)
        started_at = request.session.get(MFA_SETUP_STARTED_AT)
        if (not secret or not started_at or
                timezone.now().timestamp() - started_at > settings.MFA_SETUP_TIMEOUT_SECONDS):
            request.session.pop(MFA_SETUP_SECRET, None)
            request.session.pop(MFA_SETUP_STARTED_AT, None)
            messages.error(request, _('Verification code error'))
            return redirect('mfa_setup')

        verified = verify_mfa_code(request.user, request.POST.get('code'), setup_secret=secret)
        if not verified:
            messages.error(request, _('Verification code error'))
            return redirect('mfa_setup')

        backup_codes = generate_backup_codes()
        request.user.mfa_enabled = True
        request.user.mfa_totp_secret = secret
        request.user.mfa_backup_codes = encode_backup_codes(backup_codes)
        request.user.mfa_confirmed_at = timezone.now()
        request.user.save(update_fields=[
            'mfa_enabled',
            'mfa_totp_secret',
            'mfa_backup_codes',
            'mfa_confirmed_at',
        ])
        request.session.pop(MFA_SETUP_SECRET, None)
        request.session.pop(MFA_SETUP_STARTED_AT, None)
        request.session[MFA_SESSION_VERIFIED] = True
        request.session[MFA_NEW_BACKUP_CODES] = backup_codes
        request.session.modified = True
        response = redirect('mfa_backup_codes')
        if request.POST.get('remember_device'):
            set_remembered_device_cookie(response, remember_device_cookie_value(request.user, request))
        return response


@method_decorator(login_required, name='dispatch')
@method_decorator(never_cache, name='dispatch')
class MfaBackupCodes(View, OnlineUserStat):
    template_name = 'registration/mfa_backup_codes.html'

    def do_content_works(self, request):
        return {
            'backup_codes': request.session.pop(MFA_NEW_BACKUP_CODES, []),
            'backup_code_count': backup_code_count(request.user),
        }

    def post(self, request):
        if not request.user.mfa_enabled:
            return redirect('account_security')

        if not verify_mfa_code(request.user, request.POST.get('code')):
            messages.error(request, _('Verification code error'))
            return redirect('mfa_backup_codes')

        backup_codes = generate_backup_codes()
        request.user.mfa_backup_codes = encode_backup_codes(backup_codes)
        request.user.save(update_fields=['mfa_backup_codes'])
        request.session[MFA_NEW_BACKUP_CODES] = backup_codes
        request.session.modified = True
        messages.success(request, _('Backup codes regenerated.'))
        return redirect('mfa_backup_codes')


@login_required
def mfa_disable(request):
    if request.method != 'POST':
        return redirect('account_security')

    if not request.user.mfa_enabled:
        return redirect('account_security')

    password = request.POST.get('password')
    code = request.POST.get('code')
    if not request.user.check_password(password) or not verify_mfa_code(request.user, code):
        messages.error(request, _('Wrong Password or User unexist.'))
        return redirect('account_security')

    clear_remembered_devices(request.user)
    request.user.mfa_enabled = False
    request.user.mfa_totp_secret = None
    request.user.mfa_backup_codes = '[]'
    request.user.mfa_confirmed_at = None
    request.user.save(update_fields=[
        'mfa_enabled',
        'mfa_totp_secret',
        'mfa_backup_codes',
        'mfa_confirmed_at',
    ])
    response = redirect('account_security')
    response.delete_cookie(MFA_REMEMBER_COOKIE)
    messages.success(request, _('Multi-factor authentication disabled.'))
    return response


@login_required
def mfa_remove_remembered_device(request, device_id):
    if request.method != 'POST':
        return redirect('account_security')

    request.user.mfa_remembered_devices.filter(id=device_id).delete()
    messages.success(request, _('Remembered device removed.'))
    return redirect('account_security')


# 登出
@login_required
def logout(request, relogin=False):
    session_id = request.COOKIES.get('sessionid')
    if session_id:
        with transaction.atomic():
            changed = User.objects.filter(pk=request.user.pk, browser=session_id).update(browser=None)
            if changed:
                OnlineStatus.objects.filter(user=request.user).update(online_status=False)

    auth.logout(request)

    if relogin:
        return
    else:
        messages.success(request, _('Logout Success.'))

    return redirect(LOGOUT_REDIRECT_URL)



# 檢視個人資料
@method_decorator(login_required, name='dispatch')
class Profile(View, OnlineUserStat):

    template_name = 'registration/profile.html'

    def do_content_works(self, request):
        user = request.user
        privileges = UserType.__members__

        return dict(user=user, privileges=privileges)



# 編輯個人資料
@method_decorator(login_required,name='dispatch')
class EditProfile(View,OnlineUserStat):
    
    template_name = 'registration/edit_profile.html'
    
    def do_content_works(self,request):
        user = request.user
        privileges = UserType.__members__
        identities = Identity.__members__.values()
        departments = Department.objects.all()
        squadrons = Squadron.objects.all()
        
        return dict(user=user, privileges=privileges, departments=departments, squadrons=squadrons) 

    def post(self, request):
        user = request.user

        name = request.POST.get('name')
        gender = int(request.POST.get('gender') or user.gender or 3)
        introduction = request.POST.get('introduction')
        is_student = user.identity == Identity.Student.value[0]
        profile_form = ProfileEditForm(request.POST, request.FILES, user=user, is_student=is_student)
        if not profile_form.is_valid():
            messages.error(request, ' '.join(error for errors in profile_form.errors.values() for error in errors))
            return redirect('profile_edit')
        photo = profile_form.cleaned_data['photo_file']
        if profile_form.cleaned_data['cover_photo']:
            user.cover_photo = profile_form.cleaned_data['cover_photo']

        try:
            with transaction.atomic():
                systemmanager.update_user(
                    user=user, name=name, gender=gender, introduction=introduction, photo=photo
                )
                if is_student and 'stu_id' in request.POST:
                    profile_form.save_student()

        except (BotoCoreError, ClientError, OSError):
            messages.error(request, '圖片儲存失敗，原有資料已保留，請稍後再試。')
            return redirect('profile_edit')

        messages.success(request, _('Saved profile successfully.'))
        return redirect('profile')

# 編輯個人資料
#@method_decorator(login_required, name='dispatch')
#class EditProfile(View):
    #template_name = 'registration/edit_profile.html'

  #  def get(self, request):
       # context = self.do_content_works(request)
      # return render(request, self.template_name, context)

    #def do_content_works(self, request):
        #user = request.user
       # departments = Department.objects.all()
      #  squadrons = Squadron.objects.all()

        # 建立 privileges list，判斷每個是否被勾選
        #privileges_list = []
        #for name, enum in UserType.__members__.items():
         #   privileges_list.append({
          #      "name": name,
           #     "label": name,  # 如果 enum 有 label 可以改成 enum.value[1]
            #    "checked": bool(user.privilege & enum.value[0])
           # })

        #return {
         #   "user": user,
          #  "privileges": privileges_list,
           # "departments": departments,
            #"squadrons": squadrons,
       # }

    #def post(self, request):
     #   user = request.user

        # ---- 更新基本資料 ----
        #user.name = request.POST.get('name', user.name)
        #try:
       #     user.gender = int(request.POST.get('gender', user.gender))
      #  except (ValueError, TypeError):
     #       pass
    #    user.introduction = request.POST.get('introduction', user.introduction)
   #     photo = request.FILES.get('photo_file')
  #      if photo:
 #           user.photo = photo
#        user.save()

        # ---- 更新權限 ----
        #privileges_selected = request.POST.getlist('privileges')  # list of privilege names
        #privilege_value = 0
        #for name in privileges_selected:
        #    if name in UserType.__members__:
        #        privilege_value |= UserType[name].value[0]  # 將選中的 bitmask 加到 privilege_value
        #user.privilege = privilege_value
        #user.save()

        # ---- 更新學生資料 ----
 #       if user.identity == 2:  # 身分是學生
#            student, _ = Student.objects.get_or_create(user=user)

      #      grade = request.POST.get('grade')
     #       if grade:
    #            try:
   #                 student.grade = int(grade)
  #              except ValueError:
 #                   pass
#
   #         department_id = request.POST.get('department')
  #          if department_id:
 #               student.department = Department.objects.filter(id=department_id).first()
#
   #         squadron_id = request.POST.get('squadron')
  #          if squadron_id:
 #               student.squadron = Squadron.objects.filter(id=squadron_id).first()
#
 #           student.save()
#
#        messages.success(request, ("Saved profile successfully."))
#        return redirect('profile')  # 導向自己的個人資料頁
    

@method_decorator(login_required, name='dispatch')
class ChangePassword(View, OnlineUserStat):

    template_name = 'registration/password_change.html'

    def do_content_works(self, request):
        return {}

    def post(self, request):
        user = request.user
        old_password = request.POST.get('old_password')
        new_password = request.POST.get('new_password')
        verification_password = request.POST.get('verification_password')

        if not user.check_password(old_password):
            messages.error(request, _('Old password does not match.'))
            return redirect('password_change')

        if user.mfa_enabled and not verify_mfa_code(user, request.POST.get('mfa_code')):
            messages.error(request, _('Verification code error'))
            return redirect('password_change')

        if new_password != verification_password:
            messages.error(request, _('New password and confirm password do not match.'))
            return redirect('password_change')

        if new_password == old_password:
            messages.error(request, _('New password and old password are the same.'))
            return redirect('password_change')

        user.set_password(new_password)
        user.update_time = timezone.now()
        user.save(update_fields=['password', 'update_time'])
        clear_remembered_devices(user)

        messages.success(request, _('Password changed successfully. Please login again.'))
        return redirect('login')



@transaction.atomic
def reset_password(request, encode_reg_id):
    token_record = inspect_token(encode_reg_id, 'reset')
    if token_record is None:
        messages.error(request, _("Invalid or expired reset link."))
        return redirect('login')
    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        verification_password = request.POST.get('verification_password')

        if new_password != verification_password:
            messages.warning(request, _("New password and verificaiton password doesn't match."))
            return render(request, 'registration/password_reset.html', locals())
        else:
            if not new_password:
                messages.error(request, _("Password cannot be empty."))
                return render(request, 'registration/password_reset.html', locals())
            try:
                validate_password(new_password, token_record.user)
            except ValidationError as error:
                for message in error.messages:
                    messages.error(request, message)
                return render(request, 'registration/password_reset.html', locals())
            redeemed = redeem_token(encode_reg_id, 'reset')
            if redeemed is None:
                messages.error(request, _("Invalid or expired reset link."))
                return redirect('login')
            user = redeemed.user

            user.set_password(new_password)
            user.save(update_fields=['password', 'update_time'])
            clear_remembered_devices(user)
            messages.success(request, _("Reset password successfully, please login with new password."))
            return redirect('login')
    else:
        return render(request, 'registration/password_reset.html', locals())


@login_required
@require_POST
def verification(request):
    user = request.user
    new_email = (user.email or '').strip() if request.POST.get('action') == 'verify_current' else (request.POST.get('verified_email') or '').strip()
    if not new_email:
        messages.error(request, _("Email cannot be empty."))
        return redirect('email_setting')
    from django.core.validators import validate_email
    try:
        validate_email(new_email)
    except ValidationError:
        messages.error(request, '請輸入有效的電子郵件地址。')
        return redirect('email_setting')
    if settings.GMAIL_API_ENABLED and not all((
        settings.GMAIL_CLIENT_ID, settings.GMAIL_CLIENT_SECRET, settings.GMAIL_REFRESH_TOKEN,
    )):
        messages.error(request, '官方信箱尚未完成 Gmail 授權，請聯絡管理員。')
        return redirect('email_setting')
    if not settings.GMAIL_API_ENABLED and settings.EMAIL_BACKEND in ('django.core.mail.backends.console.EmailBackend', 'django.core.mail.backends.dummy.EmailBackend', 'django.core.mail.backends.locmem.EmailBackend'):
        messages.error(request, '目前尚未啟用實際寄信服務，請聯絡管理員。')
        return redirect('email_setting')
    try:
        if not email_verified(user, new_email, request.user):
            raise RuntimeError('Email backend did not accept the message')
        messages.success(request, '驗證信已交給寄信服務，請到信箱收信並點擊連結。')
    except Exception:
        import logging
        logging.getLogger(__name__).exception('Failed to send verification email')
        messages.error(request, '驗證信寄送失敗，請稍後再試或聯絡管理員。')
    return redirect('email_setting')


@login_required
@transaction.atomic
def verify_done(request, encode_email):
    user = User.objects.select_for_update().get(pk=request.user.pk)
    record = inspect_token(encode_email, 'verify')
    if record is None or record.user_id != user.pk:
        messages.error(request, _("Invalid verification link."))
        return redirect('profile')
    record = redeem_token(encode_email, 'verify')
    if record is None:
        messages.error(request, _("Invalid verification link."))
        return redirect('profile')
    user.email = record.pending_email
    user.email_is_verified = True
    user.save(update_fields=['email', 'email_is_verified'])
    messages.success(request, _("Verfication Success"))
    return redirect('profile')


def forget_password(request):
    if request.method == 'POST':
        reg_id = request.POST.get('reg_id')
        email = request.POST.get('email')

        from django.core.cache import cache
        import hashlib
        key = 'email-ratelimit:' + hashlib.sha256((request.META.get('REMOTE_ADDR', '') + ':' + str(reg_id)).encode()).hexdigest()
        if cache.get(key, 0) < 5:
            cache.set(key, cache.get(key, 0) + 1, 900)
            if User.objects.filter(reg_id=reg_id, email=email).exists():
                try:
                    reset_password_mail(reg_id, email)
                except Exception:
                    pass
        messages.success(request, _("If the account matches, a reset link will be sent."))
        return redirect('login')
    else:
        return render(request, 'email_to_reset_password.html')


# 取得個人所回報的所有問題
@method_decorator(login_required, name='dispatch')
class ReportList(View, OnlineUserStat):

    template_name = 'registration/report_list.html'

    def do_content_works(self, request):
        reports = Report.objects.filter(created_by=request.user).order_by('-created_time')
        return dict(reports=reports)


@method_decorator(login_required, name='dispatch')
class ReportDetail(View, OnlineUserStat):

    template_name = 'registration/report_detail.html'

    def do_content_works(self, request, report_id):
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

        Report.objects.filter(id=report_id).update(user_notification=False)

        replies = viewed_report.reply_set.all().order_by('created_time')
        return dict(viewed_report=viewed_report, replies=replies)

    def post(self, request, report_id):
        viewed_report = get_object_or_404(Report, pk=report_id, created_by=request.user)

        if viewed_report.state == 3 or viewed_report.resolved_by:
            messages.warning(request, _('This report had been resolved.'))
            return redirect('report_list')

        reply = request.POST.get('reply')
        new_reply = Reply.objects.create(source=viewed_report, content=reply, created_by=request.user)
        viewed_report.user_notification = False
        viewed_report.staff_notification = True
        viewed_report.save()
        return redirect('report_list')


@login_required
def email(request):
    user = request.user
    return render(request, 'registration/email.html', locals())

@never_cache
@require_POST
def renew_session(request):
    if not request.user.is_authenticated or not request.session.get(MFA_SESSION_VERIFIED):
        return JsonResponse({'active': False}, status=401)
    request.session.modified = True
    return JsonResponse({'active': True})
