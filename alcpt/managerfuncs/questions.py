"""Search within a role-specific question list and preserve filters in paging links."""

from urllib.parse import urlencode

from django.db.models import Q


def query_questions(questions, *, question_type, difficulty, question_content, state=None):
    filters = {}
    if state:
        questions = questions.filter(state=state)
        filters['state'] = state
    if difficulty:
        questions = questions.filter(difficulty=difficulty)
        filters['difficulty'] = difficulty
    if question_type:
        questions = questions.filter(q_type=question_type)
        filters['question_type'] = question_type
    if question_content:
        # Listening questions have searchable choices, but no written prompt.
        prompt = Q(q_type__in=(3, 4, 5), q_content__icontains=question_content)
        questions = questions.filter(prompt | Q(choice__c_content__icontains=question_content)).distinct()
        filters['question_content'] = question_content
        questions = questions.order_by('-q_content', 'pk') if question_type else questions.order_by('pk')

    query = '&' + urlencode(filters) if filters else ''
    return query, questions.prefetch_related('choice_set')
