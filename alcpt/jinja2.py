from django.templatetags.static import static
from django.urls import reverse
from django.utils.timezone import template_localtime
from django.utils.translation import gettext, get_language
from .definitions import UserType

from jinja2 import Environment

from .templatetags import web_filters


# Only translate the standard unit names for display. The original names
# and IDs are still used when editing a unit or submitting a form.
UNIT_NAMES_EN = {
    '資管系': 'Information Management',
    '資訊管理學系': 'Department of Information Management',
    '法律系': 'Law',
    '財管系': 'Financial Management',
    '運籌系': 'Logistics Management',
    '學生一中隊': '1st Student Squadron',
    '學生二中隊': '2nd Student Squadron',
    '學生三中隊': '3rd Student Squadron',
    '學生四中隊': '4th Student Squadron',
    '實習旅部': 'Cadet Brigade Headquarters',
}


def unit_name(unit):
    name = str(unit)
    if (get_language() or '').startswith('en'):
        return UNIT_NAMES_EN.get(name, name)
    return name


# Friend notifications are stored in Chinese. Translate only system-generated
# notices at read time so switching languages also updates existing entries.
FRIEND_NOTICES_EN = {
    ('friend_req', '收到好友邀請'): ('New friend request', 'sent you a friend request.'),
    ('friend_event', '已婉拒好友邀請'): ('Friend request declined', 'declined your friend request.'),
    ('friend_event', '已撤回好友邀請'): ('Friend request withdrawn', 'withdrew a friend request.'),
    ('friend_event', '已接受好友邀請'): ('Friend request accepted', 'accepted your friend request.'),
    ('friend_chat', '好友新訊息'): ('New message', 'sent you a message.'),
}


def notification_preview(item):
    if (get_language() or '').startswith('en'):
        notice = FRIEND_NOTICES_EN.get((item.audience, item.title))
        if notice:
            title, action = notice
            name = (item.created_by and item.created_by.name) or 'Someone'
            return title, f'{name} {action}'
    return item.title, item.text


# The dashboard and navigation use the same ordered list of permitted tasks.
ROLE_TASKS = {
    UserType.SystemManager: ('系統管理員', [
        ('使用者管理', 'User List', 'user_list'),
        ('單位管理', 'Unit List', 'unit_list'),
        ('班級管理', 'Classes', 'community'),
        ('統一寄送 Email', 'Send email', 'compose_mail'),
        ('公告管理', 'Announcements', 'proclamation_manage'),
        ('回報分類', 'ReportCategory List', 'report_category_list'),
        ('管理共用單字庫', 'Manage vocabulary', 'word_library'),
        ('成就管理', 'Achievement List', 'achievement_list'),
    ]),
    UserType.TestManager: ('考試管理員', [
        ('管理試卷', 'TestPaper List', 'testpaper_list'),
        ('設定受測群組', 'Testee Group List', 'testee_group_list'),
        ('安排考試', 'Exam List', 'exam_list'),
    ]),
    UserType.TBManager: ('題庫管理員', [
        ('審核待審題目', 'Review questions', 'question_review'),
        ('查看題庫', 'Question List', 'tbmanager_question_list'),
    ]),
    UserType.TBOperator: ('題目操作員', [
        ('新增聽力題', 'Add listening question', 'question_create', 'listening'),
        ('新增閱讀題', 'Add reading question', 'question_create', 'reading'),
        ('我的題目與送審', 'My questions', 'tboperator_question_list'),
    ]),
    UserType.Viewer: ('成績檢閱者', [
        ('查詢與匯出成績', 'View and export scores', 'exam_score_list'),
    ]),
    UserType.Testee: ('受測者', [
        ('參加考試', 'My exams', 'testee_exam_list', 1),
        ('查看成績', 'Score Record', 'testee_score_list', 1),
        ('繼續練習', 'My practice sessions', 'testee_exam_list', 3),
        ('聽力練習', 'Listening Practice', 'testee_practice_create', 'listening'),
        ('閱讀練習', 'Reading Practice', 'testee_practice_create', 'reading'),
        ('收藏題目', 'Favorite Question', 'favorite_question_list'),
        ('討論區', 'Forum', 'forum'),
        ('共用單字庫', 'Word Library', 'word_library'),
        ('我的成就', 'Achievement', 'testee_achievement_list'),
        ('排行榜', 'Leaderboard', 'leaderboard'),
    ]),
}


def role_menu(request):
    if not request.user.is_authenticated:
        return []
    if hasattr(request, '_role_menu'):
        return request._role_menu
    zh = (get_language() or 'zh').startswith('zh')
    menu = []
    for role, (label, tasks) in ROLE_TASKS.items():
        if not request.user.has_perm(role):
            continue
        if role == UserType.Testee and request.user.has_perm(UserType.SystemManager):
            tasks = [task for task in tasks if task[2] != 'word_library']
        links = [(cn if zh else gettext(en), reverse(route, args=args), 0)
                 for cn, en, route, *args in tasks]
        if role in (UserType.SystemManager, UserType.TestManager, UserType.TBManager):
            count = web_filters._get_report_notification_for_responsibility(role.value[0])
            links.append(('處理問題回報' if zh else 'Handle reports',
                          reverse('responsible_report_list', args=[role.name]), count))
        menu.append((role.name, label if zh else gettext(role.name), links))
    request._role_menu = menu
    return menu


def environment(**options):
    env = Environment(**options)
    env.globals.update({
        'notification_preview': notification_preview,
        'role_menu': role_menu,
        'static': static,
        'url': reverse,
        'trans': gettext,
    })

    env.filters['localtime'] = template_localtime
    env.filters['unit_name'] = unit_name
    # add custom filters
    filters = [
        'has_perm',
        'has_perms',
        'has_permission',
        'replace_page',
        'readable_exam_type',
        'readable_user_type',
        'readable_question_type',
        'readable_question_difficulty',
        'linebreaksbr',
        'unread_count',
        'range_to',
        'loop_up',
        'is_student',
        'readableIdentity',
        'student_data',
        'check_correct',
        'readable_state',
        'readable_report_state',
        'trans_int',
        'responsible_unit',
        'question_kind',
        'is_finished',
        'belongs_to',
        'summary',
        'readable_question_query_content',
        'readable_user_query_contents',
        'question_type_transfer_to_original_data',
        'get_report_notification',
        'get_SystemManager_report_notification',
        'get_TestManager_report_notification',
        'get_TBManager_report_notification',
        'isAlpha',
    ]

    for f in filters:
        env.filters[f] = getattr(web_filters, f)

    return env
