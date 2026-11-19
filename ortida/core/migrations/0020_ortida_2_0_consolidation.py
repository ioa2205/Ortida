# Clean Ortida 2.0 consolidation migration (SQLite + PostgreSQL safe)

import uuid

import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0019_connection_review_state"),
    ]

    operations = [
        # 1. Detach FK on surviving AIUsageLog table and break Assertion <-> AssertionRevision cycle
        migrations.RemoveField(
            model_name="aiusagelog",
            name="inference",
        ),
        migrations.RemoveField(
            model_name="assertion",
            name="current_revision",
        ),
        # 2. Drop retired synthetic & redundant preview tables in leaf-to-root dependency order
        migrations.DeleteModel(name="CreatorPreviewCandidate"),
        migrations.DeleteModel(name="CreatorPreviewCheck"),
        migrations.DeleteModel(name="CreatorPreviewLead"),
        migrations.DeleteModel(name="CreatorPreviewInference"),
        migrations.DeleteModel(name="OutboxEvent"),
        migrations.DeleteModel(name="PublicationClock"),
        migrations.DeleteModel(name="AuditEvent"),
        migrations.DeleteModel(name="Citation"),
        migrations.DeleteModel(name="ReviewDecision"),
        migrations.DeleteModel(name="DatasetPublication"),
        migrations.DeleteModel(name="CorrectionCase"),
        migrations.DeleteModel(name="AssertionRevision"),
        migrations.DeleteModel(name="Assertion"),
        migrations.DeleteModel(name="EvidenceAsset"),
        migrations.DeleteModel(name="SourceItem"),
        migrations.DeleteModel(name="SourcePolicy"),
        migrations.DeleteModel(name="AccountAttribution"),
        migrations.DeleteModel(name="SocialAccount"),
        migrations.DeleteModel(name="Alias"),
        migrations.DeleteModel(name="RegistryIdentifier"),
        migrations.DeleteModel(name="IdentityMerge"),
        migrations.DeleteModel(name="CoverageWindow"),
        migrations.DeleteModel(name="Entity"),
        # 3. Additive consumer & journalist fields on surviving real tables
        migrations.AddField(
            model_name="creatorpreviewtarget",
            name="sector",
            field=models.CharField(
                choices=[
                    ("real_estate", "Real estate & developers"),
                    ("fintech", "Fintech, banks & finance"),
                    ("edtech", "Education & courses"),
                    ("retail", "Retail & delivery"),
                    ("telecom", "Telecom & digital"),
                    ("auto_travel", "Auto & travel"),
                    ("food", "Food & hospitality"),
                    ("beauty", "Beauty & consumer goods"),
                    ("media", "Media, events & agencies"),
                    ("other", "Other"),
                ],
                db_index=True,
                default="other",
                max_length=24,
            ),
        ),
        migrations.AddField(
            model_name="creatorpreviewtarget",
            name="merged_into",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="merged_aliases",
                to="core.creatorpreviewtarget",
            ),
        ),
        migrations.AddField(
            model_name="creatorpreviewconnection",
            name="summary_uz",
            field=models.TextField(blank=True, max_length=1200),
        ),
        migrations.AddField(
            model_name="creatorpreviewconnection",
            name="summary_ru",
            field=models.TextField(blank=True, max_length=1200),
        ),
        migrations.AddField(
            model_name="creatorpreviewconnection",
            name="summary_en",
            field=models.TextField(blank=True, max_length=1200),
        ),
        migrations.AddField(
            model_name="creatorpreviewconnection",
            name="promo_code",
            field=models.CharField(blank=True, db_index=True, max_length=64),
        ),
        migrations.AddField(
            model_name="creatorpreviewconnection",
            name="source_status_changed_at",
            field=models.DateTimeField(blank=True, db_index=True, null=True),
        ),
        migrations.AddField(
            model_name="targetconnection",
            name="summary_uz",
            field=models.TextField(blank=True, max_length=1200),
        ),
        migrations.AddField(
            model_name="targetconnection",
            name="summary_ru",
            field=models.TextField(blank=True, max_length=1200),
        ),
        migrations.AddField(
            model_name="targetconnection",
            name="summary_en",
            field=models.TextField(blank=True, max_length=1200),
        ),
        migrations.AddField(
            model_name="targetconnection",
            name="promo_code",
            field=models.CharField(blank=True, db_index=True, max_length=64),
        ),
        migrations.AddField(
            model_name="targetconnection",
            name="source_status_changed_at",
            field=models.DateTimeField(blank=True, db_index=True, null=True),
        ),
        migrations.AlterField(
            model_name="analyticsevent",
            name="locale",
            field=models.CharField(default="uz", max_length=8),
        ),
        migrations.AlterField(
            model_name="creatorpreviewconnection",
            name="provenance",
            field=models.CharField(
                choices=[
                    ("human", "Human research"),
                    ("seed", "Seed data"),
                    ("rules", "Rules"),
                    ("model", "Model"),
                    ("tip", "Public submission"),
                ],
                default="model",
                max_length=8,
            ),
        ),
        migrations.AlterField(
            model_name="targetconnection",
            name="provenance",
            field=models.CharField(
                choices=[
                    ("human", "Human research"),
                    ("seed", "Seed data"),
                    ("rules", "Rules"),
                    ("model", "Model"),
                    ("tip", "Public submission"),
                ],
                default="model",
                max_length=8,
            ),
        ),
        # 4. Community tips and official responses
        migrations.CreateModel(
            name="PublicSubmission",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("source_url", models.URLField(max_length=500, validators=[django.core.validators.URLValidator(schemes=["https"])])),
                ("creator_hint", models.CharField(blank=True, max_length=120)),
                ("brand_hint", models.CharField(blank=True, max_length=120)),
                ("note", models.TextField(blank=True, max_length=1000)),
                ("session_hash", models.CharField(db_index=True, max_length=64)),
                ("status", models.CharField(choices=[("pending", "Pending review"), ("converted", "Added to archive"), ("dismissed", "Dismissed")], db_index=True, default="pending", max_length=16)),
                ("reviewed_by", models.CharField(blank=True, max_length=120)),
                ("created_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="RecordResponse",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("kind", models.CharField(choices=[("correction", "Correction report"), ("official_reply", "Official response")], default="correction", max_length=20)),
                ("author_name", models.CharField(blank=True, max_length=120)),
                ("author_role", models.CharField(blank=True, max_length=120)),
                ("body", models.TextField(max_length=2000)),
                ("evidence_url", models.URLField(blank=True, max_length=500, validators=[django.core.validators.URLValidator(schemes=["https"])])),
                ("session_hash", models.CharField(db_index=True, max_length=64)),
                ("status", models.CharField(choices=[("pending", "Pending review"), ("published", "Published"), ("rejected", "Rejected")], db_index=True, default="pending", max_length=16)),
                ("reviewed_by", models.CharField(blank=True, max_length=120)),
                ("created_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("published_at", models.DateTimeField(blank=True, null=True)),
                ("creator_connection", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="responses", to="core.creatorpreviewconnection")),
                ("target_connection", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="responses", to="core.targetconnection")),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
