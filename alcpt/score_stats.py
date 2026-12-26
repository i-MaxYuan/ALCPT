from django.db.models import Avg, Count, Q


def standing(sheet):
    sheets = sheet.exam.answersheet_set.filter(
        is_finished=True, score__isnull=False
    )
    return standing_summary(sheet, sheets)[:3]


def standing_summary(sheet, sheets):
    """Rank against the caller's eligible roster and compute its average in one query."""
    stats = sheets.aggregate(
        average=Avg("score"),
        total=Count("pk"),
        lower=Count("pk", filter=Q(score__lt=sheet.score)),
        tied=Count("pk", filter=Q(score=sheet.score)),
    )
    total, lower, tied = stats["total"], stats["lower"], stats["tied"]
    if not total:
        return 0, 0, 0, 0
    return total, total - lower - tied + 1, (100 * lower + 50 * tied) // total, stats["average"]


def recent_scores(sheets):
    if isinstance(sheets, list):
        # The score page already loaded the full table in submission order.
        return [(sheet.finish_time, sheet.score) for sheet in sheets[-8:]]
    rows = sheets.order_by("-finish_time", "-pk").values_list("finish_time", "score")[
        :8
    ]
    return list(rows)[::-1]
