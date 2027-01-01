import random
from bisect import bisect_right
from collections import Counter

from django.db.models import Avg
from django.utils import timezone

from alcpt import attempts
from alcpt.definitions import QuestionTypeCounts
from alcpt.models import AnswerSheet, Exam, Question, TestPaper, User


def create_testpaper(name: str, created_by: User, is_testpaper: int):
    return TestPaper.objects.create(name=name, created_by=created_by, is_testpaper=is_testpaper)


def random_select(types_counts: list, difficulty=0, *, candidates=None):
    """Draw only requested types, retaining the exam's section order."""
    pools = {kind: [] for kind, count in enumerate(types_counts, start=1) if count > 0}
    if candidates is None:
        candidates = Question.objects.all()
    candidates = candidates.ready_for_use().filter(q_type__in=list(pools))
    if difficulty:
        candidates = candidates.filter(difficulty=difficulty)
    for question in candidates.order_by():
        pools[question.q_type].append(question)

    questions = []
    for kind, pool in pools.items():
        questions.extend(random.sample(pool, min(types_counts[kind - 1], len(pool))))
    return questions


def quantity_confirmation(testpaper: TestPaper):
    counts = Counter(testpaper.question_list.values_list('q_type', flat=True))
    return counts == dict(enumerate(QuestionTypeCounts.Exam.value[0], start=1))


def auto_pick(testpaper: TestPaper, question_type: int, difficulty: int):
    selected = list(testpaper.question_list.filter(q_type=question_type).values_list('pk', flat=True))
    missing = QuestionTypeCounts.Exam.value[0][question_type - 1] - len(selected)
    if missing <= 0:
        return 0
    candidates = Question.objects.ready_for_use().filter(q_type=question_type).exclude(pk__in=selected)
    if difficulty:
        candidates = candidates.filter(difficulty=difficulty)
    ids = list(candidates.order_by().values_list('pk', flat=True))
    picked = random.sample(ids, min(missing, len(ids)))
    if picked:
        testpaper.question_list.add(*picked)
        testpaper.save(update_fields=['update_time'])
    return len(picked)


def graded_sheets():
    return AnswerSheet.objects.filter(is_finished=True, is_tested=True, score__isnull=False)


def exam_summary(exam, roster_ids):
    """Use the same roster order for persisted results and the teacher's score table."""
    scores = dict(graded_sheets().filter(exam=exam).order_by('pk').values_list('user_id', 'score'))
    ordered = [scores.get(user_id) for user_id in roster_ids]
    graded = [score for score in ordered if score is not None]
    buckets = [0] * 10
    for score in graded:
        buckets[min(score // 10, 9)] += 1
    passed = sum(score >= 60 for score in graded)
    return dict(
        testee_num=len(ordered), tested=len(graded), not_tested_num=len(ordered) - len(graded),
        qualified_num=passed, unqualified_num=len(graded) - passed, range_times=buckets,
        testee_score=ordered, testee_grade=[
            'FDCBA'[bisect_right((60, 70, 80, 90), score)] if score is not None else None
            for score in ordered
        ],
    )


def calculate_score(exam_id: int, answer_sheet: AnswerSheet):
    if answer_sheet.is_finished:
        return answer_sheet.score
    answers = list(answer_sheet.answer_set.order_by('question_id'))
    if not answers or answer_sheet.exam_id != int(exam_id):
        raise ValueError('試卷與答案卷不符或沒有題目。')
    questions = {q.pk: q for q in Question.objects.select_for_update().filter(
        pk__in=[a.question_id for a in answers]).order_by('pk').prefetch_related('choice_set')}
    score = 0
    items = attempts.snapshot(answer_sheet)
    changed = []
    for answer in answers:
        question = questions[answer.question_id]
        choices = attempts.options(items, answer, question)
        if 1 <= answer.selected <= len(choices):
            correct = int(choices[answer.selected - 1].is_answer)
            score += correct
            question.q_correct_time += correct
            question.q_time += 1
            question.correct_freq = int(100 * question.q_correct_time / question.q_time)
            changed.append(question)
    Question.objects.bulk_update(changed, ['q_time', 'q_correct_time', 'correct_freq'])
    answer_sheet.score = score * 100 // len(answers)
    answer_sheet.finish_time = timezone.now()
    answer_sheet.is_finished = True
    answer_sheet.save(update_fields=['score', 'finish_time', 'is_finished'])
    average = graded_sheets().filter(exam_id=exam_id).aggregate(value=Avg('score', default=0))['value']
    Exam.objects.filter(pk=exam_id).update(average_score=average)
    return answer_sheet.score
