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
    question.q_file.delete(save=False)
    question.delete()
