"""
Project Oracle — One-Click Local Development Launcher (Stage 8.1).

Validates local configuration without printing secrets, checks port availability
and avoids duplicate processes, starts the FastAPI backend (waiting cleanly for
the ~49s cold CPU model + AuraDB initialization) and Vite frontend, opens the
browser, and supports graceful Ctrl+C shutdown of spawned processes only.

Does NOT start Neo4j Desktop, Colab, vLLM/Qwen, Docker, or require admin rights.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

ROOT_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT_DIR / "frontend"
VENV_PYTHON = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 8000
FRONTEND_HOST = "127.0.0.1"
FRONTEND_PORT = 5173


def _is_port_open(host: str, port: int, timeout: float = 0.8) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def _http_get_json(url: str, timeout: float = 4.0) -> tuple[int, dict[str, object] | None]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(body)
            except json.JSONDecodeError:
                return resp.status, None
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        try:
            return err.code, json.loads(body)
        except json.JSONDecodeError:
            return err.code, None
    except Exception:
        return 0, None


def _http_get_ok(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= resp.status < 400
    except Exception:
        return False


def _read_env_keys(env_path: Path) -> set[str]:
    keys: set[str] = set()
    if not env_path.is_file():
        return keys
    for raw_line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() and v.strip():
            keys.add(k.strip())
    return keys


def validate_environment() -> bool:
    """Validate backend/frontend prerequisites without ever displaying credential values."""
    print("[oracle] Validating local workspace prerequisites...")
    ok = True

    if not VENV_PYTHON.is_file():
        print(f"[ERROR] Python virtualenv interpreter missing: {VENV_PYTHON}")
        ok = False
    else:
        print(f"[OK] Python venv: {VENV_PYTHON}")

    env_file = ROOT_DIR / ".env"
    env_keys = _read_env_keys(env_file) | {k for k, v in os.environ.items() if v.strip()}
    required_backend_vars = ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE")
    missing_vars = [k for k in required_backend_vars if k not in env_keys]
    if missing_vars:
        print(f"[WARN] Missing Neo4j configuration keys (not printed): {', '.join(missing_vars)}")
    else:
        print("[OK] Backend AuraDB configuration keys present (values redacted).")

    if not (FRONTEND_DIR / "package.json").is_file():
        print(f"[ERROR] Frontend directory missing package.json: {FRONTEND_DIR}")
        ok = False
    elif not (FRONTEND_DIR / "node_modules").is_dir():
        print(f"[ERROR] Frontend dependencies missing; run 'npm ci' inside {FRONTEND_DIR}")
        ok = False
    else:
        print("[OK] Frontend workspace and node_modules verified.")

    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        print("[ERROR] npm executable not found on PATH.")
        ok = False
    else:
        print(f"[OK] npm available: {npm_cmd}")

    frontend_env = FRONTEND_DIR / ".env.local"
    if not frontend_env.is_file():
        frontend_env.write_text(
            "VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1\n"
            "VITE_APP_MODE=local_integration\n"
            "VITE_API_TIMEOUT_MS=30000\n",
            encoding="utf-8",
        )
        print("[OK] Created default frontend/.env.local for local_integration mode.")
    else:
        print("[OK] frontend/.env.local detected.")

    return ok


def _terminate_tree(proc: subprocess.Popen[bytes] | subprocess.Popen[str], label: str) -> None:
    if proc.poll() is not None:
        return
    print(f"[oracle] Stopping {label} (PID {proc.pid})...")
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            proc.terminate()
            proc.wait(timeout=8)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch Project Oracle backend + frontend locally.")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the system browser.")
    parser.add_argument("--backend-timeout", type=int, default=180, help="Seconds to wait for backend readiness.")
    args = parser.parse_args()

    if not validate_environment():
        return 1

    spawned: list[tuple[str, subprocess.Popen[str]]] = []

    def _handle_signal(_signum: int, _frame: object) -> None:
        print("\n[oracle] Shutdown requested. Cleaning up spawned processes...")
        for name, p in reversed(spawned):
            _terminate_tree(p, name)
        sys.exit(0)

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    try:
        # 1. Start or reuse FastAPI backend
        backend_url = f"http://{BACKEND_HOST}:{BACKEND_PORT}"
        if _is_port_open(BACKEND_HOST, BACKEND_PORT):
            st, health = _http_get_json(f"{backend_url}/api/v1/health", timeout=3.0)
            if st == 200 and isinstance(health, dict) and health.get("service") == "project-oracle-api":
                print(f"[OK] Reusing running Project Oracle API at {backend_url} (version {health.get('version')}).")
            else:
                print(f"[ERROR] Port {BACKEND_PORT} is occupied by another process (HTTP {st}). Free the port and retry.")
                return 1
        else:
            print(f"[oracle] Starting FastAPI backend on {backend_url} (cold CPU model + AuraDB warmup takes ~45-120s)...", flush=True)
            backend_log = (ROOT_DIR / "oracle_backend.log").open("w", encoding="utf-8")
            backend_proc = subprocess.Popen(
                [str(VENV_PYTHON), "-m", "uvicorn", "src.api.main:app", "--host", BACKEND_HOST, "--port", str(BACKEND_PORT)],
                cwd=str(ROOT_DIR),
                stdin=subprocess.DEVNULL,
                stdout=backend_log,
                stderr=subprocess.STDOUT,
                text=True,
            )
            spawned.append(("FastAPI backend", backend_proc))

            deadline = time.time() + max(15, args.backend_timeout)
            started_wait = time.time()
            last_log_tick = 0
            healthy = False
            while time.time() < deadline:
                if backend_proc.poll() is not None:
                    print(f"[ERROR] Backend exited prematurely (code {backend_proc.returncode}). Check oracle_backend.log.")
                    return 1
                st, health = _http_get_json(f"{backend_url}/api/v1/health", timeout=2.0)
                if st == 200 and isinstance(health, dict):
                    print(f"[OK] Backend liveness confirmed ({health.get('service')} v{health.get('version')}) in {time.time() - started_wait:.1f}s.", flush=True)
                    healthy = True
                    break
                elapsed_int = int(time.time() - started_wait)
                if elapsed_int >= last_log_tick + 15:
                    last_log_tick = elapsed_int
                    print(f"[oracle] Still initializing backend ({elapsed_int}s elapsed)...", flush=True)
                time.sleep(1.5)

            if not healthy:
                print(f"[ERROR] Backend did not pass liveness within {args.backend_timeout}s.")
                return 1

        # Probe /api/v1/ready and report sanitized status
        ready_status, ready_payload = _http_get_json(f"{backend_url}/api/v1/ready", timeout=15.0)
        if isinstance(ready_payload, dict):
            print(
                f"[oracle] Readiness probe HTTP {ready_status}: "
                f"ready={ready_payload.get('ready')}, db={ready_payload.get('database')}, "
                f"vector_index={ready_payload.get('vector_index_state')}, "
                f"embedding_ready={ready_payload.get('embedding_ready')}, "
                f"catalog={ready_payload.get('entity_catalog_size')}"
            )
            if ready_status != 200:
                print(f"[WARN] Backend started in degraded readiness: {ready_payload.get('message')}")
        else:
            print(f"[WARN] Readiness probe returned HTTP {ready_status}; continuing.")

        # 2. Start or reuse Vite frontend
        frontend_url = f"http://{FRONTEND_HOST}:{FRONTEND_PORT}"
        if _is_port_open(FRONTEND_HOST, FRONTEND_PORT):
            if _http_get_ok(frontend_url, timeout=2.0):
                print(f"[OK] Reusing running Vite frontend at {frontend_url}.")
            else:
                print(f"[ERROR] Port {FRONTEND_PORT} is already in use by another process.")
                return 1
        else:
            npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
            assert npm_cmd is not None
            print(f"[oracle] Starting Vite frontend on {frontend_url}...")
            frontend_log = (ROOT_DIR / "oracle_frontend.log").open("w", encoding="utf-8")
            fe_proc = subprocess.Popen(
                [npm_cmd, "run", "dev", "--", "--host", FRONTEND_HOST, "--port", str(FRONTEND_PORT), "--strictPort"],
                cwd=str(FRONTEND_DIR),
                stdin=subprocess.DEVNULL,
                stdout=frontend_log,
                stderr=subprocess.STDOUT,
                text=True,
            )
            spawned.append(("Vite frontend", fe_proc))

            fe_deadline = time.time() + 30
            fe_ok = False
            while time.time() < fe_deadline:
                if fe_proc.poll() is not None:
                    print(f"[ERROR] Vite frontend exited prematurely (code {fe_proc.returncode}). Check oracle_frontend.log.")
                    return 1
                if _http_get_ok(frontend_url, timeout=1.5):
                    fe_ok = True
                    break
                time.sleep(1.0)
            if not fe_ok:
                print("[ERROR] Vite frontend failed to answer within 30s.")
                return 1
            print(f"[OK] Frontend ready at {frontend_url}")

        target_url = f"{frontend_url}/dashboard"
        print("\n============================================================")
        print(" Project Oracle Local Workspace Running")
        print(f" Frontend URL : {target_url}")
        print(f" API Docs     : {backend_url}/docs")
        print(" Press Ctrl+C to shut down launcher-managed processes.")
        print("============================================================\n")

        if not args.no_browser:
            webbrowser.open(target_url)

        if not spawned:
            print("[oracle] Existing services are running independently; launcher exiting cleanly.")
            return 0

        while True:
            for label, proc in spawned:
                code = proc.poll()
                if code is not None:
                    print(f"[WARN] {label} exited with code {code}.")
                    return code
            time.sleep(2.0)
    finally:
        for label, proc in reversed(spawned):
            _terminate_tree(proc, label)


if __name__ == "__main__":
    raise SystemExit(main())
