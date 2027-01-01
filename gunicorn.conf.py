"""Render runs the web service without a separate cron worker."""
import os
import subprocess
import sys
import threading
import time


def on_starting(server):
    if os.getenv('RENDER') == 'true':
        subprocess.run([sys.executable, 'manage.py', 'prepare_attempts'], check=True)


def post_worker_init(worker):
    if os.getenv('RENDER') != 'true':
        return
    from django.db import connections
    from alcpt.settlement import settle_due

    def sweep():
        while worker.alive:
            try:
                count = settle_due()
                if count:
                    worker.log.info('Settled %s expired attempts', count)
            except Exception:
                worker.log.exception('Attempt settlement will retry')
            finally:
                connections.close_all()
            time.sleep(30)

    threading.Thread(target=sweep, name='exam-deadlines', daemon=True).start()
    worker.log.info('Versioned attempt settlement enabled (30s)')
