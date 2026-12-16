"""PostgreSQL 17 local. Somente o lançador chama estas operações explicitamente."""

import os
from pathlib import Path
import re
import secrets
import subprocess


BIN = Path(r"C:\Program Files\PostgreSQL\17\bin")
HOST = "127.0.0.1"
PORT = "55432"
OWNER = "telix_lab_admin"
DEV = "telix_mobile_dev"
TEST = "telix_mobile_test"
ROLES = {DEV: "telix_dev_app", TEST: "telix_test_app"}


def directory():
    if os.name != "nt" or not os.environ.get("LOCALAPPDATA"):
        raise RuntimeError("O laboratório requer um perfil local do Windows.")
    root = Path(os.environ["LOCALAPPDATA"]) / "TelixMobile" / "lab-pg17"
    if not root.is_absolute() or root.resolve() != root or (root / "data").resolve() != root / "data":
        raise RuntimeError("Diretório do laboratório inválido ou redirecionado.")
    return root


def identity(*, running):
    root = directory()
    data = root / "data"
    marker = (root / "cluster.id").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"telix_lab_[a-f0-9]{24}", marker):
        raise RuntimeError("Identificador de laboratório inválido.")
    if (data / "PG_VERSION").read_text(encoding="ascii").strip() != "17":
        raise RuntimeError("Versão de cluster inesperada.")
    if running:
        pid = (data / "postmaster.pid").read_text(encoding="mbcs").splitlines()
        if (
            len(pid) < 8 or not pid[0].isdigit() or Path(pid[1]).resolve() != data
            or pid[3] != PORT or pid[5] != HOST or pid[7].strip() != "ready"
        ):
            raise RuntimeError("O processo local não corresponde ao cluster mobile.")
        status = subprocess.run(
            [str(BIN / "pg_ctl.exe"), "status", "-D", data],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if status.returncode:
            raise RuntimeError("O cluster do laboratório não está em execução.")
    return marker


def _tool(name, *args):
    subprocess.run([str(BIN / (name + ".exe")), *args], check=True)


def manage(action):
    root = directory()
    data = root / "data"
    if action == "init":
        # Recusar também diretórios de inicializações parciais. Nunca reutilizar PGDATA.
        root.mkdir(parents=True, exist_ok=False)
        marker = "telix_lab_" + secrets.token_hex(12)
        _tool(
            "initdb", "-D", data, "-U", OWNER, "--pwprompt", "--auth=scram-sha-256",
            "--locale=C", "--encoding=UTF8", "--set", f"cluster_name={marker}",
            "--set", f"listen_addresses={HOST}", "--set", f"port={PORT}",
        )
        # Somente o arquivo gerado no novo diretório, nunca a instância do site.
        rules = [
            f"host postgres {OWNER} {HOST}/32 scram-sha-256",
            *(f"host {db} {role} {HOST}/32 scram-sha-256" for db, role in ROLES.items()),
            "host all all 0.0.0.0/0 reject",
            "host all all ::/0 reject",
        ]
        (data / "pg_hba.conf").write_text("\n".join(rules) + "\n", encoding="ascii")
        (root / "cluster.id").write_text(marker, encoding="ascii")
        return

    marker = identity(running=action != "start")
    if action == "start":
        _tool("pg_ctl", "start", "-D", data, "-l", root / "server.log", "-w")
    elif action == "stop":
        _tool("pg_ctl", "stop", "-D", data, "-m", "smart", "-w")
    elif action == "provision":
        _tool(
            "psql", "-X", "-W", "-h", HOST, "-p", PORT, "-U", OWNER, "-d", "postgres",
            "-v", "ON_ERROR_STOP=1", "-v", f"expected={marker}",
            "-f", Path(__file__).with_name("provision.sql"),
        )
