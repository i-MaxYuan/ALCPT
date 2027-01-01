import random

from django.utils import timezone
from django.utils.translation import gettext as _

from alcpt.definitions import ExamType, QuestionType, QuestionTypeCounts
from alcpt.models import Exam, Question, User

from . import testmanager


QUESTION_TYPES = {
    ExamType.Listening: ('1', '2'),
    ExamType.Reading: ('3', '4', '5'),
}


def _candidates(practice_type):
    candidates = Question.objects.filter(q_type__in=QUESTION_TYPES[practice_type])
    if practice_type == ExamType.Listening:
        candidates = candidates.filter(q_file__isnull=False).exclude(q_file='')
    else:
        candidates = candidates.filter(q_content__isnull=False).exclude(q_content='')
    return candidates


def _random_question_ids(practice_type, question_num):
    candidates = _candidates(practice_type)
    # Group by ID only when ready_for_use() counts the choices.
    ids = list(candidates.order_by().values_list('pk', flat=True).ready_for_use())
    if len(ids) < question_num:
        raise ValueError(_('Only %(count)d questions are available. Choose fewer questions or try again later.')
                         % {'count': len(ids)})
    return random.sample(ids, question_num)


def _question_counts(question_types, question_num):
    per_type, remainder = divmod(question_num, len(question_types))
    counts = [per_type if str(kind.value[0]) in question_types else 0 for kind in QuestionType]
    counts[int(question_types[-1]) - 1] += remainder
    return counts


def create_practice(*, user: User, practice_type: ExamType, question_types: list, question_num: int,
                    integration: bool = False, finish_time=None, remaining_time=None, difficulty=0,
                    random_mode=False):
    label = practice_type.value[1]
    if random_mode:
        selected_questions = _random_question_ids(practice_type, question_num)
        label += f'-隨機{question_num}題'
    else:
        counts = QuestionTypeCounts.Exam.value[0] if integration else _question_counts(question_types, question_num)
        selected_questions = testmanager.random_select(
            counts, difficulty, candidates=None if integration else _candidates(practice_type))
        if len(selected_questions) != sum(counts):
            raise ValueError(f'符合題型與難度的題目只有 {len(selected_questions)} 題，請調整條件。')

    practice_name = f'{label}-{timezone.localtime():%Y/%m/%d %H:%M:%S.%f}'
    paper = testmanager.create_testpaper(name=practice_name, created_by=user, is_testpaper=False)
    paper.question_list.add(*selected_questions)
    return Exam.objects.create(
        name=practice_name, exam_type=practice_type.value[0], testpaper=paper, duration=0,
        created_by=user, finish_time=finish_time, remaining_time=remaining_time,
    )


def availability(section):
    """Supply counts for the same filters and quotas used by create_practice."""
    qs = _candidates(section).order_by()
    pools = {'1': {}, '2': {}, '3': {}}
    total = 0
    for _, kind, level in qs.values_list('pk', 'q_type', 'difficulty').ready_for_use():
        total += 1
        if str(level) in pools:
            pool = pools[str(level)]
            pool[str(kind)] = pool.get(str(kind), 0) + 1
    return {'levels': pools, 'total': total}
