import re

from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import connection, connections
from django.test.runner import DiscoverRunner

from .cluster import TEST
from .runtime import BASE_TESTS, SUITES, current


def migrate_lab(verbosity=1):
    # O syncdb do core cria a FK LoginSecurity -> auth_user; criar auth primeiro.
    call_command("migrate", "auth", interactive=False, verbosity=verbosity)
    call_command("migrate", run_syncdb=True, interactive=False, verbosity=verbosity)


class MobileRunner(DiscoverRunner):
    """Um esquema novo por execução. Nunca criar, reutilizar ou excluir bancos."""

    def build_suite(self, test_labels=None, **kwargs):
        labels = tuple(test_labels or ())
        if labels not in SUITES.values():
            raise ImproperlyConfigured("Seleção fora das suítes mobile.")
        suite = super().build_suite(labels, **kwargs)
        if labels == BASE_TESTS and suite.countTestCases() != 50:
            raise ImproperlyConfigured("A seleção das Etapas 02 e 03 deve carregar 50 testes.")
        return suite

    def setup_databases(self, **kwargs):
        scope = current()
        if (
            scope.database != TEST or not re.fullmatch(r"tm_[0-9a-f]{32}", scope.schema)
            or self.keepdb or self.parallel > 1 or set(kwargs["aliases"]) != {"default"}
        ):
            raise ImproperlyConfigured("Execução fora da suíte isolada.")
        schema = connection.ops.quote_name(scope.schema)
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE SCHEMA {schema}")
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_schema()")
                if cursor.fetchone() != (scope.schema,):
                    raise ImproperlyConfigured("Esquema de testes inesperado.")
            migrate_lab(verbosity=0)
        except BaseException:
            self.teardown_databases(scope)
            raise
        return scope

    def teardown_databases(self, old_config, **kwargs):
        if old_config is not current() or old_config.database != TEST:
            raise ImproperlyConfigured("Limpeza fora do laboratório recusada.")
        connections.close_all()
        try:
            with connection.cursor() as cursor:
                schema = connection.ops.quote_name(old_config.schema)
                cursor.execute(f"DROP SCHEMA {schema} CASCADE")
        finally:
            connections.close_all()
