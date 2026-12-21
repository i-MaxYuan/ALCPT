from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('alcpt', '0024_mail_dispatch'),
    ]

    operations = [
        migrations.AddField(
            model_name='proclamation',
            name='is_pinned',
            field=models.BooleanField(default=False),
        ),
    ]
