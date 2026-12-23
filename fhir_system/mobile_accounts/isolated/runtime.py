"""Escopo do lançador, compartilhado com as threads de teste no mesmo processo."""

from dataclasses import dataclass, field
import os
import secrets

from .cluster import DEV, HOST, PORT, ROLES, TEST


SETTINGS = "mobile_accounts.isolated.settings"
ENGINE = "mobile_accounts.isolated.backend"
BASE_TESTS = (
    "api.mobile.tests", "api.mobile.test_settings",
    "mobile_accounts.tests", "mobile_accounts.test_administration",
)
REGRESSION = ("mobile_accounts.isolated.regression",)
SUITES = {"test50": BASE_TESTS, "regression": REGRESSION, "all": BASE_TESTS + REGRESSION}
_current = None


@dataclass(frozen=True)
class Scope:
    database: str
    schema: str
    marker: str
    password: str = field(repr=False)

    def parameters(self):
        return {
            "ENGINE": ENGINE,
            "NAME": self.database,
            "USER": ROLES[self.database],
            "PASSWORD": self.password,
            "HOST": HOST,
            "PORT": PORT,
            "CONN_MAX_AGE": 0,
            "OPTIONS": {
                "hostaddr": HOST, "connect_timeout": 5, "sslmode": "disable",
                "gssencmode": "disable", "options": f"-c search_path={self.schema}",
            },
            "TEST": {"NAME": TEST, "MIGRATE": True, "MIRROR": None},
        }


def activate(testing, marker, password):
    global _current
    if _current is not None or not password or os.environ.get("DJANGO_SETTINGS_MODULE"):
        raise RuntimeError("Contexto de execução inválido.")
    database = TEST if testing else DEV
    schema = "tm_" + secrets.token_hex(16) if testing else "public"
    _current = Scope(database, schema, marker, password)
    os.environ["DJANGO_SETTINGS_MODULE"] = SETTINGS


def current():
    if _current is None or os.environ.get("DJANGO_SETTINGS_MODULE") != SETTINGS:
        raise RuntimeError("Use exclusivamente o lançador do laboratório mobile.")
    return _current


def validate(scope, databases, routers, alias, config):
    expected = scope.parameters()
    if (
        alias != "default" or set(databases) != {"default"} or routers
        or any(name.upper().startswith("PG") for name in os.environ)
    ):
        raise RuntimeError("Alias, roteador ou ambiente PostgreSQL não permitido.")
    for actual in (databases["default"], config):
        for key, value in expected.items():
            if key == "TEST":
                if any(actual[key].get(k) != v for k, v in value.items()):
                    raise RuntimeError("Destino de testes não permitido.")
            elif actual.get(key) != value:
                raise RuntimeError("Conexão fora do laboratório mobile.")
