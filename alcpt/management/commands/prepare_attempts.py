from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


class Command(BaseCommand):
    help = 'Apply only the reviewed attempt and grade-default migrations on an existing database.'

    def handle(self, **options):
        executor = MigrationExecutor(connection)
        reviewed = [
            ('alcpt', '0032_exam_attempt'),
            ('alcpt', '0033_alter_student_grade'),
        ]
        pending = [key for key in reviewed if key not in executor.loader.applied_migrations]
        if pending:
            target = reviewed[-1]
            plan = executor.migration_plan([target])
            if [(m.app_label, m.name, backwards) for m, backwards in plan] != [(*key, False) for key in pending]:
                raise CommandError('Unexpected migration plan. Review before deploying.')
            executor.migrate([target], plan=plan)
        self.stdout.write('Attempt schema ready')
