import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("mobile_accounts", "0003_mobile_administration")]

    operations = [
        migrations.AddField(
            model_name="mobileuserprofile",
            name="mobile_email",
            field=models.EmailField(editable=False, max_length=254, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="mobileuserprofile",
            name="mobile_password_hash",
            field=models.CharField(blank=True, editable=False, max_length=128),
        ),
        migrations.AddField(
            model_name="mobileuserprofile",
            name="public_signup",
            field=models.BooleanField(default=False, editable=False),
        ),
        migrations.AddConstraint(
            model_name="mobileuserprofile",
            constraint=models.UniqueConstraint(
                fields=("phone",), condition=models.Q(mobile_email__isnull=False),
                name="mobile_signup_phone_unique",
            ),
        ),
        migrations.CreateModel(
            name="MobileChallenge",
            fields=[
                ("id", models.BigAutoField(
                    auto_created=True, primary_key=True, serialize=False, verbose_name="ID",
                )),
                ("purpose", models.CharField(
                    choices=[("verify", "Confirmação de e-mail"), ("reset", "Recuperação de senha")],
                    max_length=10,
                )),
                ("token_hash", models.CharField(editable=False, max_length=64)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("failures", models.PositiveSmallIntegerField(default=0)),
                ("profile", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="challenges", to="mobile_accounts.mobileuserprofile",
                )),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("profile", "purpose"), name="mobile_challenge_per_purpose",
                    ),
                ],
            },
        ),
    ]
