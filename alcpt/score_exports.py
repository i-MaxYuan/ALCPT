"""Generate the two download formats from the same ordered rows."""

from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, TableStyle


@dataclass
class ScoreTable:
    title: str
    filename: str
    headers: tuple
    widths: tuple
    rows: list


def _local(value):
    return timezone.localtime(value).replace(tzinfo=None) if value else None


def exam_list(exams):
    return ScoreTable(
        '考試成績總覽', 'exam-list',
        ('考試名稱', '平均分數', '考生人數', '開始時間', '結束時間', '時長（分）', '狀態'),
        (35, 14, 14, 23, 23, 15, 14),
        [(exam.name, exam.average_score, exam.testee_count, _local(exam.start_time),
          _local(exam.finish_time), exam.duration,
          '已完成' if exam.testee_count and not exam.has_pending else '未完成') for exam in exams],
    )


def exam_details(exam, results):
    return ScoreTable(
        '單場成績明細', f'exam-{exam.pk}-scores',
        ('考試名稱', '帳號', '學號', '姓名', '分數', '等第', '狀態'),
        (32, 24, 20, 21, 12, 12, 14),
        [(exam.name, user.reg_id, getattr(getattr(user, 'student', None), 'stu_id', ''),
          user.name or '', score, grade, '已交卷' if score is not None else '未交卷')
         for user, score, grade in results],
    )


def _download(table, extension, content_type, buffer):
    response = HttpResponse(buffer.getvalue(), content_type=content_type)
    response['Content-Disposition'] = f'attachment; filename="{table.filename}.{extension}"'
    response['Cache-Control'] = 'private, no-store'
    return response


def excel(table):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = table.title
    sheet.freeze_panes = 'B2'
    sheet.sheet_view.showGridLines = False
    for col, width in enumerate(table.widths, 1):
        sheet.column_dimensions[get_column_letter(col)].width = width
    sheet.append(table.headers)
    for row in table.rows:
        sheet.append(row)
    sheet.auto_filter.ref = sheet.dimensions
    header = Font(bold=True, color='FFFFFF')
    fills = [PatternFill('solid', fgColor=value) for value in ('143956', 'EFF6F8')]
    left = Alignment(horizontal='left', vertical='center', wrap_text=True, indent=1)
    center = Alignment(horizontal='center', vertical='center', wrap_text=True)
    for i, row in enumerate(sheet.iter_rows(), 1):
        for cell in row:
            # Names and identifiers are always literal text, even when they begin with '='.
            if isinstance(cell.value, str):
                cell.data_type = 's'
                cell.number_format = '@'
            cell.alignment = left if cell.column == 1 else center
            if i == 1:
                cell.fill, cell.font = fills[0], header
            elif i % 2 == 0:
                cell.fill = fills[1]
            if isinstance(cell.value, datetime):
                cell.number_format = 'yyyy-mm-dd hh:mm'
            elif isinstance(cell.value, float):
                cell.number_format = '0.00'
    sheet.row_dimensions[1].height = 25
    buffer = BytesIO()
    workbook.save(buffer)
    return _download(table, 'xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer)


@lru_cache(maxsize=1)
def _pdf_font():
    for path in (settings.PDF_CJK_FONT, '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
                 '/Library/Fonts/Arial Unicode.ttf', 'C:/Windows/Fonts/msjh.ttc'):
        if path and Path(path).is_file():
            pdfmetrics.registerFont(TTFont('ExamCJK', path))
            return 'ExamCJK'
    # Standard Traditional Chinese CID font for hosts without a local TrueType font.
    pdfmetrics.registerFont(UnicodeCIDFont('MSung-Light'))
    return 'MSung-Light'


def _display(value):
    if value is None:
        return '—'
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d %H:%M')
    if isinstance(value, float):
        return f'{value:.2f}'
    return str(value)


def pdf(table):
    buffer = BytesIO()
    font = _pdf_font()
    width, height = landscape(A4)
    doc = SimpleDocTemplate(buffer, pagesize=(width, height), title=table.title,
                            leftMargin=30, rightMargin=30, topMargin=76, bottomMargin=47)
    stamp = timezone.localtime().strftime('%Y-%m-%d  %H:%M')
    navy, teal = colors.HexColor('#143956'), colors.HexColor('#00796D')

    def page(canvas, document):
        canvas.saveState()
        canvas.setFillColor(teal)
        canvas.setFont('Helvetica-Bold', 12)
        canvas.drawString(36, height - 46, 'ALCPT')
        canvas.setFillColor(navy)
        canvas.setFont(font, 18)
        canvas.drawString(95, height - 48, table.title)
        canvas.setFont(font, 10)
        canvas.drawRightString(width - 36, height - 46, f'共 {len(table.rows)} 筆')
        canvas.setStrokeColor(teal)
        canvas.line(36, height - 62, width - 36, height - 62)
        canvas.drawString(36, 25, f'匯出時間  {stamp}')
        canvas.drawRightString(width - 36, 25, f'第 {document.page} 頁')
        canvas.restoreState()

    def cells(values, color):
        style = ParagraphStyle('cell', fontName=font, textColor=color, wordWrap='CJK',
                               fontSize=10, leading=14)
        return [Paragraph(escape(_display(value)), style) for value in values]

    data = [cells(table.headers, colors.white)]
    data.extend(cells(row, navy) for row in table.rows)
    if not table.rows:
        data.append(cells(['查無資料'] + [''] * (len(table.headers) - 1), navy))
    widths = [(width - 72) * n / sum(table.widths) for n in table.widths]
    grid = LongTable(data, colWidths=widths, repeatRows=1, style=TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), navy),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EFF6F8')]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    doc.build([grid], onFirstPage=page, onLaterPages=page)
    return _download(table, 'pdf', 'application/pdf', buffer)
