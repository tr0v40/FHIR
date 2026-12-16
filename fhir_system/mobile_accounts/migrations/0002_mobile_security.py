import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("mobile_accounts", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="mobileuserprofile",
            name="verified_email_hash",
            field=models.CharField(blank=True, editable=False, max_length=64),
        ),
        migrations.CreateModel(
            name="MobileLoginWindow",
            fields=[
                ("key_hash", models.CharField(editable=False, max_length=64, primary_key=True, serialize=False)),
                ("attempts", models.PositiveIntegerField(default=0)),
                ("expires_at", models.DateTimeField(db_index=True)),
            ],
        ),
        migrations.CreateModel(
            name="MobileSession",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("token_hash", models.CharField(editable=False, max_length=64, unique=True)),
                ("device_hash", models.CharField(editable=False, max_length=64)),
                ("credentials_hash", models.CharField(editable=False, max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("profile", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="sessions", to="mobile_accounts.mobileuserprofile",
                )),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("profile", "device_hash"),
                        condition=models.Q(revoked_at__isnull=True),
                        name="mobile_session_per_device",
                    ),
                ],
            },
        ),
    ]
