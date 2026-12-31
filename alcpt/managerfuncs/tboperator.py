from django.db import transaction

from alcpt.managerfuncs.system import question_file_storage
from alcpt.models import Question, User


def create_reading_question(q_content: str, q_type: str, created_by: User, difficulty: int):
    return Question.objects.create(
        q_content=q_content, q_type=q_type, created_by=created_by, difficulty=difficulty,
    )


def create_listening_question(q_file, q_type: str, created_by: User, difficulty: int):
    question = Question.objects.create(q_type=q_type, created_by=created_by, difficulty=difficulty)
    question_file_storage(question, q_file)
    return question


def delete_question(question: Question):
    name, storage = question.q_file.name, question.q_file.storage
    question.delete()
    if name:
        # A corrected question can refer to the same recording as the original.
        def delete_unreferenced_audio():
            if not Question.objects.filter(q_file=name).exists():
                storage.delete(name)

        transaction.on_commit(delete_unreferenced_audio, robust=True)
