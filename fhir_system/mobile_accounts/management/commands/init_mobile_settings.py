from django.core.management.base import BaseCommand

from mobile_accounts.administration import initialize_settings


class Command(BaseCommand):
    help = "Cria a configuração inicial restrita do Telix Mobile se ainda não existir."
    requires_migrations_checks = True

    def handle(self, *args, **options):
        if initialize_settings():
            self.stdout.write("Configuração mobile inicializada.")
        else:
            self.stdout.write("Configuração mobile já existente e preservada.")
