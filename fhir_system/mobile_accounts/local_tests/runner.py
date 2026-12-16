from django.core.exceptions import ImproperlyConfigured
from django.db import connections
from django.test.runner import DiscoverRunner

from mobile_accounts.isolated.runner import migrate_lab
from .scope import validate_django
from .suites import COUNTS, SUITES


class LocalRunner(DiscoverRunner):
    """O lançador possui o banco temporário. O Django só prepara suas tabelas."""

    def build_suite(self, test_labels=None, **kwargs):
        validate_django()
        labels = tuple(test_labels or ())
        suite_name = next((key for key, modules in SUITES.items() if modules == labels), None)
        if not suite_name or self.keepdb or self.parallel > 1:
            raise ImproperlyConfigured("Seleção ou modo de execução não permitido.")
        suite = super().build_suite(labels, **kwargs)
        if suite.countTestCases() != COUNTS[suite_name]:
            raise ImproperlyConfigured("Contagem de testes divergente. Confira os módulos da suíte.")
        return suite

    def setup_databases(self, **kwargs):
        target = validate_django()
        if set(kwargs["aliases"]) != {"default"}:
            raise ImproperlyConfigured("A suíte deve usar apenas o banco temporário.")
        # Primeiro auth, depois as migrations Django/DRF/mobile e syncdb de core.
        migrate_lab(verbosity=0)
        return target

    def teardown_databases(self, old_config, **kwargs):
        connections.close_all()
