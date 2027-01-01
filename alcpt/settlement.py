"""Deadline processing for versioned attempts only. Safe across workers."""
import logging

from django.db import transaction
from django.utils import timezone

from .models import AnswerSheet, Exam
from .testee import grade_locked

logger = logging.getLogger(__name__)


@transaction.atomic
def settle_one(exam_id, sheet_id):
    exam = Exam.objects.select_for_update().filter(pk=exam_id).first()
    if not exam or not exam.finish_time or exam.finish_time > timezone.now():
        return False
    sheet = AnswerSheet.objects.select_for_update().filter(
        pk=sheet_id, exam=exam, is_tested=True, is_finished=False, score__isnull=True,
        user__isnull=False,
    ).first()
    if not sheet or not hasattr(sheet, 'attempt') or not sheet.answer_set.exists():
        return False
    grade_locked(exam, sheet, sheet.user)
    return True


def settle_due():
    due = AnswerSheet.objects.filter(
        attempt__isnull=False, is_tested=True, is_finished=False, score__isnull=True,
        user__isnull=False, exam__finish_time__lte=timezone.now(),
    ).order_by('pk').values_list('exam_id', 'pk')
    count = 0
    for exam_id, sheet_id in list(due):
        try:
            count += settle_one(exam_id, sheet_id)
        except Exception:
            logger.exception('Deferred settlement failed, sheet %s', sheet_id)
    return count
