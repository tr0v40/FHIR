from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("mobile_accounts", "0004_mobile_signup")]

    # Apenas o catálogo do histórico. A coluna existente já comporta a operação.
    operations = [
        migrations.SeparateDatabaseAndState(state_operations=[
            migrations.AlterField(
                model_name="mobileadminevent", name="operation",
                field=models.CharField("Operação", max_length=32, choices=[
                    ("approve", "Aprovar acesso mobile"),
                    ("reject", "Rejeitar solicitação mobile"),
                    ("block", "Bloquear acesso mobile"),
                    ("reactivate", "Reativar perfil mobile"),
                    ("revoke_sessions", "Revogar sessões mobile"),
                    ("export_operational", "Exportar CSV operacional"),
                    ("export_email", "Exportar CSV de e-mails autorizados"),
                    ("export_whatsapp", "Exportar CSV de WhatsApp autorizados"),
                    ("initialize", "Inicializar configuração"),
                    ("configure", "Alterar configuração"),
                    ("provision", "Criar usuário exclusivo Mobile"),
                ]),
            ),
        ]),
    ]
