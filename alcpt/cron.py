import logging

from django.conf import settings
from django.core import management

from alcpt.email import send_account_mail
from alcpt.mfa import cleanup_expired_remembered_devices

logger = logging.getLogger(__name__)


def backup():
    try:
        management.call_command('dbbackup', clean=settings.DBBACKUP_AUTO_CLEAN)
    except Exception:
        logger.exception('Database backup failed')
        if settings.DBBACKUP_ALERT_EMAIL:
            try:
                send_account_mail(settings.DBBACKUP_ALERT_EMAIL, 'ALCPT 資料庫備份失敗',
                                  '請查看主機排程紀錄，並確認最近一次成功備份的時間。')
            except Exception:
                logger.error('Backup notification could not be delivered.')
        raise


def restore():
    management.call_command('dbrestore')


def cleanup_expired_mfa_devices():
    deleted, _ = cleanup_expired_remembered_devices()
    print('removed {} expired MFA remembered device(s)'.format(deleted))
