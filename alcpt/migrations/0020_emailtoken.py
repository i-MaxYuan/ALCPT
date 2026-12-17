from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('alcpt', '0019_user_mfa_backup_codes_user_mfa_confirmed_at_and_more')]

    operations = [
        migrations.CreateModel(
            name='EmailToken',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(max_length=16)),
                ('selector', models.CharField(max_length=32, unique=True)),
                ('token_hash', models.CharField(max_length=64)),
                ('pending_email', models.EmailField(blank=True, max_length=254)),
                ('expires_at', models.DateTimeField()),
                ('used_at', models.DateTimeField(blank=True, null=True)),
                ('user', models.ForeignKey(db_constraint=False, on_delete=django.db.models.deletion.CASCADE, related_name='email_tokens', to='alcpt.user')),
            ],
        ),
    ]
