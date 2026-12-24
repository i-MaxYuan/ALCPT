from django.db.models import Count, Q


def standing(sheet):
    stats = sheet.exam.answersheet_set.filter(
        is_finished=True, score__isnull=False
    ).aggregate(
        total=Count("pk"),
        lower=Count("pk", filter=Q(score__lt=sheet.score)),
        tied=Count("pk", filter=Q(score=sheet.score)),
    )
    total, lower, tied = stats["total"], stats["lower"], stats["tied"]
    if not total:
        return 0, 0, 0
    return total, total - lower - tied + 1, (100 * lower + 50 * tied) // total


def recent_scores(sheets):
    rows = sheets.order_by("-finish_time", "-pk").values_list("finish_time", "score")[
        :8
    ]
    return list(rows)[::-1]
