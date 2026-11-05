from django.core.management.base import BaseCommand

from ortida.core.demo import seed_demo


class Command(BaseCommand):
    help = "Load clearly fictional synthetic examples idempotently; no real platform data."

    def add_arguments(self, parser):
        parser.add_argument("--creator-cohort", action="store_true", help="Expand the synthetic cohort to 20 creators.")

    def handle(self, *args, **options):
        result = seed_demo(creator_cohort=options["creator_cohort"])
        self.stdout.write(self.style.SUCCESS(f"Synthetic fixtures: {result['records']} records; created={result['created']}. No real access/approval claimed."))
