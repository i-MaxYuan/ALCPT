from django.db import migrations, models


def merge_achievements(apps, schema_editor):
    records = apps.get_model('alcpt', 'UserAchievement').objects.using(schema_editor.connection.alias)
    duplicates = records.values('user_id', 'achievement_id').annotate(
        count=models.Count('id'), earliest=models.Min('id'), best=models.Max('progress'),
    ).filter(count__gt=1)
    for row in duplicates:
        group = records.filter(user_id=row['user_id'], achievement_id=row['achievement_id'])
        group.filter(pk=row['earliest']).update(
            progress=row['best'], unlock=group.filter(unlock=True).exists(),
        )
        group.exclude(pk=row['earliest']).delete()


class Migration(migrations.Migration):
    dependencies = [('alcpt', '0028_group_chat')]
    operations = [
        migrations.RunPython(merge_achievements, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='userachievement',
            constraint=models.UniqueConstraint(fields=['user', 'achievement'], name='unique_user_achievement'),
        ),
    ]
