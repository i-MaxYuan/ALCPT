from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


class Command(BaseCommand):
    help = 'Apply only the additive attempt migration on the existing Render database.'

    def handle(self, **options):
        executor = MigrationExecutor(connection)
        target = ('alcpt', '0032_exam_attempt')
        if target not in executor.loader.applied_migrations:
            plan = executor.migration_plan([target])
            if [(m.app_label, m.name, backwards) for m, backwards in plan] != [(*target, False)]:
                raise CommandError('Unexpected migration plan. Review before deploying.')
            executor.migrate([target], plan=plan)
        self.stdout.write('Attempt schema ready')
