import os
import time
from datetime import datetime
from django.core import management
from django.conf import settings
from alcpt.mfa import cleanup_expired_remembered_devices
#from django_cron import CronJobBase, Schedule

#from Online_Exam import urls
#
#from .models import DbBackupTime  # django.core.exceptions.AppRegistryNotReady: Apps aren't loaded yet.


def backup():
    try:
        print("printed from crontab"+str(datetime.now()))
        management.call_command("dbbackup")
    except Exception as e:
        print(e)
    finally:
        print("\n")

def restore():
    management.call_command("dbrestore")


def cleanup_expired_mfa_devices():
    deleted, _ = cleanup_expired_remembered_devices()
    print("removed {} expired MFA remembered device(s)".format(deleted))

'''
def cron_time(): #unused
    min = "/10"
    hour = ""
    day_of_month = ""
    month = ""
    day_of_week = ""
    return(f"*{min} *{hour} *{day_of_month} *{month} *{day_of_week}")
'''
