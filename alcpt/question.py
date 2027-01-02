from django.views.decorators.http import require_POST
from django.conf import settings
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import xlrd
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from string import punctuation

from django.shortcuts import render, redirect
from django.contrib import messages
from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.views.decorators.http import require_http_methods
from django.utils.translation import gettext as _, gettext_lazy
from .models import Question, Choice
from .decorators import permission_check
from .definitions import UserType, QuestionType
from .forms import STORAGE_UNAVAILABLE
from .managerfuncs import tboperator
from .managerfuncs.questions import query_questions

from django.views.generic import View
from alcpt.views import OnlineUserStat
from django.utils.decorators import method_decorator


ANSWER_KEY_ERROR = gettext_lazy('Each question must have four choices and exactly one correct answer. Correct the question first.')


def _replace_answer(question, selected_id):
    # The caller locks the question throughout the edit.
    question.choice_set.update(is_answer=Q(pk=selected_id))


@method_decorator(permission_check(UserType.TBManager),name='dispatch')
class ManagerIndex(View,OnlineUserStat):

    template_name = 'question/question_list.html'

    def do_content_works(self,request):
        question_types = list(QuestionType)

        state_choices = [(1, _('Pass')),
                         (4, _('Faulty')),
                         (5, _('Handle'))]
        states = []
        for x in state_choices:
            states.append(x[0])

        difficulty_choices = [(1, _('Easy')),
                              (2, _('Medium')),
                              (3, _('Hard'))]

        keywords = {
            'question_content': request.GET.get('question_content'),
        }

        for keyword in ['question_type', 'difficulty', 'state']:
            try:
                keywords[keyword] = int(request.GET.get(keyword))
            except (KeyError, TypeError, ValueError):
                keywords[keyword] = None

        if keywords['question_content'] and any(char in punctuation for char in keywords['question_content']):
            keywords['question_content'] = None
            messages.warning(request, _('The search text cannot contain special characters.'))

        elif keywords['state'] and int(keywords['state']) not in states:
            keywords['state'] = None
            messages.warning(request, _('Select a valid question status.'))

        query_content, questions = query_questions(
            Question.objects.exclude(state__in=(2, 3, 6)).order_by('pk'), **keywords,
        )

        page = request.GET.get('page', 1)
        paginator = Paginator(questions, 20)  # the second parameter is used to display how many items. Now is display 10

        try:
            questionList = paginator.page(page)
        except PageNotAnInteger:
            questionList = paginator.page(1)
        except EmptyPage:
            questionList = paginator.page(paginator.num_pages)

        return dict(keywords=keywords,
                    question_types=question_types,
                    difficulty_choices=difficulty_choices,
                    state_choices=state_choices,
                    questions=questions,
                    query_content=query_content,
                    questionList=questionList,
                    paginator=paginator)


@method_decorator(permission_check(UserType.TBManager),name='dispatch')
@method_decorator(require_http_methods(["GET"]),name='dispatch')
class Review(View,OnlineUserStat):

    template_name = 'question/review.html'

    def do_content_works(self,request):
        # 過濾掉狀態為"暫存6"、"審核通過1"、"被回報錯誤4，已處理5"
        reviewed_questions = Question.objects.filter(state=3).order_by('id')
        page = request.GET.get('page', 1)
        paginator = Paginator(reviewed_questions, 10)  # the second parameter is used to display how many items. Now is 10

        try:
            questionList = paginator.page(page)
        except PageNotAnInteger:
            questionList = paginator.page(1)
        except EmptyPage:
            questionList = paginator.page(paginator.num_pages)

        return dict(reviewed_questions=reviewed_questions,
                    questionList=questionList,
                    paginator=paginator)


@permission_check(UserType.TBManager)
@transaction.atomic
@require_POST
def question_pass(request, question_id):
    try:
        question = get_object_or_404(Question.objects.select_for_update(), pk=question_id, state=3)
        if not Question.objects.with_valid_answer().filter(pk=question.pk).exists():
            messages.error(request, ANSWER_KEY_ERROR)
            return redirect('question_review')
        question.state = 1
        question.faulted_reason = ""
        question.last_updated_by = request.user
        question.save()

        messages.success(request, "Successfully passed, question id - {}.".format(question.id))
    except ObjectDoesNotExist:
        messages.error(request, _('Question {id} was not found.').format(id=question_id))

    return redirect('question_review')

@method_decorator(permission_check(UserType.TBManager),name='dispatch')
class QuestionReject(View,OnlineUserStat):

    template_name = 'question/reject_reason.html'

    def do_content_works(self, request, question_id):
        get_object_or_404(Question, pk=question_id, state=3)
        return {}

    @transaction.atomic
    def post(self,request,question_id):
        question = get_object_or_404(Question.objects.select_for_update(), pk=question_id, state=3)
        question.faulted_reason = request.POST.get('reason')
        question.state = 2
        question.last_updated_by = request.user
        question.save()
        return redirect('question_review')


@method_decorator(permission_check(UserType.TBManager),name='dispatch')
class QuestionEdit(View,OnlineUserStat):

    template_name = 'question/question_edit.html'

    def do_content_works(self, request, question_id):
        return {'question': get_object_or_404(Question, pk=question_id, state__in=(2, 3, 4))}

    @transaction.atomic
    def post(self,request,question_id):
            question = get_object_or_404(Question.objects.select_for_update(), pk=question_id, state__in=(2,3,4))
            selected = get_object_or_404(question.choice_set, pk=request.POST.get('answer_choice'))
            if question.choice_set.count() != 4:
                return HttpResponseBadRequest(ANSWER_KEY_ERROR)
            if question.state == 4:
                replacement = Question.objects.create(q_type=question.q_type, q_file=question.q_file,
                    q_content=request.POST.get('q_content', question.q_content), difficulty=question.difficulty,
                    created_by=request.user, last_updated_by=request.user, state=1)
                Choice.objects.bulk_create([Choice(question=replacement, c_content=c.c_content,
                                                   is_answer=c.pk == selected.pk) for c in question.choice_set.all()])
                question.state = 5
            else:
                if question.answer_set.exists() or question.testpaper_set.exists():
                    raise Http404
                question.q_content = request.POST.get('q_content', question.q_content)
                _replace_answer(question, selected.pk)
                question.state = 1
            question.last_updated_by = request.user
            question.save()
            return redirect('question_review')


# 以下為「題目操作員」
@method_decorator(permission_check(UserType.TBOperator),name='dispatch')
@method_decorator(require_http_methods(["GET"]),name='dispatch')
class OperatorIndex(View,OnlineUserStat):

    template_name = 'question/question_list.html'

    def do_content_works(self,request):
        question_types = list(QuestionType)

        state_choices = [
           (6, _('Saved')),
            (2, _('Reject')),
            (4, _('Faulty'))]

        difficulty_choices = [(1, '1'),
                              (2, '2'),
                              (3, '3'),
                              (4, '4')]

        keywords = {
            'question_content': request.GET.get('question_content', )
        }

        if keywords['question_content'] and any(char in punctuation for char in keywords['question_content']):
            keywords['question_content'] = None
            messages.warning(request, _('The search text cannot contain special characters.'))

        for keyword in ['question_type', 'difficulty', 'state']:
            try:
                keywords[keyword] = int(request.GET.get(keyword))
            except (KeyError, TypeError, ValueError):
                keywords[keyword] = None

        query_content, questions = query_questions(
            Question.objects.exclude(state__in=(1, 3, 5)).order_by('-created_time', '-pk'), **keywords,
        )

        page = request.GET.get('page', 1)
        paginator = Paginator(questions, 20)  # the second parameter is used to display how many items. Now is display 10

        try:
            questionList = paginator.page(page)
        except PageNotAnInteger:
            questionList = paginator.page(1)
        except EmptyPage:
            questionList = paginator.page(paginator.num_pages)

        return dict(keywords=keywords,
                    paginator=paginator,
                    question_types=question_types,
                    difficulty_choices=difficulty_choices,
                    state_choices=state_choices,
                    questions=questions,
                    questionList=questionList,
                    query_content=query_content)


# 將題目狀態從"暫存"轉換成"等待審核", 目前只能一次送出一題
@permission_check(UserType.TBOperator)
@require_http_methods(["POST"])
@transaction.atomic
def question_submit(request, question_id):
    try:
        question = get_object_or_404(Question.objects.select_for_update(), pk=question_id, created_by=request.user, state__in=(2,6))
        if not Question.objects.with_valid_answer().filter(pk=question.pk).exists():
            messages.error(request, ANSWER_KEY_ERROR)
            return redirect('tboperator_question_list')
        question.state = 3  # 將狀態從 0 轉 3 , 從"暫存"轉"等待審核"
        question.save()
    except ObjectDoesNotExist:
        messages.error(request, _('Question {id} was not found.').format(id=question_id))

    return redirect('tboperator_question_list')


@method_decorator(permission_check(UserType.TBOperator),name='dispatch')
class QuestionCreate(View,OnlineUserStat):

    template_name = 'question/create.html'
    
    def do_content_works(self,request,kind):
        return dict(kind=kind)

    @transaction.atomic
    def post(self, request, kind):
        types = ('1', '2') if kind == 'listening' else ('3', '4', '5')
        if 'is_answer' in request.POST or 'question_id' in request.POST:
            selected_ids = request.POST.getlist('is_answer')
            if len(selected_ids) != 1 or not selected_ids[0].isdecimal() or len(selected_ids[0]) > 18:
                return HttpResponseBadRequest(ANSWER_KEY_ERROR)
            drafts = Question.objects.select_for_update().filter(
                created_by=request.user, state=6, q_type__in=types,
            )
            if 'question_id' in request.POST:
                question_id = request.POST['question_id']
                if not question_id.isdecimal() or len(question_id) > 18:
                    return HttpResponseBadRequest('題號無效。')
                drafts = drafts.filter(pk=question_id)
            question = get_object_or_404(drafts, choice__pk=selected_ids[0])
            if question.testpaper_set.exists() or question.answer_set.exists():
                raise Http404
            _replace_answer(question, selected_ids[0])
            return redirect('tboperator_question_list')

        q_type = request.POST.get('question_type')
        difficulty = request.POST.get('question_difficulty')
        options = [request.POST.get(f'choice{i}', '').strip() for i in range(1, 5)]
        if q_type not in types or difficulty not in ('1', '2', '3') or not all(options):
            return HttpResponseBadRequest('請確認題型、難度及四個選項。')
        if kind == 'listening':
            audio = request.FILES.get('question_file')
            if not audio:
                return HttpResponseBadRequest('請上傳聽力音檔。')
            if not audio.size:
                return HttpResponseBadRequest('聽力音檔是空檔，請選擇有內容的 MP3 後重新上傳。')
            if settings.RENDER_EPHEMERAL_MEDIA:
                return HttpResponse(STORAGE_UNAVAILABLE, status=503, content_type='text/plain; charset=utf-8')
            question = tboperator.create_listening_question(audio, q_type, request.user, difficulty)
        else:
            content = request.POST.get('question_content', '').strip()
            if not content:
                return HttpResponseBadRequest('請輸入題目。')
            question = tboperator.create_reading_question(content, q_type, request.user, difficulty)
        Choice.objects.bulk_create([Choice(question=question, c_content=text) for text in options])
        return render(request, 'question/set_answer.html', {
            'kind': kind, 'question': question, 'choices': question.choice_set.order_by('pk'),
        })


def _workbook_rows(upload):
    extension = Path(upload.name).suffix.lower()
    if extension == '.xls':
        book = xlrd.open_workbook(file_contents=upload.read())
        table = book.sheets()[0]
        for row in range(1, table.nrows):
            yield [table.cell_value(row, col) for col in range(min(8, table.ncols))]
    elif extension == '.xlsx':
        book = load_workbook(upload, read_only=True, data_only=True)
        try:
            yield from book.worksheets[0].iter_rows(min_row=2, max_col=8, values_only=True)
        finally:
            book.close()
    else:
        raise ValidationError('請選擇 .xls 或 .xlsx 檔案。')


def _cell_text(value):
    # xlrd returns ordinary integer cells as floats.
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return '' if value is None else str(value).strip()


def _question_rows(upload):
    rows = []
    for number, values in enumerate(_workbook_rows(upload), start=2):
        cells = [_cell_text(value) for value in values]
        if not any(cells):
            continue
        if len(cells) < 8 or not all(cells[:5]):
            raise ValidationError(f'第 {number} 列須填寫題幹、四個選項、正解、題型與難度。')
        if any(len(text) > 255 for text in cells[1:5]):
            raise ValidationError(f'第 {number} 列選項超過 255 字。')
        codes = []
        for value, label, allowed in zip(values[5:8], ('正解', '閱讀題型', '難度'),
                                          (range(1, 5), range(3, 6), range(1, 4))):
            if isinstance(value, str):
                value = value.strip()
                if value.isdecimal() and len(value) == 1:
                    value = int(value)
            if isinstance(value, bool) or value not in allowed:
                raise ValidationError(f'第 {number} 列的{label}須為 {allowed.start} 到 {allowed.stop - 1} 的整數。')
            codes.append(int(value))
        rows.append((cells[0], cells[1:5], *codes))
    if not rows:
        raise ValidationError('第一列為標題，請從第二列開始填寫題目。')
    return rows


@method_decorator(permission_check(UserType.TBOperator),name='dispatch')
class QuestionMultiCreate(View,OnlineUserStat):

    template_name = 'question/multi_create.html'

    def do_content_works(self,request):
        return {}

    def post(self, request):
        upload = request.FILES.get('questions_file')
        if not upload:
            messages.warning(request, '請先選擇題庫檔案。')
            return redirect('question_multiCreate')
        try:
            rows = _question_rows(upload)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect('question_multiCreate')
        except (xlrd.XLRDError, BadZipFile, InvalidFileException, OSError, ValueError,
                ParseError, KeyError, IndexError, TypeError):
            messages.error(request, '無法讀取活頁簿，請檢查檔案格式與第一張工作表。')
            return redirect('question_multiCreate')

        with transaction.atomic():
            for content, choices, answer, kind, difficulty in rows:
                question = Question.objects.create(
                    q_content=content, q_type=kind, difficulty=difficulty, created_by=request.user,
                )
                Choice.objects.bulk_create([
                    Choice(question=question, c_content=text, is_answer=index == answer)
                    for index, text in enumerate(choices, 1)
                ])
        messages.success(request, f'已匯入 {len(rows)} 題草稿。')
        return redirect('tboperator_question_list')


@method_decorator(permission_check(UserType.TBOperator),name='dispatch')
class OperatorEdit(View,OnlineUserStat):
    
    template_name = 'question/operator_edit.html'
    
    def do_content_works(self, request, question_id):
        try:
            question = Question.objects.get(pk=question_id, created_by=request.user, state__in=(2, 6))
        except Question.DoesNotExist:
            messages.error(request, _('Question {id} was not found.').format(id=question_id))
            return redirect('tboperator_question_list')
        return {'question': question}

    @transaction.atomic
    def post(self, request, question_id):
        question = get_object_or_404(
            Question.objects.select_for_update(), pk=question_id,
            created_by=request.user, state__in=(2, 6),
        )
        if question.answer_set.exists() or question.testpaper_set.exists():
            raise Http404
        selected = get_object_or_404(question.choice_set, pk=request.POST.get('answer_choice'))
        _replace_answer(question, selected.pk)
        question.q_content = request.POST.get('q_content', question.q_content)
        question.q_type = request.POST.get('question_type', question.q_type)
        question.last_updated_by = request.user
        question.state = 6
        question.save()
        messages.success(request, _('Update successfully.'))
        return redirect('tboperator_question_list')


@permission_check(UserType.TBOperator)
@transaction.atomic
@require_POST
def question_delete(request, question_id):
    try:
        question = get_object_or_404(Question.objects.select_for_update(), pk=question_id, created_by=request.user, state__in=(2,6))
        if not question.answer_set.exists() and not question.testpaper_set.exists():
            tboperator.delete_question(question)
            messages.success(request, _('Question {id} deleted.').format(id=question_id))

        else:
            messages.warning(request, _('Question {id} is in use and cannot be deleted.').format(id=question_id))
    except ObjectDoesNotExist:
        messages.error(request, _('Question {id} was not found.').format(id=question_id))

    return redirect('tboperator_question_list')
