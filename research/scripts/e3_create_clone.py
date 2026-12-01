"""Create an isolated clone from a read-only dump and start a local M1 backend."""
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from inventory_sources import ROOT, digest, publish

SOURCE = "done_team_db"
CLONE = "vnab_e3_db_20261127"
RUNTIME = ROOT / "research/data/e3_isolated_2026-11-27"
PSQL = 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'


def docker(*args, payload=None, env=None, timeout=120):
    result = subprocess.run(["docker", *args], input=payload, capture_output=True, env=env, timeout=timeout)
    if result.returncode:
        # Dump and restore diagnostics can contain source values. Keep them out of the user-facing output.
        raise RuntimeError(f"Docker {args[0]} failed (exit {result.returncode})")
    return result.stdout


def sql(container, content):
    if container not in {SOURCE, CLONE} or (container == SOURCE and not content.startswith(b"BEGIN READ ONLY;")):
        raise ValueError("Writes are permitted only in the isolated clone")
    return docker("exec", "-i", container, "sh", "-c", PSQL, payload=content)


def ports_free():
    for port in (55432, 3101):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError as exc:
                raise RuntimeError(f"Expected idle loopback port {port}") from exc


def fingerprints():
    query = (ROOT / "research/scripts/e3_snapshot_readonly.sql").read_bytes()
    result = sql(CLONE, query).decode("utf-8")
    values = dict(re.findall(r"(?m)^\s*(chunks|legal_documents|structured_lookup)\s+\|\s+([0-9a-f]{64})", result))
    cfg = json.loads((ROOT / "research/reports/e3_run_config_draft.json").read_text(encoding="utf-8"))
    if len(values) != 3 or any(cfg["retrieval_snapshot"][k] != v for k, v in values.items()):
        raise RuntimeError("Clone fingerprints differ from the approved preflight snapshot")
    return values


def wait_backend(proc):
    opener = build_opener(ProxyHandler({}))
    for _ in range(40):
        if proc.poll() is not None:
            raise RuntimeError("Node exited; inspect the private runtime stderr")
        try:
            with opener.open("http://127.0.0.1:3101/api/v1/health", timeout=2) as reply:
                if json.load(reply).get("data", {}).get("db") == "connected":
                    return
        except (URLError, OSError):
            pass
        time.sleep(.5)
    raise RuntimeError("Node health did not succeed")


def main():
    if RUNTIME.exists():
        raise RuntimeError("Runtime already exists; do not replace an existing clone")
    ports_free()
    source_image = docker("inspect", "--format", "{{.Image}}", SOURCE).decode().strip()
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", source_image):
        raise RuntimeError("Source PostgreSQL image identifier is unavailable")
    start = time.perf_counter()
    data = docker("exec", "-e", "PGOPTIONS=-c default_transaction_read_only=on", SOURCE, "sh", "-c",
                  'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner --no-acl '
                  '--exclude-table-data=public.qa_logs')
    if not data.startswith(b"PGDMP"):
        raise RuntimeError("Source dump does not have PostgreSQL custom archive format")
    env = {**os.environ, "POSTGRES_PASSWORD": secrets.token_urlsafe(30)}
    docker("run", "-d", "--name", CLONE, "--label", "vnab.scope=e3-dev-isolated",
           "-p", "127.0.0.1:55432:5432", "--env", "POSTGRES_PASSWORD",
           "--env", "POSTGRES_USER=e3_admin", "--env", "POSTGRES_DB=vnab_e3", source_image, env=env)
    for _ in range(60):
        try:
            docker("exec", CLONE, "pg_isready", "-h", "127.0.0.1", "-U", "e3_admin", "-d", "vnab_e3", timeout=5)
            break
        except RuntimeError:
            time.sleep(.5)
    else:
        raise RuntimeError("Clone PostgreSQL is unavailable")
    docker("exec", "-i", CLONE, "pg_restore", "-U", "e3_admin", "-d", "vnab_e3", "--no-owner", "--no-acl",
           "--exit-on-error", "--single-transaction", payload=data)
    values = fingerprints()
    password = secrets.token_hex(24)
    role = f"""CREATE ROLE e3_runner LOGIN PASSWORD '{password}';
GRANT CONNECT ON DATABASE vnab_e3 TO e3_runner;
GRANT USAGE ON SCHEMA public TO e3_runner;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO e3_runner;
GRANT INSERT ON public.qa_logs TO e3_runner;
GRANT USAGE ON SEQUENCE public.qa_logs_id_seq TO e3_runner;
"""
    sql(CLONE, role.encode())
    check = sql(CLONE, b"""SELECT current_database() = 'vnab_e3' AS clone_db,
    has_table_privilege('e3_runner','qa_logs','INSERT') AS log_insert,
    has_table_privilege('e3_runner','unit_mapping','INSERT,UPDATE,DELETE') AS mapping_write,
    (SELECT count(*) FROM qa_logs) AS initial_qa_logs;""").decode()
    if not re.search(r"(?m)^\s*t\s+\|\s+t\s+\|\s+f\s+\|\s+0\s*$", check):
        raise RuntimeError("Clone log permissions or empty-log verification failed")
    RUNTIME.mkdir(parents=True)
    node_env = {**os.environ, "DATABASE_URL": f"postgresql://e3_runner:{password}@127.0.0.1:55432/vnab_e3",
                "PORT": "3101", "NORMALIZE_VN": "true", "LOOKUP_NORMALIZE": "rule_based,modular_rag",
                "DEBUG_PROMPT_LOG": "0", "GEMINI_API_KEY": "disabled-for-offline-m1",
                "COHERE_API_KEY": "disabled-for-offline-m1"}
    for key in tuple(node_env):
        if key.startswith("PG") or key in {"NODE_OPTIONS", "DOTENV_CONFIG_PATH"}:
            del node_env[key]
    with (RUNTIME / "node.stdout.log").open("xb") as stdout, (RUNTIME / "node.stderr.log").open("xb") as stderr:
        proc = subprocess.Popen([shutil.which("node"), str(ROOT / "research/scripts/e3_m1_bootstrap.cjs")],
                                cwd=RUNTIME, env=node_env, stdout=stdout, stderr=stderr,
                                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    wait_backend(proc)
    cfg = json.loads((ROOT / "research/reports/e3_run_config_draft.json").read_text(encoding="utf-8"))
    cfg.update(models=["rule_based"], provider_approval_reference="M1 only; all outbound HTTP disabled",
               runtime_confirmation="Loopback clone verified; role can only log and read; prompt debug disabled",
               write_approval_reference="Vi authorized E3 clone qa_logs on 2026-11-27")
    bootstrap = ROOT / "research/scripts/e3_m1_bootstrap.cjs"
    cfg["implementation_sha256"][bootstrap.relative_to(ROOT).as_posix()] = digest(bootstrap.read_bytes())
    receipt = dict(clone=CLONE, image=source_image, snapshot_sha256=values,
                   dump_bytes=len(data), setup_seconds=time.perf_counter() - start, node_pid=proc.pid,
                   initial_qa_logs=0, clone_write_scope="qa_logs only", prompt_debug=False)
    publish(RUNTIME, {"m1_config.json": (json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode(),
                      "clone_receipt.json": (json.dumps(receipt, indent=2) + "\n").encode()})
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
