"""Run the complete local demo. Python 3.13+ and Node 22.12+ recommended."""
import argparse
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
LOGS = ROOT / "data" / "logs"


def command(args, cwd=ROOT, env=None):
    subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True)


def free_port(port):
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1", port)) != 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="Install local Python and Node dependencies")
    parser.add_argument("--database", choices=["sqlite", "postgres"], default="sqlite")
    parser.add_argument("--external-postgres", action="store_true",
                        help="Reuse the PostgreSQL server already running at 127.0.0.1:55432")
    args = parser.parse_args()
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    node = shutil.which("node")
    if not npm or not node:
        raise SystemExit("Install Node.js 22.12+ (or 24 LTS) and run this command again.")
    if args.setup:
        if not PYTHON.exists():
            command([sys.executable, "-m", "venv", ROOT / ".venv"])
        command([PYTHON, "-m", "pip", "install", "-r", "backend/requirements-dev.txt"])
        command([npm, "ci"], ROOT / "frontend")
        if args.database == "postgres" and not args.external_postgres:
            command([npm, "ci"], ROOT / "devtools")
    if not PYTHON.exists() or not (ROOT / "frontend/node_modules/vite").exists():
        raise SystemExit("Dependencies are missing. Run: python scripts/dev.py --setup")
    for port in (8000, 8001, 5173):
        if not free_port(port):
            raise SystemExit(f"Port {port} is already in use. Stop that service first; no processes were changed.")
    if args.database == "postgres" and not args.external_postgres and not free_port(55432):
        raise SystemExit("PostgreSQL is already on port 55432. Add --external-postgres to reuse it.")

    LOGS.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["DEMO_MODE"] = "true"
    env["BILLING_URL"] = "http://127.0.0.1:8001"
    if args.database == "sqlite":
        env["DATABASE_URL"] = "sqlite:///" + (ROOT / "data/orders.db").as_posix()
        env["BILLING_DATABASE_URL"] = "sqlite:///" + (ROOT / "data/billing.db").as_posix()
    else:
        base = "postgresql+psycopg://relay:relay-local-only@127.0.0.1:55432/"
        env["DATABASE_URL"], env["BILLING_DATABASE_URL"] = base + "relay_orders", base + "relay_billing"
    children, streams = [], []
    postgres = None

    def launch(name, argv, cwd):
        stream = (LOGS / (name + ".log")).open("w", encoding="utf-8")
        streams.append(stream)
        child = subprocess.Popen(
            [str(x) for x in argv], cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT,
            stdin=subprocess.PIPE,
            creationflags=(subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == "nt" else 0,
        )
        children.append(child)
        return child

    def wait_for(predicate, description):
        for _ in range(90):
            if any(p.poll() is not None for p in children):
                raise RuntimeError(f"A service exited during {description}. See data/logs.")
            if predicate():
                return
            time.sleep(0.5)
        raise RuntimeError(f"Timed out waiting for {description}. See data/logs.")

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def healthy(url):
        try:
            with opener.open(url, timeout=1) as response:
                return response.status == 200
        except OSError:
            return False

    def db_ready():
        result = subprocess.run(
            [str(PYTHON), "-c",
             "import os, psycopg; c=psycopg.connect(os.environ['DATABASE_URL'].replace('postgresql+psycopg:', 'postgresql:'), connect_timeout=2); c.close()"],
            env=env, capture_output=True, timeout=5, check=False,
        )
        return result.returncode == 0

    try:
        if args.database == "postgres":
            if not args.external_postgres:
                if not (ROOT / "devtools/node_modules/embedded-postgres").exists():
                    raise RuntimeError("Install the optional PostgreSQL runner with --setup --database postgres")
                postgres = launch("postgres", [node, "postgres.mjs"], ROOT / "devtools")
            wait_for(db_ready, "PostgreSQL databases")
        command([PYTHON, "-m", "app.seed"], ROOT / "backend", env)
        launch("billing", [PYTHON, "-m", "uvicorn", "app.billing:app", "--host", "127.0.0.1", "--port", "8001"], ROOT / "backend")
        wait_for(lambda: healthy("http://127.0.0.1:8001/health"), "billing")
        launch("api", [PYTHON, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"], ROOT / "backend")
        wait_for(lambda: healthy("http://127.0.0.1:8000/health"), "the orders API")
        launch("worker", [PYTHON, "-m", "app.worker"], ROOT / "backend")
        launch("web", [node, ROOT / "frontend/node_modules/vite/bin/vite.js",
                       "--host", "127.0.0.1", "--port", "5173", "--strictPort"], ROOT / "frontend")
        wait_for(lambda: healthy("http://127.0.0.1:5173"), "the web interface")
        print(f"\nRelay is running on {args.database.upper()}.", flush=True)
        print("Open http://127.0.0.1:5173", flush=True)
        print("API docs: http://127.0.0.1:8000/docs", flush=True)
        print("Admin: admin@relay.example / DemoAdmin123!", flush=True)
        print("Staff: staff@relay.example / DemoStaff123!", flush=True)
        print("Logs: data/logs. Ctrl+C stops these services and preserves data.\n", flush=True)
        while True:
            if any(p.poll() is not None for p in children):
                raise RuntimeError("A service exited. Check data/logs for the cause.")
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping Relay…")
    finally:
        for child in reversed(children):
            if child is postgres or child.poll() is not None:
                continue
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"],
                               capture_output=True, check=False)
            else:
                child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
        if postgres and postgres.poll() is None:
            try:
                postgres.stdin.write(b"stop\n")
                postgres.stdin.flush()
                postgres.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                postgres.terminate()
        for stream in streams:
            stream.close()


if __name__ == "__main__":
    main()
