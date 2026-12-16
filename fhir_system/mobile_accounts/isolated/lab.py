"""Entrada explícita do laboratório. Não usa manage.py nem repassa argumentos livres."""

import argparse
from getpass import getpass
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path
import sys
import warnings


PROJECT = Path(__file__).resolve().parents[2]
CLUSTER_ACTIONS = ("init", "start", "provision", "stop")
DEPENDENCIES = {
    "Django": "5.1.5", "djangorestframework": "3.16.1", "django-jazzmin": "3.0.1",
    "psycopg2-binary": "2.9.10", "pycountry": "24.6.1", "Pillow": "11.1.0",
    "tzdata": "2025.1",
    "asgiref": "3.8.1", "sqlparse": "0.5.3", "typing-extensions": "4.12.2",
}


def preflight(bin_dir):
    failures = []
    for name in ("initdb", "postgres", "psql", "pg_ctl"):
        if not (bin_dir / (name + ".exe")).is_file():
            failures.append(name)
    for package, expected in DEPENDENCIES.items():
        try:
            if version(package) != expected:
                failures.append(package)
        except PackageNotFoundError:
            failures.append(package)
    if failures:
        raise SystemExit("Ausente ou versão divergente: " + ", ".join(failures))
    print("Executáveis e metadados das dependências encontrados. Nenhuma conexão realizada.")


def main():
    if not sys.flags.isolated:
        raise SystemExit("Use python -I -B para ignorar caminhos e variáveis Python externos.")
    if (
        "DJANGO_SETTINGS_MODULE" in os.environ or "django.conf" in sys.modules
        or "fhir_system.settings" in sys.modules
    ):
        raise SystemExit("Inicie um processo sem configuração Django anterior.")
    # Remover parâmetros da libpq, inclusive redirecionamento por serviço e hostaddr.
    for name in tuple(os.environ):
        if name.upper().startswith("PG") or name.upper() in ("DATABASE_URL", "DJANGO_CONFIGURATION"):
            del os.environ[name]
    sys.path.insert(0, str(PROJECT))
    from mobile_accounts.isolated import cluster, runtime

    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=(
        "preflight", *CLUSTER_ACTIONS, "check", "plan", "migrate", *runtime.SUITES,
    ))
    action = parser.parse_args().action
    if action == "preflight":
        return preflight(cluster.BIN)
    if not sys.stdin.isatty():
        raise SystemExit("Use um terminal interativo local.")
    if action in CLUSTER_ACTIONS:
        os.environ["PGPASSFILE"] = os.devnull
        return cluster.manage(action)

    preflight(cluster.BIN)
    marker = cluster.identity(running=True)
    testing = action in runtime.SUITES
    database = cluster.TEST if testing else cluster.DEV
    with warnings.catch_warnings():
        warnings.simplefilter("error", category=UserWarning)
        password = getpass(f"Senha exclusiva de {cluster.ROLES[database]} para {database}: ")
    runtime.activate(testing, marker, password)
    import django

    django.setup()
    from django.core.management import call_command
    from django.db import connections
    from mobile_accounts.isolated.runner import migrate_lab

    try:
        if testing:
            call_command(
                "test", *runtime.SUITES[action], interactive=False, verbosity=2,
                parallel=1, keepdb=False,
            )
        elif action == "check":
            call_command("check", databases=["default"])
            call_command("makemigrations", "mobile_accounts", dry_run=True, check_changes=True,
                         interactive=False, verbosity=2)
        elif action == "plan":
            call_command("migrate", "mobile_accounts", plan=True, interactive=False)
        elif action == "migrate":
            migrate_lab()
            call_command("showmigrations", "mobile_accounts")
    finally:
        connections.close_all()


if __name__ == "__main__":
    main()
