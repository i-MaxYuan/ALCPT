from django.shortcuts import get_object_or_404
from django.http import HttpResponseBadRequest
from django.views.decorators.http import require_POST
from django.db.models import F, Q
from django.db import transaction
from datetime import datetime, timedelta
import random

from django.shortcuts import redirect

from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist
from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage
from django.db import IntegrityError
from django.utils import timezone

from alcpt.managerfuncs import testmanager
from alcpt.decorators import permission_check
from alcpt.proclamation import notify
from alcpt.definitions import UserType, QuestionType, QuestionTypeCounts, ExamType
from alcpt.models import Exam, TestPaper, Group, Question, AnswerSheet, Answer, ExamResult
from django.views.generic import View
from alcpt.views import OnlineUserStat
from django.utils.decorators import method_decorator

def _exam_options(start=None):
    today = timezone.localdate()
    dates = {today + timedelta(days=day) for day in range(21)}
    minutes = set(range(0, 60, 5))
    if start:
        dates.add(start.date())
        minutes.add(start.minute)
    return {
        'testpapers': TestPaper.objects.filter(is_testpaper=True, valid=True),
        'groups': Group.objects.all(),
        'dateList': [date.isoformat() for date in sorted(dates)],
        'hourList': range(24),
        'minuteList': sorted(minutes),
    }


def exam_schedule(data):
    date, hour, minute = (data.get('start_time_' + key, '') for key in ('date', 'hour', 'minute'))
    start = timezone.make_aware(datetime.strptime(f'{date} {hour}:{minute}', '%Y-%m-%d %H:%M'))
    duration = data.get('duration', '')
    if not duration.isdecimal() or not 1 <= int(duration) <= 32767 or start <= timezone.now():
        raise ValueError
    return start, duration, start + timedelta(minutes=int(duration))


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class ExamListView(View,OnlineUserStat):
    
    template_name='exam/exam_list.html'
    
    def do_content_works(self,request):
        now = timezone.now()
        exams = Exam.objects.filter(is_public=True)
        page = request.GET.get('page', 1)
        paginator = Paginator(exams, 10)
        try:
            examList = paginator.page(page)
        except PageNotAnInteger:
            examList = paginator.page(1)
        except EmptyPage:
            examList = paginator.page(paginator.num_pages)
        return dict(exams=exams,
                    examList=examList,
                    paginator=paginator,
                    now=now)


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class ExamCreateView(View,OnlineUserStat):

    template_name='exam/exam_create.html'

    def do_content_works(self, request):
        return _exam_options()

    @transaction.atomic
    def post(self,request):
        try:
            started_time, duration, finish_time = exam_schedule(request.POST)
        except ValueError:
            return HttpResponseBadRequest('請確認開始時間及作答分鐘數。')
        start_time = timezone.localtime(started_time).strftime('%Y-%m-%d %H:%M')
        testpaper = get_object_or_404(TestPaper.objects.select_for_update(),
                                      pk=request.POST.get('selected_testpaper'), valid=True, is_testpaper=True)
        selected_group = get_object_or_404(Group, pk=request.POST.get('selected_group'))
        questions = list(testpaper.question_list.all())
        members = list(selected_group.member.all())
        if not members or not questions or testpaper.question_list.ready_for_use().count() != len(questions):
            return HttpResponseBadRequest('請確認受測群組及試卷內容。')
        exam_name = request.POST.get('exam_name', '').strip()
        if not exam_name or len(exam_name) > 100:
            return HttpResponseBadRequest('請輸入 1 到 100 字的考試名稱。')
        try:
            with transaction.atomic():
                exam = Exam.objects.create(
                    name=exam_name, exam_type=ExamType.Exam.value[0], start_time=started_time,
                    duration=duration, finish_time=finish_time, testpaper=testpaper,
                    is_public=True, created_by=request.user,
                )
        except IntegrityError:
            if not Exam.objects.filter(name=exam_name).exists():
                raise
            messages.error(request, "Failed created, exam name had been used.")
            return redirect('exam_create')
        testpaper.is_used = True
        testpaper.save(update_fields=["is_used"])
        exam.testeeList.set(members)
        for testee in members:
            sheet = AnswerSheet.objects.create(exam=exam, user=testee)
            random.shuffle(questions)
            Answer.objects.bulk_create([Answer(answer_sheet=sheet, question=q) for q in questions])
        proclamation_content = "Start Time: " + start_time + "\n" + \
                               "Duration: " + duration + " minutes.\n"
        notify(title=exam.name,
               text=proclamation_content,
               is_read=False,
               is_public=False,
               announcer=request.user,
               exam_id=exam.id,
               report_id=0,
               users=list(exam.testeeList.all()))

        ExamResult.objects.create(exam=exam, testee_num=len(members), not_tested_num=len(members))

        messages.success(request, "Successfully created a new exam.")
        return redirect('exam_list')


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class ExamContentView(View,OnlineUserStat):
    
    template_name='exam/exam_content.html'
    
    def do_content_works(self,request,exam_id):
        try:
            exam = Exam.objects.get(id=exam_id)
        except ObjectDoesNotExist:
            messages.error(request, "Exam does not exist.")
        return dict(exam=exam)

@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class ExamEditView(View, OnlineUserStat):
    
    template_name = 'exam/exam_edit.html'

    def do_content_works(self, request, exam_id):
        exam = get_object_or_404(Exam, pk=exam_id, is_public=True)
        if not exam.start_time:
            messages.error(request, '此考試未設定開始時間。')
            return redirect('exam_list')
        start = timezone.localtime(exam.start_time)
        return dict(_exam_options(start), exam=exam, original_date=start.date().isoformat(),
                    original_hour=start.hour, original_minute=start.minute)

    @transaction.atomic
    def post(self, request, exam_id):
        try:
            exam = Exam.objects.select_for_update().get(pk=exam_id, is_public=True)
            if exam.is_started or not exam.start_time or timezone.now() >= exam.start_time or exam.answersheet_set.filter(is_tested=True).exists():
                messages.error(request, '已開始的考試無法修改。')
                return redirect('exam_list')
            exam_name = request.POST.get('exam_name', '').strip()
            if not exam_name or len(exam_name) > 100:
                return HttpResponseBadRequest('請輸入 1 到 100 字的考試名稱。')
            if Exam.objects.filter(name=exam_name).exclude(pk=exam.pk).exists():
                messages.error(request, '考試名稱已使用。')
                return redirect('exam_edit', exam_id=exam.pk)
            try:
                started_time, duration, finish_time = exam_schedule(request.POST)
            except ValueError:
                return HttpResponseBadRequest('請確認開始時間及作答分鐘數。')
            testpaper = TestPaper.objects.select_for_update().get(pk=request.POST.get('selected_testpaper'), valid=True, is_testpaper=True)
            questions = list(testpaper.question_list.all())
            if not questions or testpaper.question_list.ready_for_use().count() != len(questions):
                return HttpResponseBadRequest('試題未通過審核或正解設定不完整。')
            group_id = request.POST.get('selected_group')
            if group_id or exam.testpaper_id != testpaper.pk:
                users = list(Group.objects.get(pk=group_id).member.all() if group_id else exam.testeeList.all())
                if not users or exam.answersheet_set.filter(Q(is_finished=True) | Q(score__isnull=False)).exists():
                    messages.error(request, '請確認受測名單、試題及交卷狀態。')
                    return redirect('exam_list')
                exam.answersheet_set.all().delete()
                exam.testeeList.set(users)
                for user in users:
                    sheet = AnswerSheet.objects.create(exam=exam, user=user)
                    random.shuffle(questions)
                    Answer.objects.bulk_create([Answer(answer_sheet=sheet, question=q) for q in questions])
                ExamResult.objects.filter(exam=exam).update(testee_num=len(users), not_tested_num=len(users))
            TestPaper.objects.filter(pk=testpaper.pk).update(is_used=True)

            exam.name = exam_name
            exam.start_time = started_time
            exam.duration = duration
            exam.finish_time = finish_time
            exam.testpaper = testpaper
            try:
                exam.save()
            except IntegrityError:
                transaction.set_rollback(True)
                messages.error(request, '考試資料有衝突，請重新確認考試名稱。')
                return redirect('exam_edit', exam_id=exam.pk)

            notify(title=exam.name, text=f"Start Time: {timezone.localtime(started_time):%Y-%m-%d %H:%M}\nDuration: {duration} minutes.",
                   is_read=False, is_public=False, announcer=request.user, exam_id=exam.pk,
                   report_id=0, users=exam.testeeList.all())
            messages.success(request, '考試已更新。')
            return redirect('exam_list')
        except ObjectDoesNotExist:
            messages.error(request, "Exam does not exist, exam id - {}".format(exam_id))
            return redirect('exam_list')


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class ExamDeleteView(View):
    @transaction.atomic
    def post(self, request, exam_id):
        try:
            exam = Exam.objects.select_for_update().get(pk=exam_id, is_public=True)
            recorded = exam.answersheet_set.filter(Q(is_tested=True) | Q(is_finished=True) | Q(score__isnull=False))
            if exam.is_started or not exam.start_time or timezone.now() >= exam.start_time or recorded.exists():
                messages.error(request, '已開始或已有作答紀錄的考試無法刪除。')
                return redirect('exam_list')
            else:
                ExamResult.objects.filter(exam=exam, tested=0).delete()
                if ExamResult.objects.filter(exam=exam).exists():
                    messages.error(request, "已有成績，無法刪除考試。")
                    return redirect("exam_list")
                exam.delete()
                messages.success(request, "Successfully deleted.")
                return redirect('exam_list')

        except ObjectDoesNotExist:
            messages.error(request, "Exam does not exist.")
            return redirect('exam_list')


@method_decorator(permission_check(UserType.TestManager),name='dispatch')


class TestpaperListView(View,OnlineUserStat):
    
    template_name='exam/testpaper_list.html'
    
    def do_content_works(self,request):
        testpaper_name = request.GET.get('testpaper_name')
        if testpaper_name:
            testpapers = TestPaper.objects.filter(is_testpaper=True).filter(name__contains=testpaper_name).order_by("-created_time")
        else:
            testpapers = TestPaper.objects.filter(is_testpaper=True).order_by("-created_time")

        page = request.GET.get('page', 1)
        paginator = Paginator(testpapers, 10)  # the second parameter is used to display how many items. Now is display 10

        try:
            testpaperList = paginator.page(page)
        except PageNotAnInteger:
            testpaperList = paginator.page(1)
        except EmptyPage:
            testpaperList = paginator.page(paginator.num_pages)
            

        return dict(testpapers=testpapers,
                    testpaperList=testpaperList,
                    paginator=paginator)


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class TestpaperContentView(View,OnlineUserStat):
    
    template_name='exam/testpaper_content.html'
    
    def do_content_works(self,request,testpaper_id):
        try:
            testpaper = TestPaper.objects.get(id=testpaper_id)
        except ObjectDoesNotExist:
            messages.error(request, 'Test paper does not exist.')
            return redirect('testpaper_list')

        questions = testpaper.question_list.all().order_by('q_type')
        return dict(questions=questions)


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class TestpaperCreateView(View,OnlineUserStat):
    
    template_name='exam/testpaper_create.html'
    
    def do_content_works(self, request):
        return {}

    def post(self, request):
        name = request.POST.get('testpaper_name', '').strip()
        if not name or len(name) > 100:
            return HttpResponseBadRequest('請輸入 1 到 100 字的試卷名稱。')
        try:
            with transaction.atomic():
                testpaper = testmanager.create_testpaper(name=name, created_by=request.user, is_testpaper=1)
        except IntegrityError:
            if not TestPaper.objects.filter(name=name).exists():
                raise
            messages.error(request, "This name had existed.")
            return redirect('testpaper_create')
        messages.success(request, 'Successfully created test paper.')
        return redirect('testpaper_edit', testpaper_id=testpaper.id)


def _count_paper_questions(paper, active):
    # Each active paper contributes once. Withdrawing an unused paper reverses that contribution.
    # Read IDs from the join table so MySQL does not select from the table it updates.
    ids = paper.question_list.through.objects.filter(testpaper_id=paper.pk).values('question_id')
    questions = Question.objects.filter(pk__in=ids)
    if active:
        questions.update(issued_freq=F('issued_freq') + 1)
    else:
        questions.filter(issued_freq__gt=0).update(issued_freq=F('issued_freq') - 1)


@transaction.atomic
def _set_testpaper_validity(request, testpaper_id, valid, *, name=None):
    testpaper = get_object_or_404(
        TestPaper.objects.select_for_update(), pk=testpaper_id, is_testpaper=True,
    )
    if testpaper.is_used:
        messages.warning(request, '已使用的試卷無法再修改。')
        return redirect('testpaper_list')
    if valid and (not testmanager.quantity_confirmation(testpaper)
                  or testpaper.question_list.ready_for_use().count() != sum(QuestionTypeCounts.Exam.value[0])):
        messages.warning(request, '請確認各題型題數、審核狀態及每題的唯一正解。')
        return redirect('testpaper_list')
    changed = testpaper.valid != valid
    if name is not None:
        testpaper.name = name
    testpaper.valid = valid
    testpaper.save(update_fields=['name', 'valid', 'update_time'])
    if changed:
        _count_paper_questions(testpaper, valid)
    messages.success(request, f"Successfully {'valid' if valid else 'unvalid'} test paper.")
    return redirect('testpaper_list')


@permission_check(UserType.TestManager)
@require_POST
def testpaper_valid(request, testpaper_id):
    return _set_testpaper_validity(request, testpaper_id, True)


@permission_check(UserType.TestManager)
@require_POST
def testpaper_unvalid(request, testpaper_id):
    return _set_testpaper_validity(request, testpaper_id, False)

@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class TestpaperEditView(View,OnlineUserStat):
    
    template_name='exam/testpaper_edit.html'
    
    def do_content_works(self,request,testpaper_id):
        try:
            testpaper = TestPaper.objects.get(id=testpaper_id)


            question_types = list(QuestionType.__members__.values())  # 5 types of question in definition
            question_type_counts = list(QuestionTypeCounts.Exam.value[0])  # Each type has been defined its question amount

            all_selected_questions = testpaper.question_list.all()  # Had been selected questions in this test paper.
            selected_question_type_nums = [len(all_selected_questions.filter(q_type=1)),
                                           # The number that had been selected for each type.
                                           len(all_selected_questions.filter(q_type=2)),
                                           len(all_selected_questions.filter(q_type=3)),
                                           len(all_selected_questions.filter(q_type=4)),
                                           len(all_selected_questions.filter(q_type=5))]

            testpaper_data = zip(question_types, question_type_counts, selected_question_type_nums)
            return dict(testpaper=testpaper,testpaper_data=testpaper_data)
        except ObjectDoesNotExist:
            messages.error(request, 'Test paper does not exist.')
            return redirect('testpaper_list')
        
    def post(self, request, testpaper_id):
        name = request.POST.get('testpaper_name', '').strip()
        if not name or len(name) > TestPaper._meta.get_field('name').max_length:
            return HttpResponseBadRequest('請輸入有效的試卷名稱。')
        try:
            return _set_testpaper_validity(request, testpaper_id, True, name=name)
        except IntegrityError:
            if not TestPaper.objects.filter(name=name).exclude(pk=testpaper_id).exists():
                raise
            messages.warning(request, "This name has existed.")
            return redirect('testpaper_list')
        

@permission_check(UserType.TestManager)
@require_POST
@transaction.atomic
def testpaper_delete(request, testpaper_id):
    try:
        testpaper = TestPaper.objects.select_for_update().get(pk=testpaper_id, is_testpaper=True)
        if testpaper.is_used or testpaper.exam_set.exists():
            messages.warning(request, 'This test paper already used, cannot delete.')
        else:
            if testpaper.valid:
                _count_paper_questions(testpaper, False)
            messages.success(request, 'Successfully deleted test paper.')
            testpaper.delete()
        return redirect('testpaper_list')

    except ObjectDoesNotExist:
        messages.error(request, 'Test paper does not exist.')
        return redirect('testpaper_list')


@method_decorator(permission_check(UserType.TestManager),name='dispatch')
class ManualPickView(View,OnlineUserStat):
    
    template_name='exam/manual_pick.html'
    
    def do_content_works(self,request,testpaper_id,question_type):
        try:
            testpaper = TestPaper.objects.get(id=testpaper_id)
            for q_type in QuestionType.__members__.values():
                if q_type.value[0] == int(question_type):
                    question_type = q_type
                    break

            all_questions = Question.objects.ready_for_use().filter(q_type=question_type.value[0]).order_by('id')
            selected_questions = testpaper.question_list.filter(q_type=question_type.value[0])
            limit_number = QuestionTypeCounts.Exam.value[0][question_type.value[0]-1]
            return dict(testpaper=testpaper,
                        question_type=question_type,
                        selected_questions=selected_questions,
                        limit_number=limit_number,
                        all_questions=all_questions)
        except ObjectDoesNotExist:
            messages.error(request, 'Test paper does not exist.') 
                 
    @transaction.atomic
    def post(self, request, testpaper_id, question_type):
        paper = get_object_or_404(TestPaper.objects.select_for_update(), pk=testpaper_id,
                                  is_testpaper=True, is_used=False, valid=False)
        ids = set(request.POST.getlist('question'))
        if question_type not in ('1','2','3','4','5') or any(not v.isdecimal() or len(v)>18 for v in ids):
            return HttpResponseBadRequest('題型或題號無效。')
        selected = list(Question.objects.ready_for_use().filter(pk__in=ids, q_type=question_type))
        if len(selected) != len(ids) or len(ids) > QuestionTypeCounts.Exam.value[0][int(question_type)-1]:
            return HttpResponseBadRequest('選題超過上限或包含未通過審核的題目。')
        paper.question_list.remove(*paper.question_list.filter(q_type=question_type))
        paper.question_list.add(*selected)
        messages.success(request, f'本題型已選 {len(selected)} 題。')
        return redirect('testpaper_edit', testpaper_id=paper.pk)


@permission_check(UserType.TestManager)
@require_POST
@transaction.atomic
def auto_pick(request, testpaper_id, question_type, difficulty):
    try:
        if question_type not in ('1','2','3','4','5'):
            return HttpResponseBadRequest('題型無效。')
        testpaper = TestPaper.objects.select_for_update().get(pk=testpaper_id, is_testpaper=True, is_used=False, valid=False)

        if testmanager.quantity_confirmation(testpaper=testpaper):
            messages.warning(request, 'This type had reached limit amount.')
            return redirect('/exam/testpaper/{}/edit'.format(testpaper_id))
        selected_num = testmanager.auto_pick(testpaper=testpaper, question_type=int(question_type), difficulty=int(difficulty))

        count = testpaper.question_list.filter(q_type=question_type).count()
        missing = QuestionTypeCounts.Exam.value[0][int(question_type)-1] - count
        if missing > 0:
            messages.warning(request, f'符合條件的題目不足，已選 {count} 題，仍缺 {missing} 題。')
        else:
            messages.success(request, f'已新增 {selected_num} 題。')
    except ObjectDoesNotExist:
        messages.error(request, 'Test paper does not exist.')

    return redirect('/exam/testpaper/{}/edit'.format(testpaper_id))


@permission_check(UserType.TestManager)
@require_POST
@transaction.atomic
def reset_pick(request, testpaper_id, question_type):
    QUESTION_TYPE = {
        '1':'Listening／QA',
        '2':'Listening／Conversation',
        '3':'Reading／Grammar',
        '4':'Reading／Phrase',
        '5':'Reading／Paragraph',}
    try:
        if question_type not in ('1','2','3','4','5'):
            return HttpResponseBadRequest('題型無效。')
        testpaper = TestPaper.objects.select_for_update().get(pk=testpaper_id, is_testpaper=True, is_used=False, valid=False)
        for question in testpaper.question_list.all().filter(q_type=question_type):
            testpaper.question_list.remove(question)
        messages.success(request, "{} has been reset".format(QUESTION_TYPE[question_type]))
    except ObjectDoesNotExist:
        messages.error(request, 'Test paper does not exist.')

    return redirect('/exam/testpaper/{}/edit'.format(testpaper_id))
