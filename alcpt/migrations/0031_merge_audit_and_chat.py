from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('alcpt', '0029_audit_and_choice_order'),
        ('alcpt', '0030_choice_order_and_chat_archive'),
    ]

    # Both branches order by the Choice primary key. Normalize the state
    # regardless of which branch was applied first. No answer data changes.
    operations = [
        migrations.AlterModelOptions(name='choice', options={'ordering': ('id',)}),
    ]
