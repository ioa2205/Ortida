"""Management command to run the automated social scraping and tiered AI mapping pipeline."""

from __future__ import annotations

from django.core.management.base import BaseCommand

from ortida.core import pipeline


class Command(BaseCommand):
    help = "Run multi-platform social collection, tiered Gemini Flash Lite / 3.8 routing, and graph mapping."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--platforms",
            default="telegram,instagram,youtube,tiktok,web",
            help="Comma-separated list of platforms to process.",
        )
        parser.add_argument(
            "--auto-map",
            action="store_true",
            default=False,
            help="Materialize discovered entities and connections directly into the preview graph.",
        )
        parser.add_argument(
            "--use-ai",
            action="store_true",
            default=False,
            help="Use Gemini Flash Lite / Flash 3.8 API routing when GEMINI_API_KEY is configured.",
        )
        parser.add_argument(
            "--max-primary",
            "--max-primary-calls",
            dest="max_primary",
            type=int,
            default=25,
            help="Maximum Gemini Flash Lite requests per run.",
        )
        parser.add_argument(
            "--max-fallback",
            "--max-fallback-calls",
            dest="max_fallback",
            type=int,
            default=10,
            help="Maximum Gemini Flash 3.8 complex/escalation requests per run.",
        )
        parser.add_argument(
            "--seed-expanded",
            "--seed-expanded-network",
            dest="seed_expanded",
            action="store_true",
            default=False,
            help="Seed expanded Uzbek creators, IT courses, educators, promo rings, and high-risk watch targets.",
        )

    def handle(self, *args, **options) -> None:
        if options["seed_expanded"]:
            seeded = pipeline.seed_expanded_network()
            self.stdout.write(
                f"Seeded expanded network: {seeded['profiles']} profiles, {seeded['targets']} targets, "
                f"{seeded['connections']} creator links, {seeded['target_connections']} target links.",
            )

        platforms = [p.strip() for p in options["platforms"].split(",") if p.strip()]
        run_log = pipeline.run_pipeline(
            platforms=platforms,
            auto_map=options["auto_map"] or options["seed_expanded"],
            use_ai=options["use_ai"],
            max_primary=max(0, options["max_primary"]),
            max_fallback=max(0, options["max_fallback"]),
            trigger="manual_cli",
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Pipeline {run_log.status}: ingested={run_log.posts_ingested}, "
                f"entities={run_log.entities_discovered}, connections={run_log.connections_mapped}, "
                f"high_risk={run_log.high_risk_flagged}, primary={run_log.primary_calls}, "
                f"fallback={run_log.fallback_calls}, cost=${run_log.total_cost_usd}",
            ),
        )
