import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


PROFILE_OPERATIONS = [
    ("approve", "Aprovar acesso mobile"),
    ("reject", "Rejeitar solicitação mobile"),
    ("block", "Bloquear acesso mobile"),
    ("reactivate", "Reativar perfil mobile"),
    ("revoke_sessions", "Revogar sessões mobile"),
    ("export_operational", "Exportar CSV operacional"),
    ("export_email", "Exportar CSV de e-mails autorizados"),
    ("export_whatsapp", "Exportar CSV de WhatsApp autorizados"),
]


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("mobile_accounts", "0002_mobile_security"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="mobileuserprofile",
            options={
                "ordering": ["-created_at"],
                "verbose_name": "Usuário Telix Mobile",
                "verbose_name_plural": "Usuários Telix Mobile",
                "permissions": [
                    (f"{op}_mobileuserprofile", label) for op, label in PROFILE_OPERATIONS
                ],
            },
        ),
        migrations.AddField(
            model_name="mobileaccesssettings",
            name="updated_by",
            field=models.ForeignKey(
                editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="+", to=settings.AUTH_USER_MODEL, verbose_name="Alterado por",
            ),
        ),
        migrations.AddField(
            model_name="mobileuserprofile",
            name="status_before_block",
            field=models.CharField(
                blank=True, editable=False, max_length=20,
                choices=[
                    ("PENDING", "Aguardando aprovação"), ("APPROVED", "Aprovado"),
                    ("REJECTED", "Recusado"), ("BLOCKED", "Bloqueado"),
                ],
            ),
        ),
        migrations.CreateModel(
            name="MobileAdminEvent",
            fields=[
                ("id", models.BigAutoField(
                    auto_created=True, primary_key=True, serialize=False, verbose_name="ID",
                )),
                ("operation", models.CharField(
                    verbose_name="Operação", max_length=32, choices=PROFILE_OPERATIONS + [
                        ("initialize", "Inicializar configuração"),
                        ("configure", "Alterar configuração"),
                    ],
                )),
                ("actor", models.ForeignKey(
                    null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="+", to=settings.AUTH_USER_MODEL, verbose_name="Responsável",
                )),
                ("affected_user", models.ForeignKey(
                    null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+",
                    to=settings.AUTH_USER_MODEL, verbose_name="Usuário afetado",
                )),
                ("previous_state", models.JSONField(verbose_name="Estado anterior")),
                ("new_state", models.JSONField(verbose_name="Novo estado")),
                ("reason", models.CharField(max_length=300, verbose_name="Motivo")),
                ("created_at", models.DateTimeField(
                    auto_now_add=True, db_index=True, verbose_name="Data e horário",
                )),
            ],
            options={
                "verbose_name": "Evento administrativo mobile",
                "verbose_name_plural": "Histórico administrativo mobile",
                "ordering": ["-created_at", "-pk"],
                "default_permissions": ("view",),
            },
        ),
    ]
