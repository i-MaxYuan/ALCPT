from django.db import transaction
from django.db.models import Count, Q

from alcpt.definitions import AchievementCategory, Level
from alcpt.managerfuncs.testmanager import graded_sheets
from alcpt.models import Achievement, User, UserAchievement


# Each exam type has one participation goal and one goal for scores of 30 or less.
CATEGORIES = {1: (1, 5), 3: (3, 6), 4: (4, 7)}
EXAM_TYPE = {category: kind for kind, categories in CATEGORIES.items() for category in categories}


def achievement_create(instance):
    users = User.objects.filter(identity=2, level__gte=instance.level)
    for user in users:
        UserAchievement.objects.get_or_create(achievement=instance, user=user)


def new_user_achievement_create(user):
    categories = [category.value[0] for category in AchievementCategory]
    available = Achievement.objects.filter(level=1, category__in=categories)
    UserAchievement.objects.bulk_create([
        UserAchievement(achievement=achievement, user=user) for achievement in available
    ])


def old_user_achievement_update(user):
    for achievement in Achievement.objects.filter(level=user.level):
        UserAchievement.objects.get_or_create(achievement=achievement, user=user)


@transaction.atomic
def update_progress(user_id, exam_type, *, achievement_id=None):
    if exam_type not in CATEGORIES:
        return
    user = User.objects.select_for_update().get(pk=user_id)
    pending = UserAchievement.objects.filter(
        user=user, unlock=False, achievement__category__in=CATEGORIES[exam_type],
        achievement__level__lte=user.level,
    ).select_related('achievement')
    if achievement_id is not None:
        pending = pending.filter(achievement_id=achievement_id)
    totals = graded_sheets().filter(user=user, exam__exam_type=exam_type).aggregate(
        completed=Count('pk'), low=Count('pk', filter=Q(score__lte=30)),
    )
    points = 0
    for record in pending:
        goal = record.achievement
        record.progress = totals['completed' if goal.category == exam_type else 'low']
        record.unlock = record.progress >= goal.completion
        record.save(update_fields=['progress', 'unlock'])
        if record.unlock:
            points += goal.point
    if points:
        user.experience += points
        for level in Level:
            number, minimum = level.value
            if user.level + 1 == number and user.experience >= minimum:
                user.level = number
        user.save(update_fields=['experience', 'level'])
