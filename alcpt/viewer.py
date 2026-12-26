from datetime import date, datetime, time, timedelta
from urllib.parse import urlencode

import plotly.graph_objs as go
import plotly.offline as pyo
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.generic import View

from . import score_exports
from .decorators import permission_check
from .definitions import UserType
from .managerfuncs import testmanager
from .models import AnswerSheet, Exam
from .views import OnlineUserStat


def _filtered_exams(params):
    submission = testmanager.graded_sheets().filter(
        exam_id=OuterRef('exam_id'), user_id=OuterRef('user_id'),
    )
    pending = Exam.testeeList.through.objects.filter(exam_id=OuterRef('pk')).filter(~Exists(submission))
    exams = Exam.objects.filter(is_public=True).annotate(
        testee_count=Count('testeeList'), has_pending=Exists(pending),
    )
    keyword = params.get('q', '').strip()
    if keyword:
        exams = exams.filter(name__icontains=keyword)
    day = params.get('date', '').strip()
    if day:
        # Compare boundaries in local time, including on MySQL without timezone tables.
        start = timezone.make_aware(datetime.combine(date.fromisoformat(day), time.min))
        exams = exams.filter(start_time__gte=start, start_time__lt=start + timedelta(days=1))
    sorting = {
        'avg_asc': 'average_score', 'avg_desc': '-average_score',
        'start_asc': 'start_time', 'start_desc': '-start_time',
        'count_asc': 'testee_count', 'count_desc': '-testee_count',
    }
    return exams.order_by(sorting.get(params.get('sort'), '-created_time'), '-pk')


def _exam_rows(exam):
    testees = list(exam.testeeList.select_related('student').order_by('pk'))
    summary = testmanager.exam_summary(exam, [user.pk for user in testees])
    return summary, list(zip(testees, summary['testee_score'], summary['testee_grade']))


@method_decorator(permission_check(UserType.Viewer), name='get')
class IndexView(View):
    template_name = 'viewer/exam_score_list.html'

    def get(self, request):
        filters = {key: request.GET[key] for key in ('q', 'date', 'sort') if request.GET.get(key)}
        error = ''
        try:
            exams = _filtered_exams(filters)
        except (ValueError, OverflowError):
            exams = Exam.objects.none()
            error = '請輸入有效日期，例如 2026-05-01。'
        return render(request, self.template_name, {
            'exams': Paginator(exams, 20).get_page(request.GET.get('page', 1)),
            'filter_query': urlencode(filters), 'filter_error': error,
        }, status=400 if error else 200)


def _export(request, renderer):
    if 'exam_id' in request.GET:
        value = request.GET['exam_id']
        if not value.isascii() or not value.isdecimal() or len(value) > 18:
            return HttpResponseBadRequest('考試編號無效。')
        exam = get_object_or_404(Exam, pk=value, is_public=True)
        _, rows = _exam_rows(exam)
        return renderer(score_exports.exam_details(exam, rows))
    try:
        exams = _filtered_exams(request.GET)
    except (ValueError, OverflowError):
        return HttpResponseBadRequest('請輸入有效日期。')
    return renderer(score_exports.exam_list(exams))


@permission_check(UserType.Viewer)
def export_exam_list_pdf(request):
    return _export(request, score_exports.pdf)


@permission_check(UserType.Viewer)
def export_exam_list(request):
    return _export(request, score_exports.excel)


@method_decorator(permission_check(UserType.Viewer), name='dispatch')
class ExamScoreDetail(View):
    template_name = 'viewer/exam_score_detail.html'

    def get_context_data(self, exam_id):
        context = {}
        try:
            # 取得 Exam
            exam = Exam.objects.get(id=exam_id, is_public=True)
            summary, testeeData = _exam_rows(exam)
            score_ranges = {
                f'{i * 10}-{i * 10 + 9 if i < 9 else 100}': count
                for i, count in enumerate(summary['range_times'])
            }

            # Bar Chart
            x_data = list(score_ranges.keys())
            y_data = list(score_ranges.values())
            colors = ['#FF0000','#FF5B00','#FF7900','#FFB600','#FFE700',
                      '#E1FF00','#B6FF00','#86FF00','#55FF00','#18FF00']
            trace = go.Bar(x=x_data, y=y_data, marker_color=colors)
            bar_chart = pyo.plot(go.Figure(data=[trace], layout=go.Layout(title='考生成績分佈圖')), output_type='div', include_plotlyjs=False)

            # Pie Chart
            status = ['未進行測驗','合格','不合格']
            status_count = [summary['not_tested_num'], summary['qualified_num'], summary['unqualified_num']]
            pie_trace = go.Pie(labels=status, values=status_count, hole=.4, marker=dict(colors=['grey','green','red']))
            pie_chart = pyo.plot(go.Figure(data=[pie_trace], layout=go.Layout(title='考試狀態')), output_type='div', include_plotlyjs=False)

            # URL
            export_excel_url = reverse('export_exam_list_excel') + f'?exam_id={exam.id}'
            view_testee_info_url = {t.reg_id: reverse('view_testee_info', args=[exam.id, t.reg_id]) for t, _, _ in testeeData}

            # 更新 context
            context.update({
                'exam': exam,
                'testeeData': testeeData,
                'testee_number': summary['testee_num'],
                'testee_not_tested': summary['not_tested_num'],
                'qualified': summary['qualified_num'],
                'unqualified': summary['unqualified_num'],
                'pie_chart': pie_chart,
                'bar_chart': bar_chart,
                'score_ranges': score_ranges,
                'export_excel_url': export_excel_url,
                'export_pdf_url': reverse('export_exam_list_pdf') + f'?exam_id={exam.id}',
                'view_testee_info_url': view_testee_info_url,
                'exam_score_list_url': reverse('exam_score_list'),
            })

            return context

        except ObjectDoesNotExist:
            messages.error(self.request, f'Exam does not exist, exam id - {exam_id}')
            return redirect('exam_score_list')

    def get(self, request, exam_id):
        context = self.get_context_data(exam_id)
        if isinstance(context, HttpResponseRedirect):
            return context
        return self.render_to_response(context)

    def render_to_response(self, context):
        from django.template.response import TemplateResponse
        return TemplateResponse(self.request, self.template_name, context)


@method_decorator(permission_check(UserType.Viewer),name='get')


class ViewTesteeInfo(View, OnlineUserStat):
    template_name = 'viewer/view_testee_info.html'

    def get_context_data(self, request, exam_id, reg_id):
        context = {}
        try:
            exam = Exam.objects.get(id=exam_id, is_public=True)
            try:
                viewed_testee = exam.testeeList.get(reg_id=reg_id)
                answer_sheets = AnswerSheet.objects.filter(user=viewed_testee, exam=exam, is_finished=True).order_by("-finish_time")

                if viewed_testee.last_login is None:
                    messages.error(request, f"User hasn't login before, user register id - {reg_id}")
                    return redirect('exam_score_detail', exam_id=exam.id)

                context.update({
                    'exam': exam,
                    'viewed_testee': viewed_testee,
                    'answer_sheets': answer_sheets,
                })
                return context

            except ObjectDoesNotExist:
                messages.error(request, f"User does not exist, user register id - {reg_id}")
                return redirect('exam_score_detail', exam_id=exam.id)

        except ObjectDoesNotExist:
            messages.error(request, f"Exam does not exist, exam id - {exam_id}")
            return redirect('exam_score_list')

    def get(self, request, exam_id, reg_id):
        context = self.get_context_data(request, exam_id, reg_id)
        if isinstance(context, HttpResponseRedirect):
            return context
        from django.template.response import TemplateResponse
        return TemplateResponse(request, self.template_name, context)
