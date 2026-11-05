from django.core.management.base import BaseCommand

from ortida.core.demo import seed_demo


class Command(BaseCommand):
    help = "Load clearly fictional synthetic examples idempotently; no real platform data."

    def handle(self, *args, **options):
        result = seed_demo()
        self.stdout.write(self.style.SUCCESS(f"Synthetic fixtures: {result['records']} records; created={result['created']}. No real access/approval claimed."))
