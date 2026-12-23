"""Online_Exam URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/1.11/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  url(r'^$', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  url(r'^$', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.conf.urls import url, include
    2. Add a URL to urlpatterns:  url(r'^blog/', include('blog.urls'))
"""
from django.views.generic import RedirectView
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path, re_path
from django.conf.urls.i18n import i18n_patterns

from alcpt import registration, system, views, exam, question, viewer, testee, group, proclamation

from django.views.decorators.cache import never_cache
from alcpt.decorators import permission_check
from alcpt.definitions import UserType
from alcpt.views import EmailSettingView



# ^ means beginning of the line, $ means end of the line
from alcpt.community import room_chat, community, friend_chat, friend_presence, chat_alerts

urlpatterns = [
    path('account/<int:user_id>/cover/', system.user_cover, name='user_cover'),
    path('account/<int:user_id>/avatar/', system.user_avatar, name='user_avatar'),
    path('achievement/<int:achievement_id>/image/', system.achievement_image, name='achievement_image'),
    path('community/rooms/<int:room_id>/', room_chat, name='room_chat'),
    path('community/presence/', friend_presence, name='friend_presence'),
    path('community/chat/<int:pair_id>/', friend_chat, name='friend_chat'),
    path('community/alerts/', chat_alerts, name='chat_alerts'),
    path('community/classes/', community, name='classrooms'),
    path('community/', community, name='community'),
    path('v1/models', views.unavailable_models, name='unavailable_models'),
    re_path(r'^favicon.ico$', RedirectView.as_view(url=r'static/favicon.ico')), 
    re_path(r'^health$', views.health, name='health'), #健康檢查
    re_path(r'^robots\.txt$', views.robots, name='robots'), #爬蟲管制
    re_path(r'^admin/', admin.site.urls),
    # The proclamation dashboard is the site's root page.  Keep the language
    # prefixed form below working through the i18n copy of this route.
    re_path(r'^$', views.ProclamationCenter.as_view(), name='Homepage'), #首頁
    re_path(r'^about/?$', views.About.as_view(), name='about'), #首頁/關於系統
    re_path(r'^1$', views.about1, name='about1'),
    re_path(r'^download_system_pdf$',
            views.downloadSystemPDF,
            name='Download_system_pdf'),

    re_path(r'^download_system_pdf111$',
            views.downloadSystemPDF111,
            name='Download_system_pdf111'),

    re_path(r'^download_system_pdf112$',
            views.downloadSystemPDF112,
            name='Download_system_pdf112'),
    
    re_path(r'^download_system_pdf113$',
            views.downloadSystemPDF113,
            name='Download_system_pdf113'),

    re_path(r'^download_OM_pdf$',
            views.downloadOperationManual,
            name='Download_OM_pdf'),
    re_path(r'^reg_online_list/?$', never_cache(permission_check(UserType.SystemManager)(
        views.RegOnlineList.as_view())), name='reg_online_list'),
    re_path(
        r'^about/',
        include([
            re_path(r'^project_history',
                    views.ProjectHistory.as_view(),
                name='project_history'),
            re_path(r'^SystemManager',
                    views.about_SystemManager,
                    name='about_SystemManager'),
            re_path(r'^TestManager',
                    views.about_TestManager,
                    name='about_TestManager'),
            re_path(r'^TBManager',
                    views.about_TBManager,
                    name='about_TBManager'),
            re_path(r'^TBOperator',
                    views.about_TBOperator,
                    name='about_TBOperator'),
            re_path(r'^Viewer', views.about_Viewer, name='about_Viewer'),
            re_path(r'^Testee', views.about_Testee, name='about_Testee'),
            re_path(r'^developer',
                    views.about_developer,
                    name='about_developer'),
        ])),
    
    # 系統使用手冊
    re_path(
        r'operation_manual/', 
        include([
            re_path(r'^System$', views.OM_System, name='OM_System'),
            re_path(r'^Report$', views.OM_Report, name='OM_Report'),
            re_path(r'^User$', views.OM_User, name='OM_User'),
            re_path(r'^Sidebar$', views.OM_Sidebar, name='OM_Sidebar'),
            re_path(r'^SystemManager$',
                    views.OM_SystemManager,
                    name='OM_SystemManager'),
            re_path(r'^TestManager$',
                    views.OM_TestManager,
                    name='OM_TestManager'),
            re_path(r'^TBManager$', views.OM_TBManager, name='OM_TBManager'),
            re_path(r'^TBOperator$', views.OM_TBOperator,
                    name='OM_TBOperator'),
            re_path(r'^Viewer$', views.OM_Viewer, name='OM_Viewer'),
            re_path(r'^Testee$', views.OM_Testee, name='OM_Testee'),
        ])),
    
    # 問題回報
    re_path(r'^report$', system.ReportCreate.as_view(), name='report'), 
    re_path(
        r'^report/',
        include([
            re_path(r'^(?P<question_id>[0-9]+)$',
                    testee.ReportQuestionView.as_view(),
                    name='report_question'),
            re_path(r'^list$', registration.ReportList.as_view(), name='report_list'),
            re_path(r'^(?P<report_id>[0-9]+)/detail$',
                    registration.ReportDetail.as_view(),
                    name='report_detail'),
            re_path(r'^(?P<report_id>[0-9]+)/view$',
                    system.ViewReportDetail.as_view(),
                    name='view_report_detail'),
            re_path(
                r'^list/(?P<responsibility>(SystemManager|TestManager|TBManager))',
                system.ResponsibleReportList.as_view(),
                name='responsible_report_list'),
            re_path(r'^reply/(?P<report_id>[0-9]+)$',
                    system.ReportReply.as_view(),
                    name='report_reply'),
            re_path(r'^(?P<report_id>[0-9]+)/done$',
                    system.report_done,
                    name='report_done'),
        ])),


    path('mail/compose/', proclamation.compose_mail, name='compose_mail'),
    path('mail/receipt/<str:reference>/', proclamation.mail_receipt, name='mail_receipt'),

    # 公告設定
    # ``/proclamation`` (including ``/<language>/proclamation``) is retained
    # as a compatibility URL and now points to the canonical root page.
    re_path(r'^proclamation$', RedirectView.as_view(url='/', permanent=False), name='proclamation_legacy'),
    re_path(
        r'^proclamation/',
        include([
        #     re_path(r'^create$',
        #             name='proclamation_create'),
            re_path(r'^create$',
                    proclamation.ProclamationCreateView.as_view(),
                    name='proclamation_create'),
            path('manage', proclamation.manage, name='proclamation_manage'),
            path('<int:proclamation_id>/publish', proclamation.publish, name='proclamation_publish'),
            path('<int:proclamation_id>/mail', proclamation.broadcast, name='proclamation_mail'),
            re_path(r'^(?P<proclamation_id>[0-9]+)/detail$',
                    proclamation.ProclamationDetailView.as_view(),
                    name='proclamation_detail'),
            re_path(r'^(?P<proclamation_id>[0-9]+)/delete$',
                    proclamation.delete,
                    name='proclamation_delete'),
            re_path(r'^(?P<proclamation_id>[0-9]+)/edit$',
                    proclamation.ProclamationCreateView.as_view(),
                    name='proclamation_edit'),
            re_path(r'^(?P<action>(read|delete))/toggle$',
                    proclamation.toggle,
                    name='proclamation_toggle'),
            re_path(r'^notification_center$',
                    proclamation.NotificationCenterView.as_view(),
                    name='notification_center'),
            re_path(r'^(?P<proclamation_id>[0-9]+)/notification_delete$',
                    proclamation.notification_delete,
                    name='notification_delete'),
        ])),
        # Email 設定頁面
    re_path(r'^email_setting$', views.EmailSettingView.as_view(), name='email_setting'),

    # 信件驗證
    re_path(r'^email_verification$', registration.verification, name='email_verification'),
    re_path(r'^email_verification_done/(?P<encode_email>[A-Za-z0-9_.-]+)$', registration.verify_done, name='verify_done'),

    # 驗證碼
    re_path(r'^captcha/', include('captcha.urls')),

    # 使用者帳號設定
    re_path(
        r'^accounts/', 
        include([
            re_path(r'^register/', registration.Register.as_view(), name='register'),  # ✅ 加這行
            re_path(r'^login/', registration.Login.as_view(), name='login'),
            path('renew-session', registration.renew_session, name='renew_session'),
            re_path(r'^mfa/verify$', registration.MfaVerify.as_view(), name='mfa_verify'),
            re_path(r'^logout/', registration.logout, name='logout'),
            re_path(r'^profile$', registration.Profile.as_view(), name='profile'),
            re_path(r'^edit$', registration.EditProfile.as_view(), name='profile_edit'),
            re_path(r'^security$', registration.MfaSecurity.as_view(), name='account_security'),
            re_path(r'^mfa/setup$', registration.MfaSetup.as_view(), name='mfa_setup'),
            re_path(r'^mfa/backup-codes$', registration.MfaBackupCodes.as_view(), name='mfa_backup_codes'),
            re_path(r'^mfa/disable$', registration.mfa_disable, name='mfa_disable'),
            re_path(
                r'^mfa/remembered-devices/(?P<device_id>[0-9]+)/remove$',
                registration.mfa_remove_remembered_device,
                name='mfa_remove_remembered_device',
            ),
            re_path(r'^password/change$',
                    registration.ChangePassword.as_view(),
                    name='password_change'),
            re_path(r'^password/forget$',
                    registration.forget_password,
                    name='password_forget'),
            re_path(
                r'^password/reset/(?P<encode_reg_id>[A-Za-z0-9_.-]+)$',
                registration.reset_password,
                name='password_reset'),
            re_path(r'^email$', registration.email, name='email'),
        ])),

    # 系統管理員部分
    re_path(
        r'^user/',
        include([
            re_path(r'^list$', system.UserList.as_view(), name='user_list'),
            re_path(r'^create$', system.UserCreate.as_view(), name='user_create'),
            re_path(r'^multiCreate$',
                    system.UserMultiCreate.as_view(),
                    name='user_multiCreate'),
            re_path(r'^edit/(?P<reg_id>[\w.@+-]+)$',
                    system.UserEdit.as_view(),
                    name='user_edit'),
            re_path(r'^delete/(?P<reg_id>[\w.@+-]+)$',
                    system.user_del,
                    name='user_del'),
            re_path(r'^unit_list/$', system.Unit.as_view(), name='unit_list'),
            re_path(
                r'^unit_list/',
                include([
                    re_path(r'^create$',
                            system.CreateUnit.as_view(),
                            name='unit_create'),
                    re_path(
                        r'^(?P<unit_kind>(squadron|department))/(?P<unit_name>[\w]+)$',
                        system.UnitMemberList.as_view(),
                        name='unit_member_list'),
                    # url(r'^check_unit_name$', system.check_unit_name, name='check_unit_name'),
                    re_path(
                        r'^(?P<unit_kind>(squadron|department))/(?P<unit_name>[\w]+)/edit$',
                        system.UnitEdit.as_view(),
                        name='unit_edit'),
                    re_path(
                        r'^(?P<unit_kind>(squadron|department))/(?P<unit_id>[0-9]+)/delete$',
                        system.UnitDelete.as_view(),
                        name='unit_delete'),
                    # 新增管理員密碼驗證 API
                    re_path(
                        r'^verify_admin_password$',  # POST 用於 AJAX 驗證密碼
                        system.VerifyAdminPassword.as_view(),
                        name='verify_admin_password'),

                ])),
            re_path(
                r'^report_category/',
                include([
                    re_path(r'^list$',
                            system.ReportCategoryList.as_view(),
                            name='report_category_list'),
                    re_path(r'^create$',
                            system.ReportCategoryCreate.as_view(),
                            name='report_category_create'),
                    re_path(r'^detail/(?P<category_id>[0-9]+)$',
                            system.ReportCategoryDetail.as_view(),
                            name='report_category_detail'),
                    re_path(r'^(?P<category_id>[0-9]+)/edit$',
                            system.ReportCategoryEdit.as_view(),
                            name='report_category_edit'),
                ])),
            re_path(r'^view_profile/?$', registration.Profile.as_view(), name='my_profile'),
            re_path(r'^view_profile/(?P<reg_id>[\w.@+-]+)$',
                    system.ViewProfile.as_view(),
                    name='view_profile'),
            re_path(r'^achievement$', system.AchievementList.as_view(),
                    name='achievement_list'),
            re_path(
                r'^achievement/',
                include([
                    re_path(r'^create$',
                            system.AchievementCreate.as_view(),
                            name='achievement_create'),

                ])),
        ])),

    # 考試管理員
    re_path(r'^exam$', exam.ExamListView.as_view(), name='exam_list'),
    re_path(
        r'^exam/',
        include([
            re_path(r'^create$', exam.ExamCreateView.as_view(), name='exam_create'),
            re_path(r'^(?P<exam_id>[0-9]+)/content$',
                    exam.ExamContentView.as_view(),
                    name='exam_content'),
            re_path(r'^(?P<exam_id>[0-9]+)/edit$',
                    exam.ExamEditView.as_view(),
                    name='exam_edit'),
            re_path(r'^(?P<exam_id>[0-9]+)/delete$',
                    exam.ExamDeleteView.as_view(),
                    name='exam_delete'),
            re_path(
                r'^testpaper/',
                include([
                    re_path(r'^list$',
                            exam.TestpaperListView.as_view(),
                            name='testpaper_list'),
                    re_path(r'^create$',
                            exam.TestpaperCreateView.as_view(),
                            name='testpaper_create'),
                    re_path(r'^(?P<testpaper_id>[0-9]+)/content$',
                            exam.TestpaperContentView.as_view(),
                            name='view_testpaper_content'),
                    re_path(r'^(?P<testpaper_id>[0-9]+)/valid$',
                            exam.testpaper_valid,
                            name='testpaper_valid'),
                    re_path(r'^(?P<testpaper_id>[0-9]+)/unvalid$',
                            exam.testpaper_unvalid,
                            name='testpaper_unvalid'),
                    re_path(r'^(?P<testpaper_id>[0-9]+)/edit$',
                            exam.TestpaperEditView.as_view(),
                            name='testpaper_edit'),
                    re_path(r'^(?P<testpaper_id>[0-9]+)/delete$',
                            exam.testpaper_delete,
                            name='testpaper_delete'),
                    re_path(
                        r'^(?P<testpaper_id>[0-9]+)/(?P<question_type>[0-9]+)/(?P<difficulty>[0-9]+)/auto_pick',
                        exam.auto_pick,
                        name='auto_pick'),
                    re_path(
                        r'^(?P<testpaper_id>[0-9]+)/(?P<question_type>[0-9]+)/manual_pick',
                        exam.ManualPickView.as_view(),
                        name='manual_pick'),
                    re_path(
                        r'^(?P<testpaper_id>[0-9]+)/(?P<question_type>[0-9]+)/reset_pick',
                        exam.reset_pick,
                        name='reset_pick'),
                ])),
            re_path(r'^testee_group$',
                    group.GroupList.as_view(),
                    name='testee_group_list'),
            re_path(
                r'^testee_group/',
                include([
                    re_path(r'^create$',
                        group.GroupCreate.as_view(),
                        name='testee_group_create'),
                    re_path(r'^(?P<group_id>[0-9]+)/edit$',
                            group.GroupEdit.as_view(),
                            name='testee_group_edit'),
                    re_path(r'^(?P<group_id>[0-9]+)/delete$',
                            group.group_delete,
                            name='testee_group_delete'),
                    re_path(r'^(?P<group_id>[0-9]+)/content$',
                            group.GroupContent.as_view(),
                            name='testee_group_member_list'),
                ])),
        ])),

    # 題庫管理員
    re_path(r'^question$',
            question.ManagerIndex.as_view(),
            name='tbmanager_question_list'),
    re_path(
        r'^question/',
        include([
            re_path(r'^review$', question.Review.as_view(), name='question_review'),
            re_path(r'^(?P<question_id>[0-9]+)/pass$',
                    question.question_pass,
                    name='question_pass'),
            re_path(r'^(?P<question_id>[0-9]+)/reject$',
                    question.QuestionReject.as_view(),
                    name='question_reject'),
            re_path(r'^(?P<question_id>[0-9]+)/edit$',
                    question.QuestionEdit.as_view(),
                    name='question_edit'),
        ])),

    # 題目操作員
    re_path(r'^operator$',
            question.OperatorIndex.as_view(),
            name='tboperator_question_list'),
    re_path(
        r'^operator/',
        include([
            re_path(r'^question_multiCreate',
                    question.QuestionMultiCreate.as_view(),
                    name="question_multiCreate"),
            re_path(r'^submit/(?P<question_id>[0-9]+)$',
                    question.question_submit,
                    name='question_submit'),
            re_path(r'^(?P<kind>(listening|reading))/question_create$',
                    question.QuestionCreate.as_view(),
                    name='question_create'),
            re_path(r'^(?P<question_id>[0-9]+)/edit$',
                    question.OperatorEdit.as_view(),
                    name='operator_edit'),
            re_path(r'^(?P<question_id>[0-9]+)/delete$',
                    question.question_delete,
                    name='question_delete'),
        ])),

    # 成績檢閱者
    re_path(r'^viewer$', viewer.IndexView.as_view(), name='exam_score_list'),
    #re_path(r'^viewer/export$', viewer.export_exam_list, name='export_exam_list'),
    re_path(
        r'^viewer/',
        include([
        # 匯出 Excel
            re_path(r'^export-excel$', viewer.export_exam_list, name='export_exam_list_excel'),

        # 匯出 PDF
            re_path(r'^export-pdf$', viewer.export_exam_list_pdf, name='export_exam_list_pdf'),

        # 成績明細
            re_path(r'^(?P<exam_id>[0-9]+)/detail$',
                    viewer.ExamScoreDetail.as_view(),
                    name='exam_score_detail'),

        # 查看考生
            re_path(
                r'^(?P<exam_id>[0-9]+)/detail/(?P<reg_id>[\w.@+-]+)/info$',
                viewer.ViewTesteeInfo.as_view(),
                name='view_testee_info'),
        ])),

    # 受測者部分
        re_path(r'^testee/(?P<exam_type>[1-4])', testee.ScoreList.as_view(),
#     re_path(r'^testee', testee.score_list,
            name='testee_score_list'),  # 受測者主頁（顯示自我成績）
    re_path(
        r'^testee/',
        include([
            re_path(
                r'^exam/',
                include([
                    re_path(r'^pending/(?P<exam_id>[0-9]+)$',
                            testee.pending,
                            name='pending'),
                    re_path(r'^list/(?P<exam_type>[1-4])',
                            testee.ExamListView.as_view(),
                            name='testee_exam_list'),
                    re_path(r'^favorite_question_list$',
                            testee.FavoriteQuestionListView.as_view(),
                            name='favorite_question_list'),
                    re_path(
                        r'^favorite_question_delete/(?P<question_id>[0-9]+)$',
                        testee.favorite_question_delete,
                        name='favorite_question_delete'),
                    re_path(r'^start_exam/(?P<exam_id>[0-9]+)$',
                            testee.StartExam.as_view(),
                            name='testee_start_exam'),
                    re_path(r'^start_practice/(?P<exam_id>[0-9]+)$',
                            testee.start_practice,
                            name='testee_start_practice'),
                    re_path(
                        r'^favorite_question/(?P<question_id>[0-9]+)/(?P<answersheet_id>[0-9]+)$',
                        testee.favorite_question,
                        name='favorite_question'),
                    re_path(
                        r'^answering/(?P<exam_id>[0-9]+)/(?P<answer_id>[0-9]+)$',
                        testee.AnsweringView.as_view(),
                        name='testee_answering'),
                    re_path(
                        r'^submit_answersheet/(?P<exam_id>[0-9]+)$',
                        testee.SubmitAnswersheet.as_view(),
                        name='submit_answersheet'),
                    re_path(r'^(?P<exam_id>[0-9]+)/settle$',
                            testee.Settle.as_view(),
                            name='testee_settle_exam'),
                ])),
            re_path(r'^answer_sheet/content/(?P<answersheet_id>[0-9]+)$',
                    testee.ViewAnswersheetContent.as_view(),
                    name='view_answersheet_content'),
            re_path(r'^leaderboard$',
                    testee.LeaderBoardView.as_view(),
                    name='leaderboard'),
            re_path(r'^achievement_list$',
                    testee.AchievementListView.as_view(),
                    name='testee_achievement_list'),

            re_path(r'^achievement/create/(?P<achievement_id>[0-9]+)/(?P<achievement_category>[0-9]+)$',
                    testee.accept_achievement,
                    name='accept_achievement'),
            re_path(
                r'^practice/',
                include([
                    re_path(r'^(?P<kind>(listening|reading))$',
                            testee.PracticeCreateView.as_view(),
                            name='testee_practice_create'),
                ])),
            re_path(r'^forum$',
                    testee.ForumView.as_view(),
                    name='forum'),
            re_path(r'^forum_question/(?P<question_id>[0-9]+)/(?P<answersheet_id>[0-9]+)$',
                    testee.forum_question,
                    name='forum_question'),
            re_path(r'^forum_question_add/(?P<question_id>[0-9]+)/(?P<answersheet_id>[0-9]+)$',
                    testee.forum_question_add,
                    name='forum_question_add'),
            re_path(r'^forum_comment_add/(?P<question_id>[0-9]+)$',
                    testee.forum_comment_add,
                    name='forum_comment_add'),
            re_path(r'^forum_comment_delete/(?P<forum_comment_id>[0-9]+)$',
                    testee.forum_comment_delete,
                    name='forum_comment_delete'),
            re_path(r'^answersheet_comment_delete/(?P<forum_comment_id>[0-9]+)/(?P<answersheet_id>[0-9]+)$',
                    testee.answersheet_comment_delete,
                    name='answersheet_comment_delete'),
            re_path(r'^word_library$',
                    testee.WorldLibrary.as_view(),
                    name='word_library'),
            re_path(r'^word_library_create$',
                    testee.WorldLibraryCreate.as_view(),
                    name='word_library_create'),
            path('word_library_del/<str:words>',
                    testee.word_library_del,
                    name='word_library_del'),
            path('word_library_edit/<str:words>/<str:translations>',
                    testee.WorldLibraryEdit.as_view(),
                    name='word_library_edit'),
        ])),
]

# Mirror every route under language prefixes (e.g. /zh/user/list, /en-us/user/list),
# matching the 115 edition which served both prefixed and unprefixed URLs.
#
# ``Homepage`` is intentionally excluded: the proclamation dashboard now has
# one canonical, language-neutral URL (``/``).  The language root remains
# available as a compatibility entry point and redirects to that language's
# About page, so it does not compete with the canonical homepage.
_i18n_urlpatterns = tuple(
    route for route in urlpatterns
    if getattr(route, 'namespace', None) != 'admin'
    and getattr(route, 'name', None) != 'Homepage'
)
urlpatterns += i18n_patterns(*_i18n_urlpatterns)
urlpatterns += i18n_patterns(
    re_path(
        r'^$',
        RedirectView.as_view(pattern_name='about', permanent=False),
        name='language_root_redirect',
    )
)

urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
