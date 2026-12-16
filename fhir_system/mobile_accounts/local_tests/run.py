"""Única entrada para criação, uso e limpeza do banco local descartável."""

import argparse
from contextlib import closing, contextmanager
from getpass import getpass
import os
from pathlib import Path
import subprocess
import sys
import warnings


def require_local_postgres(port):
    # Recusar proxies e encaminhamentos de porta antes de enviar a credencial.
    if os.name != "nt":
        raise SystemExit("Esta configuração requer o PostgreSQL local do Windows.")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    command = r"""
        $ErrorActionPreference = 'Stop'
        $listeners = @(Get-NetTCPConnection -State Listen -LocalPort PORT_NUMBER |
            Where-Object { $_.LocalAddress -in @('127.0.0.1','0.0.0.0') })
        if ($listeners.Count -ne 1) { exit 1 }
        $owner = Get-Process -Id $listeners[0].OwningProcess
        if ($owner.ProcessName -ne 'postgres') { exit 1 }
    """
    result = subprocess.run(
        [str(powershell), "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
         "-Command", command.replace("PORT_NUMBER", port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if result.returncode:
        raise SystemExit("Não foi possível confirmar o processo PostgreSQL local. Conexão recusada.")


@contextmanager
def temporary_database(scope, password):
    import psycopg2
    from psycopg2 import sql

    name = scope.new_name()
    identifier = sql.Identifier(name)
    # Manutenção fora do Django, sem alias disponível para as suítes.
    with closing(psycopg2.connect(
        dbname=scope.MAINTENANCE, host=scope.HOST, port=scope.PORT, user=scope.ROLE,
        password=password, **scope.options(),
    )) as maintenance:
        maintenance.autocommit = True
        with maintenance.cursor() as cursor:
            started = scope.server_identity(cursor, scope.MAINTENANCE)
            # Sem IF NOT EXISTS. Só entrar no bloco de limpeza após CREATE bem-sucedido.
            cursor.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(
                identifier
            ))
            print(f"Banco temporário criado: {name}", flush=True)
            oid = scope.owned_oid(cursor, name)
            try:
                cursor.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(identifier))
                yield scope.Target(name, oid, started, password)
            finally:
                # Sem FORCE, sem derrubar conexões e sem excluir por prefixo.
                if (
                    scope.server_identity(cursor, scope.MAINTENANCE) != started
                    or scope.owned_oid(cursor, name) != oid
                ):
                    raise RuntimeError("Banco ou instância alterados. Limpeza recusada.")
                cursor.execute(sql.SQL("DROP DATABASE {}").format(identifier))
                print(f"Banco temporário removido: {name}", flush=True)


def main():
    if not sys.flags.isolated or not sys.stdin.isatty():
        raise SystemExit("Execute com python -I -B em um terminal interativo.")
    if (
        "DJANGO_SETTINGS_MODULE" in os.environ or "django.conf" in sys.modules
        or "fhir_system.settings" in sys.modules
    ):
        raise SystemExit("Abra uma sessão sem configuração Django prévia.")

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from mobile_accounts.local_tests.suites import SUITES
    from mobile_accounts.local_tests import scope

    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("suite", choices=tuple(SUITES))
    suite = parser.parse_args().suite
    scope.check_environment()
    require_local_postgres(scope.PORT)
    with warnings.catch_warnings():
        warnings.simplefilter("error", category=UserWarning)
        password = getpass(f"Senha do papel local exclusivo {scope.ROLE}: ")
    if not password:
        raise SystemExit("Senha ausente. Nenhuma conexão realizada.")

    with temporary_database(scope, password) as target, scope.activate(target):
        import django
        from django.db import connections

        try:
            django.setup()
            scope.validate_django()
            from django.core.management import call_command

            call_command(
                "test", *SUITES[suite], interactive=False, keepdb=False, parallel=1, verbosity=2
            )
        finally:
            connections.close_all()


if __name__ == "__main__":
    main()
