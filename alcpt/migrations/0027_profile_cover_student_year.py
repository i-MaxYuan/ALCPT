from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('alcpt', '0026_friend_chat')]
    operations = [
        migrations.AddField(
            model_name='user', name='cover_photo',
            field=models.ImageField(upload_to='covers', null=True, blank=True),
        ),
        migrations.AddField(
            model_name='student', name='year_level',
            field=models.PositiveSmallIntegerField(null=True, blank=True),
        ),
    ]
