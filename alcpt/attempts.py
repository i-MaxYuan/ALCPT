"""Freeze only new attempts. Old grades must never be inferred from today's key."""
from .models import Choice, ExamAttempt


def capture(sheet):
    rows = sheet.answer_set.select_related('question').prefetch_related('question__choice_set').order_by('pk')
    items = {}
    for answer in rows:
        q = answer.question
        items[str(answer.pk)] = {
            'id': q.pk, 'type': q.q_type, 'text': q.q_content, 'file': q.q_file.name,
            'choices': [[c.pk, c.c_content, c.is_answer] for c in q.choice_set.all()],
        }
    ExamAttempt.objects.create(sheet=sheet, questions=items)


def snapshot(sheet):
    attempt = getattr(sheet, 'attempt', None)
    return attempt.questions if attempt else None


def options(items, answer, question, *, display=False):
    if items is None:
        return list(question.choice_set.all())
    item = items[str(answer.pk)]
    if item['id'] != question.pk:
        raise ValueError('Attempt question changed')
    if display:
        # In-memory display only. Never save these attributes back to the bank.
        question.q_content = item['text']
        question.q_type = item['type']
        question.q_file = item['file']
    return [Choice(pk=i, c_content=text, is_answer=key) for i, text, key in item['choices']]
