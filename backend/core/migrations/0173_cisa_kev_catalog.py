import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0172_view_compliance_assessment_full_permission"),
    ]

    operations = [
        migrations.CreateModel(
            name="CisaKevEntry",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Created at")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Updated at")),
                ("is_published", models.BooleanField(default=True, verbose_name="published")),
                (
                    "cve_id",
                    models.CharField(db_index=True, max_length=32, unique=True, verbose_name="CVE ID"),
                ),
                (
                    "vendor_project",
                    models.CharField(blank=True, default="", max_length=255, verbose_name="Vendor/project"),
                ),
                (
                    "product",
                    models.CharField(blank=True, default="", max_length=255, verbose_name="Product"),
                ),
                (
                    "vulnerability_name",
                    models.CharField(blank=True, default="", max_length=500, verbose_name="Vulnerability name"),
                ),
                (
                    "short_description",
                    models.TextField(blank=True, default="", verbose_name="Short description"),
                ),
                (
                    "required_action",
                    models.TextField(blank=True, default="", verbose_name="Required action"),
                ),
                (
                    "date_added",
                    models.DateField(blank=True, db_index=True, null=True, verbose_name="Date added"),
                ),
                (
                    "due_date",
                    models.DateField(blank=True, db_index=True, null=True, verbose_name="Due date"),
                ),
                (
                    "known_ransomware_campaign_use",
                    models.CharField(
                        blank=True,
                        db_index=True,
                        default="",
                        max_length=64,
                        verbose_name="Known ransomware campaign use",
                    ),
                ),
                ("notes", models.TextField(blank=True, default="", verbose_name="Notes")),
                ("cwes", models.JSONField(blank=True, default=list, verbose_name="CWEs")),
                (
                    "source_url",
                    models.URLField(blank=True, default="", max_length=1000, verbose_name="Source URL"),
                ),
                ("first_seen_at", models.DateTimeField(verbose_name="First seen at")),
                ("last_seen_at", models.DateTimeField(verbose_name="Last seen at")),
            ],
            options={
                "verbose_name": "CISA KEV entry",
                "verbose_name_plural": "CISA KEV entries",
                "ordering": ["-date_added", "cve_id"],
            },
        ),
        migrations.CreateModel(
            name="CisaKevSyncState",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Created at")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Updated at")),
                ("is_published", models.BooleanField(default=True, verbose_name="published")),
                ("synced_at", models.DateTimeField(blank=True, null=True, verbose_name="Synced at")),
                (
                    "catalog_version",
                    models.CharField(blank=True, default="", max_length=128, verbose_name="Catalog version"),
                ),
                ("date_released", models.DateTimeField(blank=True, null=True, verbose_name="Date released")),
                ("total_received", models.PositiveIntegerField(default=0)),
                ("created_count", models.PositiveIntegerField(default=0)),
                ("updated_count", models.PositiveIntegerField(default=0)),
                ("unchanged_count", models.PositiveIntegerField(default=0)),
                ("error_count", models.PositiveIntegerField(default=0)),
                ("error_message", models.TextField(blank=True, default="")),
            ],
            options={
                "verbose_name": "CISA KEV sync state",
                "verbose_name_plural": "CISA KEV sync states",
                "ordering": ["-synced_at", "-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="cisakeventry",
            index=models.Index(fields=["vendor_project"], name="core_cisake_vendor__9b8069_idx"),
        ),
        migrations.AddIndex(
            model_name="cisakeventry",
            index=models.Index(fields=["product"], name="core_cisake_product_ae1c65_idx"),
        ),
        migrations.AddIndex(
            model_name="cisakeventry",
            index=models.Index(
                fields=["known_ransomware_campaign_use"],
                name="core_cisake_known_r_7a40d1_idx",
            ),
        ),
    ]
