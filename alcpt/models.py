import datetime, json, ast

from django.db import connection, models
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from simple_history.models import HistoricalRecords

from alcpt.definitions import UserType, ExamType


class ListField(models.TextField):

    def __init__(self, *args, **kwargs):
        super(ListField, self).__init__(*args, **kwargs)

    def from_db_value(self, value, expression, connection):
        if not value:
            value = []

        if isinstance(value, list):
            return value

        return ast.literal_eval(value)

    def get_prep_value(self, value):
        if value is None:
            return value

        return str(value)

    def value_to_string(self, obj):
        value = self._get_val_from_obj(obj)
        return self.get_db_prep_value(value)

class UserManager(BaseUserManager):
    def create_user(self, reg_id, email=None, password=None, privilege=1, **extra_fields):
        """
        Creates and saves a User.
        """
        if not reg_id:
            raise ValueError("The registration ID must be set")

        email = self.normalize_email(email) if email else None

        user = self.model(
            reg_id=reg_id,
            email=email,
            privilege=privilege,
            **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, reg_id, password, email=None, **extra_fields):
        user = self.create_user(
            reg_id=reg_id,
            email=email,
            password=password,
            privilege=sum(role.value[0] for role in UserType),
            **extra_fields
        )
        return user


# 使用者
# red_id: user's registration id
# privilege: different roles have different privilege
# created_time: user's registration time
# update_time: user update its profile time
class User(AbstractBaseUser):
    history = HistoricalRecords(user_db_constraint=False, excluded_fields=[
        'password', 'last_login', 'browser', 'mfa_totp_secret', 'mfa_backup_codes',
        'mfa_confirmed_at', 'invitation_window', 'invitation_count', 'guide_enabled',
        'guide_done', 'friend_alerts', 'photo', 'cover_photo', 'introduction',
        'gender', 'level', 'experience', 'name', 'email',
    ])
    cover_photo = models.ImageField(upload_to='covers', null=True, blank=True)
    photo = models.ImageField(upload_to='photos', null=True, default="default_propic/default_propic.png")
    reg_id = models.CharField(max_length=50, unique=True)
    email = models.EmailField(blank=True, null=True)
    email_is_verified = models.BooleanField(default=False)
    name = models.CharField(max_length=20, blank=True, null=True)
    gender = models.PositiveSmallIntegerField(blank=True, null=True)
    TESTEE_PRIVILEGE = 1
    privilege = models.PositiveSmallIntegerField(default=TESTEE_PRIVILEGE)     # 1 => Testee
    created_time = models.DateTimeField(auto_now_add=True)
    update_time = models.DateTimeField(auto_now=True)
    IDENTITY_CHOICES = (
        (1, '訪客'),
        (2, '學生'),
        (3, '老師'),
    )
    identity = models.PositiveSmallIntegerField(null=True, default=0)
    introduction = models.TextField(null=True)
    level = models.PositiveSmallIntegerField(default=1)
    experience = models.IntegerField(default=0)
    browser = models.TextField(null=True)
    guide_enabled = models.BooleanField(default=True)
    guide_done = models.BooleanField(default=False)
    friend_alerts = models.BooleanField(default=True)
    invitation_window = models.DateTimeField(null=True)
    invitation_count = models.PositiveSmallIntegerField(default=0)
    mfa_enabled = models.BooleanField(default=False)
    mfa_totp_secret = models.CharField(max_length=64, blank=True, null=True)
    mfa_backup_codes = models.TextField(default='[]', blank=True)
    mfa_confirmed_at = models.DateTimeField(blank=True, null=True)

    objects = UserManager()

    USERNAME_FIELD = 'reg_id'

    def get_short_name(self):
        return self.name

    def get_full_name(self):
        return self.name

    @property
    def is_staff(self):
        return self.has_perm(UserType.SystemManager)

    def has_module_perms(self, app_label):
        return self.is_staff and app_label == 'alcpt'

    @property
    def avatar_url(self):
        if not self.photo or self.photo.name == self._meta.get_field('photo').get_default():
            return static('images/default-avatar.png')
        return reverse('user_avatar', args=[self.pk])

    def has_perm(self, require_privilege, obj=None):
        if isinstance(require_privilege, UserType):
            return bool(self.privilege & require_privilege.value[0])
        return self.is_staff and str(require_privilege).startswith('alcpt.')


class MfaRememberedDevice(models.Model):
    user = models.ForeignKey('User', on_delete=models.CASCADE, related_name='mfa_remembered_devices', db_constraint=False)
    selector = models.CharField(max_length=64, unique=True)
    token_hash = models.CharField(max_length=255)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ('-created_at',)


class EmailToken(models.Model):
    id = models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")
    user = models.ForeignKey('User', on_delete=models.CASCADE, related_name='email_tokens', db_constraint=False)
    kind = models.CharField(max_length=16)
    selector = models.CharField(max_length=32, unique=True)
    token_hash = models.CharField(max_length=64)
    pending_email = models.EmailField(blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)


class Achievement(models.Model):
    """ These objects are what people are earning when contributing """
    trophy = models.ImageField(upload_to='photos', default="default_trophy/default_trophy.png")
    name = models.CharField(max_length=75)
    key = models.CharField(max_length=75)
    description = models.TextField(null=True, blank=True)
    category = models.PositiveSmallIntegerField(default=0)
    point = models.IntegerField(default=0)
    level = models.IntegerField(default=0)
    completion = models.IntegerField(default=0) #每個任務都有完成值

    @property
    def trophy_url(self):
        name = self.trophy.name
        if not name or name in ('default_trophy/default_trophy.png', 'photos/default_trophy.png'):
            return static('images/achievement/trophy.png')
        if name == 'photos/default_badge.png':
            return static('images/achievement/badge.png')
        return reverse('achievement_image', args=[self.pk])

    def __str__(self):
        return self.name


class UserAchievement(models.Model):
    user = models.ForeignKey('User', on_delete=models.CASCADE)
    achievement = models.ForeignKey('Achievement', on_delete=models.PROTECT, related_name="userachievements")
    progress = models.IntegerField(default=0)#使用者的進度值
    unlock = models.BooleanField(default=False)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'achievement'], name='unique_user_achievement'),
        ]


# 學系
# department is ordered by id
class Department(models.Model):
    name = models.CharField(max_length=10, unique=True)

    class Meta:
        ordering = ('id',)

    def __str__(self):
        return self.name


# 中隊
# squadron is ordered by id
class Squadron(models.Model):
    name = models.CharField(max_length=10, unique=True)

    class Meta:
        ordering = ('id',)

    def __str__(self):
        return self.name


def current_roc_year():
    """Use the site's calendar year when a student is created, including after New Year."""
    return timezone.localdate(timezone=timezone.get_default_timezone()).year - 1911


# 學生
# stu_id: student's registration id
# user: student is related to the user
# department: user's department
# grade: user's grade
# squadron: user's squadron
class Student(models.Model):
    year_level = models.PositiveSmallIntegerField(null=True, blank=True)
    stu_id = models.CharField(max_length=50, unique=True)
    user = models.OneToOneField("User", on_delete=models.CASCADE, related_name="student")
    department = models.ForeignKey("Department", on_delete=models.PROTECT, blank=True, null=True)
    grade = models.PositiveSmallIntegerField(default=current_roc_year)
    squadron = models.ForeignKey("Squadron", on_delete=models.PROTECT, blank=True, null=True)

    def get_ID(self):
        return self.stu_id


# 試卷
# is_testpaper: 0 = False = practice; 1 = True = testpaper
# valid: True = testpaper is valid and can be used; False is the opposite
class TestPaper(models.Model):
    name = models.CharField(max_length=100, unique=True)
    question_list = models.ManyToManyField('Question')
    created_time = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey("User", on_delete=models.SET_NULL, null=True, related_name='testee_created')
    is_testpaper = models.BooleanField(default=False)
    is_used = models.BooleanField(default=False)
    update_time = models.DateTimeField(auto_now=True)
    valid = models.BooleanField(default=False)

    def __str__(self):
        return self.name


# 測驗
# exam_type: types of the exam be defined in alcpt/definitions.py
# testpaper: testpaper be used in this exam
# group: the group for the exam
# use_freq: How often this exam is used
# start_time: start time od this exam
# duration: duration of this exam
# finish_time: finish time od this exam
# is_public: if value is False the exam can't be used; True is the opposite
class Exam(models.Model):
    name = models.CharField(max_length=100, unique=True)
    exam_type = models.PositiveSmallIntegerField(default=2)
    testpaper = models.ForeignKey('TestPaper', on_delete=models.PROTECT, null=True)
    use_freq = models.IntegerField(default=0)       # 似乎沒用到
    modified_time = models.DateTimeField(blank=True, null=True)
    average_score = models.FloatField(default=0)     # 資料庫我有加一欄，不影響可以不用刪掉
    start_time = models.DateTimeField(blank=True, null=True)
    created_time = models.DateTimeField(auto_now_add=True)
    duration = models.PositiveSmallIntegerField(default=0)
    created_by = models.ForeignKey('User', on_delete=models.SET_NULL, null=True, related_name='exam_created')
    finish_time = models.DateTimeField(blank=True, null=True)
    is_public = models.BooleanField(default=False)
    testeeList = models.ManyToManyField('User')
    remaining_time = models.BigIntegerField(default=None, null=True)
    is_started = models.BooleanField(default=False)
    
    
    class Meta:
        ordering = ('-created_time',)

    def __str__(self):
        return self.name

    @property
    def correct_rate(self):
        if self.pk is None:
            return 0
        return self.answersheet_set.filter(
            is_tested=True, is_finished=True, score__isnull=False,
        ).aggregate(value=models.Avg('score'))['value'] or 0


class QuestionQuerySet(models.QuerySet):
    def with_valid_answer(self):
        """Single-choice questions need all four options and exactly one answer."""
        return self.alias(
            option_count=models.Count('choice'),
            answer_count=models.Count('choice', filter=models.Q(choice__is_answer=True)),
        ).filter(option_count=4, answer_count=1)

    def ready_for_use(self):
        return self.filter(state=1).with_valid_answer()


# 題目
# q_type: type of the question be defined in alcpt/definitions.py
# q_file: question path of the english listening
# q_content: content of the question
# difficulty: difficulty of the question
# issued_freq: frequency of the question being issued
# correct_freq: fault of frequency of the question
# q_time: 總答此題次數
# q_correct_time: 答對次數
# lasted_updated_by: user of last change the question
# is_valid: if value is False the question can't be used; True is the opposite
# used_to: question is used in what test paper
# faulted_reason: reason of the question fault
# state: state of the question
class Question(models.Model):
    history = HistoricalRecords(user_db_constraint=False)
    objects = QuestionQuerySet.as_manager()

    q_type = models.PositiveSmallIntegerField()
    q_file = models.FileField(upload_to='question_files', null=True)
    q_content = models.TextField(blank=True, null=True)
    difficulty = models.PositiveSmallIntegerField(default=0)
    issued_freq = models.IntegerField(default=0)
    correct_freq = models.IntegerField(default=0)
    q_time = models.IntegerField(default=0)
    q_correct_time = models.IntegerField(default=0)
    created_time = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('User', on_delete=models.CASCADE, blank=True, null=True, related_name='question_created')
    update_time = models.DateTimeField(auto_now=True)
    last_updated_by = models.ForeignKey('User', on_delete=models.CASCADE, blank=True, null=True,
                                        related_name='last_updated')
    is_valid = models.BooleanField(default=False)       # 似乎沒用到
    favorite = models.ManyToManyField('User')
    in_forum = models.BooleanField(default=False)
    faulted_reason = models.CharField(max_length=255, blank=True, null=True, default="")
    STATES_CHOICES = (
        (1, '審核通過'),
        (2, '審核未通過'),
        (3, '等待審核'),
        (4, '被回報錯誤'),
        (5, '被回報錯誤，已處理'),
        (6, '暫存'),
    )
    state = models.SmallIntegerField(choices=STATES_CHOICES, default=6)
    best_reply = models.TextField(blank = True, null = True)
    replier = models.OneToOneField('User', on_delete=models.CASCADE, related_name = "replier", null = True, blank = True)

    class Meta:
        ordering = ('-q_content',)

    @property
    def correct_rate(self):
        return 100 * self.q_correct_time / self.q_time if self.q_time else 0

    def choice_at(self, position):
        """Answer.selected is a one-based position in the displayed option order."""
        choices = list(self.choice_set.all())
        return choices[position - 1] if 1 <= position <= len(choices) else None

    def __str__(self):
        return self.q_content


# 選項
# c_content: content of this option
# question: this option is related to what question
# is_answer: if value is False that this option can't answer; True is the opposite
class Choice(models.Model):
    history = HistoricalRecords(user_db_constraint=False)
    c_content = models.CharField(max_length=255)
    question = models.ForeignKey('Question', on_delete=models.CASCADE)
    is_answer = models.BooleanField(default=False)

    class Meta:
        ordering = ('id',)

    def __str__(self):
        return self.c_content


#討論區
#f_question: the question needed to be discuss
#f_content: discussing content about the question
#f_creator: forum who makes
#data_time: time of creating forum about the question 
class Forum(models.Model):
    f_question = models.ForeignKey('Question', on_delete=models.CASCADE)
    f_content = models.TextField(blank=False, null=False)
    f_creator = models.ForeignKey('User', on_delete=models.CASCADE)
    data_time = models.DateTimeField(blank=True, null=True, default=datetime.datetime.now)


# 答案卷
# exam: this answer sheet is related to what exam
# user: this answer sheet is related to what user
# finish_time: finished time of the answer sheet
# is_tested: 是否有作答 AnswerSheet
# is_finished: if value is False that this answer sheet does not finish; True is the opposite
# score: score of the answer sheet
class AnswerSheet(models.Model):
    history = HistoricalRecords(user_db_constraint=False)
    exam = models.ForeignKey('Exam', on_delete=models.CASCADE, blank=True)
    user = models.ForeignKey('User', on_delete=models.SET_NULL, null=True)      # Student -> User
    finish_time = models.DateTimeField(auto_now_add=True)
    is_tested = models.BooleanField(default=False)
    is_finished = models.BooleanField(default=False)
    score = models.PositiveSmallIntegerField(null=True)
    

    def __str__(self):
        return str(self.user) + '\'s' + str(self.exam)


# 單題答題內容
# answer_sheet: this answer is related to what answer sheet
# question: this answer is related to what question
# selected 從 1 起算，依選項建立順序排列。-1 表示未作答。
class Answer(models.Model):
    answer_sheet = models.ForeignKey('AnswerSheet', on_delete=models.CASCADE)
    question = models.ForeignKey('Question', on_delete=models.CASCADE)
    selected = models.SmallIntegerField(default=-1)

    def __str__(self):
        return self.question.q_content


# 受測者群組
# member: members of the group
# create_by: user of creating the group
# update_time: time of updating group profile
# create_time: create time of the group
class Group(models.Model):
    name = models.CharField(max_length=255, unique=True)
    member = models.ManyToManyField('User', blank=True)     # Student -> User
    created_by = models.ForeignKey("User", on_delete=models.CASCADE, related_name='group_created')
    update_time = models.DateTimeField(auto_now=True)
    created_time = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-name',)

    def __str__(self):
        return self.name


# 公告
# text: content of the proclamation
# is_public: if value is False the proclamation can't be showed; True is the opposite
# create_time: create time of the proclamation
# created_by: user of creating the proclamation
class Proclamation(models.Model):
    audience = models.CharField(max_length=12, default='', blank=True)
    published = models.BooleanField(default=True)
    is_pinned = models.BooleanField(default=False)
    targets = models.ManyToManyField(User, related_name='targeted_announcements', blank=True, db_constraint=False)
    mail_status = models.CharField(max_length=80, blank=True, default='')

    @classmethod
    def schema_state(cls):
        # Inspect only metadata. Never infer a legacy table from a failed query.
        table = connection.ops.quote_name(cls._meta.db_table)
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT * FROM {table} WHERE 1=0")
            columns = {field[0] for field in cursor.description}
        audience_columns = {'audience', 'published', 'mail_status'}
        if not (audience_columns | {'is_pinned'}).intersection(columns):
            return 'legacy'
        if audience_columns <= columns and cls.targets.through._meta.db_table in connection.introspection.table_names():
            return 'ready' if 'is_pinned' in columns else 'without_pin'
        return 'partial'

    @classmethod
    def basic_fields(cls):
        return cls.objects.defer('audience', 'published', 'mail_status', 'is_pinned')

    @classmethod
    def announcements(cls, state):
        rows = cls.objects.filter(recipient__isnull=True)
        if state == 'without_pin':
            rows = rows.defer('is_pinned')
        elif state != 'ready':
            return rows.none()
        return rows.filter(
            models.Q(is_public=True) | models.Q(audience__in=['members', 'selected']))

    @classmethod
    def visible_to(cls, user, state=None):
        state = state or cls.schema_state()
        if state == 'legacy':
            return cls.basic_fields().filter(is_public=True, recipient__isnull=True)
        rows = cls.announcements(state).filter(published=True)
        if not user.is_authenticated:
            return rows.filter(is_public=True)
        return rows.filter(models.Q(is_public=True) | models.Q(audience='members') |
                           models.Q(audience='selected', targets=user)).distinct()

    title = models.TextField(max_length=255)
    text = models.TextField()
    is_read = models.BooleanField(default=True)
    is_public = models.BooleanField(default=False)
    recipient = models.ForeignKey('User', on_delete=models.CASCADE, null=True)
    exam_id = models.PositiveIntegerField(default=0)
    report_id = models.PositiveIntegerField(default=0)
    created_time = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('User', on_delete=models.SET_NULL, null=True, related_name='announcer')

    class Meta:
        ordering = ('-created_time',)

    def __str__(self):
        return self.title


# name: the name of report category
# responsibility: who responsible for this category
# 回報類別
class ReportCategory(models.Model):
    name = models.CharField(max_length=50, unique=True)
    responsibility = models.PositiveSmallIntegerField(default=32)

    def __str__(self):
        return self.name


# category: this report is belong to which category
# question: when the testees taking the exam and thinking the question is issued, then they can press the button, after
#           exam, they can submit the question report.
# reply:    the principal replied.
# supplement_note: when the user reported, they can describe their situation though the supplement to let the category
#             principal get more understanding.
# state: which state of this report.
# 問題回報
class Report(models.Model):
    user_notification = models.BooleanField(default=False)       # use to notify user the report had been change.
    staff_notification = models.BooleanField(default=False)
    category = models.ForeignKey('ReportCategory', on_delete=models.PROTECT)
    question = models.ForeignKey('Question', on_delete=models.CASCADE, blank=True, null=True)
    supplement_note = models.TextField()
    STATES_CHOICES = (
        (1, '待處理'),
        (2, '處理中'),
        (3, '已解決'),
        (4, '暫存')
    )
    state = models.SmallIntegerField(choices=STATES_CHOICES, default=0)
    created_by = models.ForeignKey('User', on_delete=models.CASCADE)
    created_time = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    resolved_by = models.ForeignKey('User', on_delete=models.CASCADE, related_name='resolve_by', blank=True, null=True)
    resolved_time = models.DateTimeField(auto_now=True, blank=True, null=True)

    def __str__(self):
        return self.category


class Reply(models.Model):
    source = models.ForeignKey('Report', null=True, on_delete=models.SET_NULL)
    content = models.TextField()
    created_by = models.ForeignKey('User', null=True, on_delete=models.SET_NULL)
    created_time = models.DateTimeField(auto_now_add=True)

    def store_content(self, content):
        self.reply = json.dumps(content).encode('utf-8').decode('unicode_escape')

    def get_content(self):
        return json.loads(self.content)


class Word_library(models.Model):
    words = models.CharField(max_length=255, unique=True)
    translations = models.CharField(max_length=255)

    def __str__(self):
        return self.words

class OnlineStatus(models.Model):
    user = models.OneToOneField(User,on_delete=models.CASCADE)
    online_status = models.BooleanField(default=False)

    def __str__(self):
        return str(self.online_status)

class LocationUrl(models.Model):
    from_class = models.CharField(default='',max_length=30)
    url_name = models.URLField(max_length=50)
 
    def __str__(self):
        return f"{self.from_class}: {self.url_name}"

class ScoreRecord(models.Model):
    user = models.ForeignKey('User',on_delete=models.CASCADE)
    exam_type = models.IntegerField(choices=[(et.value[0], et.name) for et in ExamType])
    qualified_times = models.PositiveIntegerField(default=0)
    unqualified_times = models.PositiveIntegerField(default=0)
    
    def __str__(self):
        return f"{self.user.reg_id} - {self.get_exam_type_display()}"
    
class ExamResult(models.Model):
    exam = models.OneToOneField('Exam', on_delete=models.DO_NOTHING, null=True)
    range_times = ListField(default=[0,0,0,0,0,0,0,0,0,0])
    testee_num = models.PositiveIntegerField(default=0)   
    tested = models.PositiveIntegerField(default=0)
    not_tested_num = models.PositiveIntegerField(default=0)
    testee_score = ListField(null=True,blank=True)
    testee_grade = ListField(null=True,blank=True)
    qualified_num = models.PositiveIntegerField(default=0)
    unqualified_num = models.PositiveIntegerField(default=0)
    
    def __str__(self):
        return str(self.exam)


class Classroom(models.Model):
    name = models.CharField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    notice = models.TextField(blank=True)
    manager = models.ForeignKey(User, on_delete=models.PROTECT, related_name='managed_rooms')
    members = models.ManyToManyField(User, related_name='rooms', blank=True)
    archived = models.BooleanField(default=False)


class ClassroomEvent(models.Model):
    room = models.ForeignKey(Classroom, on_delete=models.PROTECT)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=24)
    targets = models.JSONField(default=list)
    created = models.DateTimeField(auto_now_add=True)


class Friendship(models.Model):
    first = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    second = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    accepted = models.BooleanField(default=False)
    blocked = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['first', 'second'], name='friend_pair'),
            models.CheckConstraint(condition=models.Q(first__lt=models.F('second')), name='ordered_pair'),
        ]


class MfaAttempt(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    window = models.DateTimeField(null=True)
    failures = models.PositiveIntegerField(default=0)
    last_step = models.BigIntegerField(default=-1)


class MailDispatch(models.Model):
    # Keep a receipt, without retaining message bodies or recipient addresses.
    reference = models.CharField(max_length=32, primary_key=True)
    sender = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, db_constraint=False)
    created = models.DateTimeField(auto_now_add=True)
    total = models.PositiveIntegerField()
    skipped = models.PositiveIntegerField()
    accepted = models.PositiveIntegerField(default=0)
    refused = models.PositiveIntegerField(default=0)
    finished = models.BooleanField(default=False)


class FriendCode(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE)
    code = models.CharField(max_length=8, unique=True)


class FriendMessage(models.Model):
    friendship = models.ForeignKey(Friendship, on_delete=models.CASCADE)
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['friendship', 'id'], name='friend_message_order')]


class ChatRoom(models.Model):
    # Class chats always use the live classroom roster. Only private groups
    # store their own name and membership.
    classroom = models.OneToOneField(Classroom, null=True, blank=True, on_delete=models.CASCADE)
    code = models.CharField(max_length=6, unique=True, null=True, blank=True)
    name = models.CharField(max_length=60, blank=True)
    members = models.ManyToManyField(User, related_name='chat_groups', blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)


class RoomMessage(models.Model):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE)
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.CharField(max_length=1000)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['room', 'id'], name='room_message_page')]


class ExamAttempt(models.Model):
    """Only attempts started under this version are eligible for automatic settlement."""

    sheet = models.OneToOneField(AnswerSheet, on_delete=models.CASCADE, related_name='attempt', db_constraint=False)
    questions = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
