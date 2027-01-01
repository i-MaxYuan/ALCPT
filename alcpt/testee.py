from django.views.decorators.http import require_POST
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Prefetch
from . import attempts
from django.http import JsonResponse, Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
import random
from datetime import timedelta
from string import punctuation

from django.shortcuts import render, redirect
from django.core.exceptions import ObjectDoesNotExist
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage

from .models import Question, AnswerSheet, User, Exam, TestPaper, Answer, ReportCategory, Report, Achievement, UserAchievement, Forum, Word_library, ScoreRecord, ExamResult
from .decorators import permission_check
from .forms import ReportForm
from .definitions import UserType, QuestionType, ExamType
from .managerfuncs import practicemanager, testmanager
from .managerfuncs.questions import query_questions
from .score_stats import recent_scores, standing_summary
from django.utils.translation import gettext as _

import plotly.offline as pyo
import plotly.graph_objs as go

from django.db.models.signals import post_save
from django.dispatch import receiver, Signal
from .achievement.achievement import (
    EXAM_TYPE, achievement_create, new_user_achievement_create, old_user_achievement_update, update_progress,
)
from django.views.generic import View
from django.utils.decorators import method_decorator
from alcpt.views import OnlineUserStat

request_achievement_signal = Signal()

#統整user practices/all testees exam的結果
class IntegrateTestResults:

    # 更新 user 在某類型 (exam_type) 考試中合格次數
    def score_records(self, user, exam_type):
        # 如果沒有 ScoreRecord，會自動建立
        score_record, created = ScoreRecord.objects.get_or_create(
            user=user,
            exam_type=exam_type,
            defaults={'qualified_times': 0, 'unqualified_times': 0}
        )

        # 計算合格與不合格次數
        score_record.qualified_times = AnswerSheet.objects.filter(
            user=user,
            exam__exam_type=exam_type,
            score__gte=60
        ).count()

        score_record.unqualified_times = AnswerSheet.objects.filter(
            user=user,
            exam__exam_type=exam_type,
            score__lt=60
        ).count()

        score_record.save()


    # 記錄 Exam 成績與統計
    def exam_results(self, exam):
        roster = exam.testeeList.order_by('pk').values_list('pk', flat=True)
        ExamResult.objects.update_or_create(exam=exam, defaults=testmanager.exam_summary(exam, roster))


@receiver(post_save, sender=Achievement)
def achievement_create_receiver(sender, instance, **kwargs):
    achievement_create(instance)

@receiver(post_save, sender=User)
def new_user_achievement_create_receiver(sender, instance, created, **kwargs):
    if created:
        new_user_achievement_create(instance)
    else:
        old_user_achievement_update(instance)


@receiver(request_achievement_signal)
def post_achievement_receiver(sender, user, exam_type, **kwargs):
    update_progress(user, exam_type)


@permission_check(UserType.Testee)
@require_POST
@transaction.atomic
def accept_achievement(request, achievement_id, achievement_category):
    user = User.objects.select_for_update().get(pk=request.user.pk)
    achievement = get_object_or_404(
        Achievement, pk=achievement_id, category=achievement_category,
        category__in=EXAM_TYPE.keys(), level__lte=user.level,
    )
    UserAchievement.objects.get_or_create(user=user, achievement=achievement)
    update_progress(user.pk, EXAM_TYPE[achievement.category], achievement_id=achievement.pk)
    messages.success(request, '已更新成就進度。')
    return redirect('testee_achievement_list')


@method_decorator(permission_check(UserType.Testee), name='get')
class AchievementListView(View, OnlineUserStat):
    template_name = 'testee/achievement.html'

    def do_content_works(self, request):
        records = UserAchievement.objects.filter(user=request.user).select_related('achievement')
        available = Achievement.objects.filter(
            level__lte=request.user.level, category__in=EXAM_TYPE.keys(),
        ).exclude(userachievements__user=request.user)
        return dict(unreceived_achievements=available, received_achievements=records.filter(unlock=False),
                    completed_achievements=records.filter(unlock=True))


@method_decorator(permission_check(UserType.Testee), name='dispatch')
class LeaderBoardView(View,OnlineUserStat):
    
    template_name='testee/leaderboard.html'
    
    def do_content_works(self,request):
        now_time = timezone.now()
        # 等級排名
        user_level = User.objects.all().order_by('-level')
        # 模擬考排名
        exam = Exam.objects.all().filter(exam_type=1).order_by('-id')
        if exam:
            latest_exam = exam[0]
            leaderboard = AnswerSheet.objects.all().filter(exam_id=latest_exam.id).order_by("-score")
        else:
            latest_exam = None
            leaderboard = AnswerSheet.objects.none()
        return dict(now_time=now_time,
                    user_level=user_level,
                    exam=exam,
                    latest_exam=latest_exam,
                    leaderboard=leaderboard)


@method_decorator(permission_check(UserType.Testee),name='get')
class ExamListView(View,OnlineUserStat):
    
    template_name='testee/exam_list.html'
    
    def do_content_works(self,request,exam_type):
        examList = []
        now = timezone.now()
        
        if exam_type == '1':
            exams = Exam.objects.filter(is_public=True).filter(testeeList=request.user)
        else:
            exams = Exam.objects.filter(is_public=False).filter(created_by=request.user)
        
        states = {eid: (started, finished) for eid, started, finished in
                  AnswerSheet.objects.filter(user=request.user, exam__in=exams)
                  .values_list('exam_id', 'is_tested', 'is_finished')}
        for exam in exams:
            exam.local_start = timezone.localtime(exam.start_time) if exam.start_time else None
            exam.started_by_me, exam.finished_by_me = states.get(exam.pk, (False, False))
            examList.append(exam)
        
        context={'examList':examList,
                 'exam_type':exam_type,
                 'now':now}
        
        return context


@permission_check(UserType.Testee)
@require_POST
def pending(request, exam_id):
    exam = get_object_or_404(Exam, pk=exam_id, answersheet__user=request.user)
    if not exam.is_public and exam.created_by_id == request.user.pk and exam.finish_time and exam.finish_time > timezone.now():
        remaining = max(0, int((exam.finish_time - timezone.now()).total_seconds()))
        Exam.objects.filter(pk=exam.pk, finish_time=exam.finish_time).update(
            remaining_time=remaining, finish_time=None, is_started=False)
    return redirect('testee_exam_list', exam_type=exam.exam_type)

@method_decorator(permission_check(UserType.Testee),name='get')
@method_decorator(require_http_methods(["GET"]),name='get')
class ScoreList(View,OnlineUserStat):
    
    template_name = 'testee/score_list.html'
    
    def do_content_works(self, request, exam_type):
        kind = next((kind for kind in ExamType if kind.value[0] == int(exam_type)), None)
        if kind is None:
            raise Http404
        answer_sheets = list(testmanager.graded_sheets().filter(
            user=request.user, exam__exam_type=exam_type,
        ).select_related('exam').order_by('finish_time', 'pk'))
        recent = recent_scores(answer_sheets)
        scores = [score for _, score in recent]
        trace = go.Scatter(
            x=[timezone.localtime(end).strftime('%Y%m%d%R') for end, _ in recent],
            y=scores, text=scores, mode='lines+markers+text',
            marker={'color': '#FF5B00', 'symbol': 104, 'size': 20},
        )
        exam_fig = go.Figure(data=trace, layout=go.Layout(
            title=kind.value[1] + '成績分布圖(僅顯示近8次成績)',
            yaxis={'title': '分數', 'range': [0, 101]}, xaxis_title='結束時間',
            font=dict(size=10, color='Black'),
        ))
        exam_line_chart = pyo.plot(exam_fig, output_type='div', include_plotlyjs=False)

        layout = go.Layout({
            'title': kind.value[1] + '合格率分析',
            'annotations': [
                {
                'font': {'size': 20},
                'showarrow': False,
                'text': '合格率',
                },
            ]
        })

        qualified_times = sum(sheet.score >= 60 for sheet in answer_sheets)
        unqualified_times = len(answer_sheets) - qualified_times
        if qualified_times == 0 and unqualified_times == 0:
            qualify = ['No Data']
            values = [1]
            colors = ['#d3d3d3']
        else:
            qualify = ['Qualified', 'Unqualified']
            values = [qualified_times, unqualified_times]
            colors = ['#4CAF50', '#F44336']

        trace = go.Pie(labels=qualify,
               values=values,
               hole=.4,
               type='pie',
               marker=dict(colors=colors))

        data = [trace]
       
        fig = go.Figure(data=data, layout=layout)
        
        exam_pie_chart = pyo.plot(fig, output_type='div', include_plotlyjs=False)
        
        context = {'tests_score':kind.name,
                    'answer_sheets_exam':answer_sheets,
                    'exam_line_chart':exam_line_chart, 'exam_pie_chart':exam_pie_chart,}

        return context


@method_decorator(permission_check(UserType.Testee), name='dispatch')
class PracticeCreateView(View, OnlineUserStat):
    template_name = 'practice/select.html'
    question_numbers = ('10', '20', '30', '50', '100')

    def do_content_works(self, request, kind):
        section = ExamType.Listening if kind == 'listening' else ExamType.Reading
        return dict(kind=kind, question_numbers=self.question_numbers,
                    availability=practicemanager.availability(section),
                    random_mode=request.POST.get('practice_mode') == 'random',
                    selected_types=request.POST.getlist('question_type'))

    @transaction.atomic
    def post(self, request, kind):
        practice_type = ExamType.Listening if kind == 'listening' else ExamType.Reading
        mode = request.POST.get('practice_mode', 'custom')
        duration = request.POST.get('duration', '')
        number = request.POST.get('question_num')
        level = request.POST.get('question_level')
        selected = set(request.POST.getlist('question_type'))
        if (mode not in {'custom', 'random'} or number not in self.question_numbers
                or duration and (not duration.isdecimal() or len(duration) > 3 or not int(duration))):
            return HttpResponseBadRequest('請確認練習模式、題數及時間。')
        allowed = practicemanager.QUESTION_TYPES[practice_type]
        if mode == 'custom' and (not selected or not selected.issubset(allowed) or level not in {'10', '20', '30'}):
            return HttpResponseBadRequest('請確認練習題型及難度。')
        try:
            practice = practicemanager.create_practice(
                user=request.user, practice_type=practice_type, question_types=sorted(selected),
                question_num=int(number), random_mode=mode == 'random',
                difficulty=int(level) // 10 if mode == 'custom' else 0,
                remaining_time=int(duration) * 60 if duration else None)
        except ValueError as error:
            messages.error(request, str(error))
            return render(request, self.template_name, self.do_content_works(request, kind))
        messages.success(request, f'已建立練習：{practice}')
        return redirect('testee_exam_list', exam_type=practice_type.value[0])


def _forum_comments(prefix=''):
    return Prefetch(
        prefix + 'forum_set',
        queryset=Forum.objects.select_related('f_creator').order_by('pk'),
        to_attr='comments',
    )


@method_decorator(permission_check(UserType.Testee),name='get')
class ViewAnswersheetContent(View,OnlineUserStat):
    
    template_name='testee/answersheet_content.html'
    
    def do_content_works(self,request, answersheet_id):
        answersheet = get_object_or_404(AnswerSheet.objects.select_related("exam"), pk=answersheet_id, user=request.user,
                                        is_finished=True, is_tested=True, score__isnull=False)
        exam = answersheet.exam
        if exam.is_public and (not exam.finish_time or timezone.now() < exam.finish_time):
            messages.warning(request, '考試結束後才能查看答案卷。')
            return redirect('testee_score_list', exam_type=exam.exam_type)
        testee_count = rank = PR = exam_average_score = 0
        if exam.exam_type == ExamType.Exam.value[0]:
            participants = testmanager.graded_sheets().filter(
                exam=exam, user__in=exam.testeeList.all(),
            )
            testee_count, rank, PR, exam_average_score = standing_summary(answersheet, participants)

        favorites = Question.objects.filter(pk=OuterRef('question_id'), favorite=request.user)
        answers = answersheet.answer_set.select_related('question').annotate(
            is_favorite=Exists(favorites),
        ).prefetch_related(
            'question__choice_set',
            _forum_comments('question__'),
        ).order_by('pk')

        items = attempts.snapshot(answersheet)
        rows = []
        totals = {'Listening': 0, 'Reading': 0}
        correct = dict.fromkeys(totals, 0)
        for answer in answers:
            question = answer.question
            answer.display_options = attempts.options(items, answer, question, display=True)
            is_correct = (1 <= answer.selected <= len(answer.display_options)
                          and answer.display_options[answer.selected - 1].is_answer)
            section = 'Listening' if question.q_type in (1, 2) else 'Reading'
            totals[section] += 1
            correct[section] += is_correct
            rows.append((answer, is_correct, answer.is_favorite))

        context = dict(
            answersheet=answersheet, legacy_sheet=items is None, exam_average_score=exam_average_score, PR=PR,
            rank=rank, testee_count=testee_count, answers_correction_favorites=rows,
        )
        if rows:
            sections = [key for key, total in totals.items() if total]
            rates = [100 * correct[key] // totals[key] for key in sections]
            traces = [
                go.Bar(y=sections, x=values, name=label, orientation='h',
                       width=0.25 * len(sections), marker=dict(color=color, line=dict(width=1)))
                for values, label, color in (
                    (rates, '正確率', '#44E18F'),
                    ([100 - rate for rate in rates], '錯誤率', '#FA483C'),
                )
            ]
            fig = go.Figure(data=traces, layout=go.Layout(title='本次答題正確率', barmode='stack'))
            context['correction_bar_chart'] = pyo.plot(fig, output_type='div', include_plotlyjs=False)
        return context


@permission_check(UserType.Testee)
def favorite_question(request, question_id, answersheet_id):
    question = get_object_or_404(Question, pk=question_id)
    if question.favorite.filter(pk=request.user.pk).exists():
        question.favorite.remove(request.user)
        messages.warning(request, _('Question removed from favorites.'))
    else:
        question.favorite.add(request.user)
        messages.success(request, _('Question has added to your favorite!'))
    return redirect('view_answersheet_content', answersheet_id)

@permission_check(UserType.Testee)
def forum_question(request, question_id, answersheet_id):
    # question = Question.objects.all().filter(id=question_id)
    question = Question.objects.get(id=question_id)
    if question.in_forum:
        return redirect('forum')
    else:
        messages.success(request, ('Add the question to the forum'))
        return redirect('view_answersheet_content', answersheet_id)

@permission_check(UserType.Testee)
@require_http_methods(["POST"])
def forum_question_add(request, question_id, answersheet_id):
    if 'forum_comment' in request.POST and request.POST['forum_comment'] != "":
        forum_comment = Forum.objects.create(
            f_question = Question.objects.all().get(id = question_id),
            f_content = request.POST['forum_comment'],
            f_creator = request.user,
            data_time = timezone.now())
        if forum_comment.f_question.in_forum == 0:
            Question.objects.all().filter(id=question_id).update(in_forum=1)
        messages.success(request, ('Successfully add the question to the forum.'))
    else:
        messages.warning(request, ('Failure! This space cannot be left blank!'))
    return redirect('view_answersheet_content', answersheet_id)

@permission_check(UserType.Testee)
@require_http_methods(["POST"])
def forum_comment_add(request, question_id):
    if 'forum_comment' in request.POST and request.POST['forum_comment'] != "":
        Forum.objects.create(
            f_question = Question.objects.all().get(id = question_id),
            f_content = request.POST['forum_comment'],
            f_creator = request.user,
            data_time = timezone.now())
        messages.success(request, ('Successfully add the comment to the question.'))
    else:
        messages.warning(request, ('Failure! This space cannot be left blank!'))
    return redirect('forum')

def _delete_forum_comment(request, forum_comment_id, redirect_name, *redirect_args):
    forum_comment = Forum.objects.get(id=forum_comment_id)
    question_id = forum_comment.f_question.id
    forum_comment.delete()
    messages.warning(request, 'The comment has removed from the forum...')
    if not Forum.objects.filter(f_question=question_id).exists():
        Question.objects.filter(id=question_id).update(in_forum=0)
    return redirect(redirect_name, *redirect_args)


@permission_check(UserType.Testee)
def forum_comment_delete(request, forum_comment_id):
    return _delete_forum_comment(request, forum_comment_id, 'forum')

@permission_check(UserType.Testee)
def answersheet_comment_delete(request, forum_comment_id, answersheet_id):
    return _delete_forum_comment(
        request, forum_comment_id, 'view_answersheet_content', answersheet_id
    )

@method_decorator(permission_check(UserType.Testee),name='get')
class ForumView(View,OnlineUserStat):
    
    template_name='testee/forum.html'
    
    def do_content_works(self,request):
        questions = Question.objects.filter(in_forum=True).prefetch_related(
            'choice_set', _forum_comments(),
        )
        return {'forum_questions_search': questions}


@method_decorator(permission_check(UserType.Testee),name='get')
class FavoriteQuestionListView(View,OnlineUserStat):
    
    template_name='testee/favorite_question_list.html'
    
    def do_content_works(self,request):
        favorite_questions_search = Question.objects.all().filter(favorite=request.user)
        question_types = [_ for _ in QuestionType]

        difficulty_choices =[(1, _('Easy')),
                             (2, _('Medium')),
                             (3, _('Hard'))]

        keywords = {'question_content': request.GET.get('question_content')}

        for keyword in ['question_type', 'difficulty']:
            try:
                keywords[keyword] = int(request.GET.get(keyword))
            except (KeyError, TypeError, ValueError):
                keywords[keyword] = None

        if keywords['question_content'] and any(char in punctuation for char in keywords['question_content']):
            keywords['question_content'] = None
            messages.warning(request, _('The search text cannot contain special characters.'))

        query_content, favorite_questions_search = query_questions(
            favorite_questions_search.order_by('pk'), **keywords,
        )
        page = request.GET.get('page', 1)
        paginator = Paginator(favorite_questions_search, 10)  # the second parameter is used to display how many items. Now is display 10

        try:
            questionList = paginator.page(page)
        except PageNotAnInteger:
            questionList = paginator.page(1)
        except EmptyPage:
            questionList = paginator.page(paginator.num_pages)

        return dict(question_types=question_types,
                    difficulty_choices=difficulty_choices,
                    favorite_questions_search=favorite_questions_search,
                    query_content=query_content,
                    questionList=questionList,
                    keywords=keywords)
        
        
@permission_check(UserType.Testee)
def favorite_question_delete(request, question_id):
    question = get_object_or_404(Question, pk=question_id)
    if question.favorite.filter(pk=request.user.pk).exists():
        question.favorite.remove(request.user)
        messages.warning(request, _('Question removed from favorites.'))
    return redirect('favorite_question_list')


def _eligible_exam(user, exam_id, lock=False):
    exams = Exam.objects.select_for_update() if lock else Exam.objects
    exam = get_object_or_404(exams, pk=exam_id)
    if exam.is_public:
        if not exam.testeeList.filter(pk=user.pk).exists() or not exam.start_time or not exam.finish_time:
            raise Http404
    elif exam.created_by_id != user.pk or exam.exam_type == 1:
        raise Http404
    return exam


def remaining_ms(exam):
    if not exam.finish_time:
        return None
    return max(0, int((exam.finish_time - timezone.now()).total_seconds() * 1000))


def _open(exam):
    now = timezone.now()
    return (exam.is_started and (not exam.start_time or exam.start_time <= now)
            and (not exam.finish_time or now < exam.finish_time))


def grade_locked(exam, sheet, user):
    """Caller holds exam then sheet locks in an atomic transaction."""
    User.objects.select_for_update().get(pk=user.pk)
    score = testmanager.calculate_score(exam.pk, sheet)
    stats = IntegrateTestResults()
    stats.score_records(user, exam.exam_type)
    if exam.is_public:
        stats.exam_results(exam)
    request_achievement_signal.send(sender='AnswerSheet', user=user.pk,
                                    score=score, exam_type=exam.exam_type)


def _finish(request, exam, sheet):
    if not sheet.is_finished:
        if not sheet.is_tested or not sheet.answer_set.exists():
            return HttpResponseBadRequest('尚未開始作答或試卷沒有題目。')
        grade_locked(exam, sheet, request.user)
        messages.success(request, '已完成交卷。')
    return redirect('testee_score_list', exam_type=exam.exam_type)


@permission_check(UserType.Testee)
@require_http_methods(['POST'])
@transaction.atomic
def start_practice(request, exam_id):
    exam = _eligible_exam(request.user, exam_id, True)
    if exam.is_public:
        raise Http404
    return _start(request, exam)


@method_decorator(permission_check(UserType.Testee), name='dispatch')
class StartExam(View):
    @transaction.atomic
    def post(self, request, exam_id):
        exam = _eligible_exam(request.user, exam_id, True)
        if not exam.is_public:
            raise Http404
        return _start(request, exam)


def _start(request, exam):
    now = timezone.now()
    if exam.start_time and now < exam.start_time:
        messages.warning(request, '考試尚未開始。')
        return redirect('testee_exam_list', exam_type=exam.exam_type)
    sheets = AnswerSheet.objects.select_for_update().filter(exam=exam, user=request.user)
    if not exam.is_public and not sheets.exists():
        questions = list(exam.testpaper.question_list.all()) if exam.testpaper_id else []
        if not questions:
            return HttpResponseBadRequest('試卷沒有題目。')
        random.shuffle(questions)
        sheet = AnswerSheet.objects.create(exam=exam, user=request.user)
        Answer.objects.bulk_create([Answer(answer_sheet=sheet, question=q) for q in questions])
    else:
        sheet = get_object_or_404(sheets)
    if sheet.is_finished:
        return redirect('testee_score_list', exam_type=exam.exam_type)
    if exam.finish_time and now >= exam.finish_time:
        if sheet.is_tested:
            return _finish(request, exam, sheet)
        messages.warning(request, '考試已截止。')
        return redirect('testee_exam_list', exam_type=exam.exam_type)
    first = sheet.answer_set.first()
    if not first or not exam.testpaper_id:
        return HttpResponseBadRequest('試卷沒有題目。')
    if not exam.is_public and exam.remaining_time is not None and not exam.finish_time:
        exam.modified_time = now
        exam.finish_time = now + timedelta(seconds=exam.remaining_time)
    exam.is_started = True
    exam.save()
    TestPaper.objects.filter(pk=exam.testpaper_id).update(is_used=True)
    if not sheet.is_tested:
        attempts.capture(sheet)
    sheet.is_tested = True
    sheet.save(update_fields=['is_tested'])
    return redirect('testee_answering', exam_id=exam.pk, answer_id=first.pk)


@method_decorator(permission_check(UserType.Testee), name='dispatch')
@method_decorator(never_cache, name='dispatch')
class AnsweringView(View, OnlineUserStat):
    template_name = 'testee/answering.html'

    def do_content_works(self, request, exam_id, answer_id):
        exam = _eligible_exam(request.user, exam_id)
        sheet = get_object_or_404(AnswerSheet, exam=exam, user=request.user)
        if sheet.is_finished:
            messages.warning(request, '已交卷，不可返回。')
            return redirect('testee_score_list', exam_type=exam.exam_type)
        if not sheet.is_tested:
            raise Http404
        if request.GET.get('clock') == '1':
            return JsonResponse({'remaining': remaining_ms(exam)})
        if not _open(exam):
            return redirect('testee_exam_list', exam_type=exam.exam_type)
        answer = get_object_or_404(sheet.answer_set, pk=answer_id)
        choices = attempts.options(attempts.snapshot(sheet), answer, answer.question, display=True)
        return dict(exam=exam, answer=answer, selected_answer=answer, answer_sheet=sheet,
                    display_options=choices, remaining_ms=remaining_ms(exam),
                    answers=sheet.answer_set.order_by('pk'), answer_count=sheet.answer_set.filter(selected=-1).count(),
                    deadline=exam.finish_time.isoformat() if exam.finish_time else '')

    @transaction.atomic
    def post(self, request, exam_id, answer_id):
        # Final answers must serialize with the separate submit/settle endpoints.
        finish_after = request.POST.get('finish_after') == '1'
        exam = _eligible_exam(request.user, exam_id, lock=finish_after)
        sheet = get_object_or_404(AnswerSheet.objects.select_for_update(), exam=exam, user=request.user)
        if sheet.is_finished:
            messages.warning(request, '已交卷，不可返回。')
            return redirect('testee_score_list', exam_type=exam.exam_type)
        if not sheet.is_tested:
            return HttpResponseBadRequest('尚未開始作答。')
        if not exam.is_public:
            exam.refresh_from_db(fields=['is_started', 'finish_time'])
        answer = get_object_or_404(sheet.answer_set, pk=answer_id)
        selected = request.POST.get('answer_' + str(answer_id))
        choices = attempts.options(attempts.snapshot(sheet), answer, answer.question)
        if selected not in {str(i+1) for i in range(len(choices))}:
            return HttpResponseBadRequest('選項無效。')
        if not _open(exam):
            return HttpResponseBadRequest('目前不在作答時間內。')
        autosave = request.POST.get('autosave') == '1'
        expected = request.POST.get('expected')
        if (autosave or expected is not None) and str(answer.selected) not in (expected, selected):
            if autosave:
                return JsonResponse({'conflict': True}, status=409)
            messages.warning(request, '答案已在其他頁變更，請確認後重試。')
            return redirect('testee_answering', exam_id=exam.pk, answer_id=answer.pk)
        if autosave:
            answer.selected = int(selected)
            answer.save(update_fields=['selected'])
            return JsonResponse({'saved': answer.selected, 'remaining': remaining_ms(exam)})
        target = request.POST.get('next_answer_id')
        following = None
        if target:
            if not (target.isascii() and target.isdigit() and len(target) <= 18):
                return HttpResponseBadRequest('題號無效。')
            following = get_object_or_404(sheet.answer_set, pk=target)
        answer.selected = int(selected)
        answer.save(update_fields=['selected'])
        if finish_after:
            return _finish(request, exam, sheet)
        if following is None:
            following = sheet.answer_set.filter(selected=-1).first() or answer
        return redirect('testee_answering', exam_id=exam.pk, answer_id=following.pk)


@method_decorator(permission_check(UserType.Testee), name='dispatch')
class SubmitAnswersheet(View):
    @transaction.atomic
    def post(self, request, exam_id):
        exam = _eligible_exam(request.user, exam_id, True)
        sheet = get_object_or_404(AnswerSheet.objects.select_for_update(), exam=exam, user=request.user)
        if exam.start_time and timezone.now() < exam.start_time:
            raise Http404
        # Late submissions only settle choices already stored before the deadline.
        return _finish(request, exam, sheet)


class Settle(SubmitAnswersheet):
    pass


@method_decorator(permission_check(UserType.Testee), name='dispatch')
class ReportQuestionView(View,OnlineUserStat):
    
    template_name='testee/report_question.html'
    
    def do_content_works(self, request, question_id):
        question = get_object_or_404(Question, pk=question_id)
        if question.state == 4:
            messages.warning(request, '此題已回報，正在處理中。')
            return redirect('testee_score_list', exam_type=1)
        return dict(categories=ReportCategory.objects.all(), reported_question=question)

    @transaction.atomic
    def post(self, request, question_id):
        question = get_object_or_404(Question.objects.select_for_update(), pk=question_id)
        if question.state == 4:
            messages.warning(request, '此題已回報，正在處理中。')
            return redirect('testee_score_list', exam_type=1)
        form = ReportForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {
                'categories': ReportCategory.objects.all(), 'reported_question': question, 'form': form,
            }, status=400)
        Report.objects.create(question=question, created_by=request.user,
                              staff_notification=True, state=1, **form.cleaned_data)
        question.state = 4
        question.save(update_fields=['state'])
        messages.success(request, 'Thanks for your report, we will review this question as soon as possible.')
        return redirect('testee_score_list', exam_type=1)


@method_decorator(permission_check(UserType.Testee, UserType.SystemManager), name='dispatch')
class WorldLibrary(View,OnlineUserStat):
    
    template_name='testee/word_library.html'
    
    def do_content_works(self,request):
        word_list = Word_library.objects.all()
        return dict(word_list=word_list)

@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
class WorldLibraryCreate(View,OnlineUserStat):
    
    template_name='testee/word_library_create.html'
    
    def do_content_works(self,request):
        return {}

    def post(self, request):
        return _save_word(request, Word_library())


@permission_check(UserType.SystemManager)
@require_POST
def word_library_del(request,words):
    try:
        word = Word_library.objects.get(words=words)       
        word.delete()
        messages.success(request, _('Word deleted.'))
        return redirect('word_library')
    except ObjectDoesNotExist:
        messages.error(request, _('Word not found.'))
        return redirect('word_library')

@method_decorator(permission_check(UserType.SystemManager), name='dispatch')
class WorldLibraryEdit(View,OnlineUserStat):
    
    template_name='testee/word_library_edit.html'
    
    def do_content_works(self,request,words,translations):
        word = Word_library.objects.filter(words=words).first()
        if not word:
            messages.error(request, _('Word not found.'))
            return redirect('word_library')
        return dict(word=word)

    def post(self, request, words, translations):
        return _save_word(request, get_object_or_404(Word_library, words=words))


def _save_word(request, word):
    word.words = request.POST.get('word_english', '').strip()
    word.translations = request.POST.get('word_chinese', '').strip()
    if not word.words or not word.translations or max(len(word.words), len(word.translations)) > 255:
        messages.error(request, _('Enter both the word and its translation, up to 255 characters each.'))
        return redirect('word_library')
    creating = word.pk is None
    try:
        with transaction.atomic():
            word.save()
    except IntegrityError:
        if not Word_library.objects.filter(words=word.words).exclude(pk=word.pk).exists():
            raise
        messages.error(request, _('This word already exists.'))
        return redirect('word_library')
    messages.success(request, _('Word added.') if creating else _('Word updated successfully.'))
    return redirect('word_library')
