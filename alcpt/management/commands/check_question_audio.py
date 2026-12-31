"""Read listening-question references and file sizes without downloading audio."""

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.core.management.base import BaseCommand, CommandError

from alcpt.models import Question


class Command(BaseCommand):
    help = '唯讀檢查聽力題的音檔欄位、檔案是否存在及大小。'

    def handle(self, *args, **options):
        if settings.RENDER_EPHEMERAL_MEDIA:
            raise CommandError('Render 未設定 R2，無法核對正式音檔。')

        storage = Question._meta.get_field('q_file').storage
        rows = Question.objects.filter(q_type__in=(1, 2)).order_by('pk').values_list('pk', 'q_file')
        results = {}
        total = failed = 0
        for pk, name in rows.iterator():
            total += 1
            if name and name not in results:
                try:
                    results[name] = '空檔' if storage.size(name) == 0 else None
                except FileNotFoundError:
                    results[name] = '找不到檔案'
                except SuspiciousFileOperation:
                    results[name] = '路徑無效'
                except (BotoCoreError, ClientError, OSError) as error:
                    # An unavailable bucket or missing permission is not proof of file loss.
                    raise CommandError(f'第 {pk} 題無法讀取檔案資訊，請檢查儲存設定與權限。') from error
            issue = results[name] if name else '未指定音檔'
            if issue:
                self.stdout.write(f'第 {pk} 題：{issue}')
                failed += 1
        self.stdout.write(f'共 {total} 題，核對 {len(results)} 個檔案路徑。')
        if failed:
            raise CommandError(f'{failed} 題需要檢查音檔。')
