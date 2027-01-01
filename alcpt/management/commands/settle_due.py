from django.core.management.base import BaseCommand

from alcpt.settlement import settle_due


class Command(BaseCommand):
    help = 'Settle expired versioned attempts without regrading or touching legacy sheets.'

    def handle(self, **options):
        self.stdout.write(f'Settled {settle_due()} sheets')
