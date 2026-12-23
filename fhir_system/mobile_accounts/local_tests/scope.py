"""Destinos fixos. O Django só recebe o banco criado pelo processo atual."""

from contextlib import contextmanager
from dataclasses import dataclass, field
import os
import re
import secrets


HOST = "127.0.0.1"
PORT = "5432"
MAINTENANCE = "postgres"
ROLE = "telix_mobile_runner"
MODULE = "mobile_accounts.local_tests.config"
ENGINE = "mobile_accounts.local_tests.backend"
RUNNER = "mobile_accounts.local_tests.runner.LocalRunner"
_active = None


def check_environment():
    if any(key.upper().startswith("PG") for key in os.environ):
        raise RuntimeError("Há parâmetros externos da libpq. Use uma sessão limpa.")
    if os.environ.get("POSTGRES_PORT", PORT) != PORT:
        raise RuntimeError("Porta local divergente. Revise o destino antes de executar.")
    if os.environ.get("POSTGRES_DB", "").strip().casefold() == MAINTENANCE:
        raise RuntimeError("O banco de manutenção coincide com o banco de desenvolvimento.")


def new_name():
    check_environment()
    name = "test_telix_mobile_" + secrets.token_hex(16)
    if name == os.environ.get("POSTGRES_DB", "").strip().casefold():
        raise RuntimeError("Conflito com o banco de desenvolvimento.")
    return name


def options():
    return {
        "hostaddr": HOST, "connect_timeout": 5, "sslmode": "disable",
        "gssencmode": "disable", "options": "-c search_path=public",
        "application_name": "telix_mobile_functional_tests",
    }


@dataclass(frozen=True)
class Target:
    database: str
    oid: int
    server_start: object
    password: str = field(repr=False)
    schema: str = field(default="public", init=False)

    def parameters(self):
        return {
            "ENGINE": ENGINE, "NAME": self.database, "USER": ROLE, "PASSWORD": self.password,
            "HOST": HOST, "PORT": PORT, "CONN_MAX_AGE": 0, "OPTIONS": options(),
            "ATOMIC_REQUESTS": False, "AUTOCOMMIT": True, "CONN_HEALTH_CHECKS": False,
            "TIME_ZONE": None,
            "TEST": {
                "NAME": self.database, "MIRROR": None, "MIGRATE": True,
                "CHARSET": None, "COLLATION": None,
            },
        }


@contextmanager
def activate(target):
    global _active
    if (
        _active is not None or "DJANGO_SETTINGS_MODULE" in os.environ
        or not re.fullmatch(r"test_telix_mobile_[0-9a-f]{32}", target.database)
        or not target.oid or not target.password
    ):
        raise RuntimeError("Ativação recusada fora do executor de testes.")
    _active = target
    os.environ["DJANGO_SETTINGS_MODULE"] = MODULE
    try:
        yield
    finally:
        _active = None
        os.environ.pop("DJANGO_SETTINGS_MODULE", None)


def current():
    check_environment()
    if (
        _active is None or os.environ.get("DJANGO_SETTINGS_MODULE") != MODULE
        or _active.database == os.environ.get("POSTGRES_DB", "").strip().casefold()
    ):
        raise RuntimeError("Use o executor de testes mobile em um processo novo.")
    return _active


def validate_django():
    from django.conf import settings
    from django.db import connections, router

    target = current()
    if (
        settings.SETTINGS_MODULE != MODULE or settings.TEST_RUNNER != RUNNER
        or settings.DATABASE_ROUTERS or router.routers
        or set(settings.DATABASES) != {"default"} or set(connections.settings) != {"default"}
        or settings.MIGRATION_MODULES != {"core": None}
    ):
        raise RuntimeError("Configuração, alias ou router não autorizado.")
    for config in (settings.DATABASES["default"], connections.settings["default"]):
        validate_config(target, config)
    return target


def validate_config(target, config):
    # Incluir os padrões do Django 5.1 para rejeitar também chaves extras.
    if config != target.parameters():
        raise RuntimeError("A conexão não corresponde ao banco temporário.")


def server_identity(cursor, database):
    cursor.execute(
        "SELECT current_database(), current_user, host(inet_server_addr()), inet_server_port(), "
        "current_setting('server_version_num')::int / 10000, pg_is_in_recovery(), "
        "rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, "
        "pg_postmaster_start_time() FROM pg_catalog.pg_roles WHERE rolname = current_user"
    )
    row = cursor.fetchone()
    if not row or row[:-1] != (
        database, ROLE, HOST, int(PORT), 17, False, False, True, False, False, False,
    ):
        raise RuntimeError("Instância, banco ou privilégios do papel não autorizados.")
    return row[-1]


def owned_oid(cursor, name):
    cursor.execute(
        "SELECT oid FROM pg_catalog.pg_database WHERE datname = %s "
        "AND datdba = (SELECT oid FROM pg_catalog.pg_roles WHERE rolname = current_user) "
        "AND NOT datistemplate",
        [name],
    )
    row = cursor.fetchone()
    if not row:
        raise RuntimeError("Não foi possível confirmar a identidade do banco temporário.")
    return row[0]
