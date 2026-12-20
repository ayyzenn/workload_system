#!/usr/bin/env python3
"""
Start FWMS frontend + backend with one command.

Usage (from the repo root):

    python run.py

By default this starts in multi-user mode: builds the frontend once, serves it
with `vite preview`, and runs the API without --reload (better for many
concurrent browsers). For solo coding with hot reload, use:

    python run.py --dev

Defaults (LAN-friendly):
  Frontend  http://0.0.0.0:8085   (reachable as http://<lan-ip>:8085)
  API       http://0.0.0.0:8000   (reachable as http://<lan-ip>:8000)

Open host firewall ports separately if needed:

    ./scripts/allow_lan_fwms.sh --enable

On this machine the browser opens http://127.0.0.1:8085/.
Press Ctrl+C to stop both servers.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

DEFAULT_API_HOST = "0.0.0.0"
DEFAULT_API_PORT = 8000
DEFAULT_FE_HOST = "0.0.0.0"
DEFAULT_FE_PORT = 8085


def _venv_python() -> Path:
    if sys.platform == "win32":
        candidate = ROOT / "venv" / "Scripts" / "python.exe"
    else:
        candidate = ROOT / "venv" / "bin" / "python"
    if candidate.is_file():
        return candidate
    return Path(sys.executable)


def _preflight(*, backend_only: bool, frontend_only: bool, python: Path) -> int | None:
    """Return an exit code if local deps are missing; otherwise None."""
    using_project_venv = (ROOT / "venv").is_dir() and python.is_relative_to(ROOT / "venv")
    if not frontend_only:
        if not using_project_venv:
            print(
                "Local Python deps missing (no ./venv).\n"
                "  Run:  ./setup.sh --skip-system --skip-db --skip-firewall\n"
                "  Or:   python3 -m venv venv && ./venv/bin/pip install -r backend/requirements.txt",
                file=sys.stderr,
            )
            return 1
        check = subprocess.run(
            [str(python), "-c", "import uvicorn"],
            capture_output=True,
            text=True,
        )
        if check.returncode != 0:
            print(
                "uvicorn not installed in ./venv.\n"
                "  Run:  ./venv/bin/pip install -r backend/requirements.txt",
                file=sys.stderr,
            )
            return 1
    if not backend_only:
        vite = FRONTEND / "node_modules" / ".bin" / "vite"
        if not vite.is_file():
            print(
                "Frontend deps missing (no frontend/node_modules).\n"
                "  Run:  cd frontend && npm install",
                file=sys.stderr,
            )
            return 1
    return None


def _probe_host(bind_host: str) -> str:
    """Host to use for readiness checks / local browser (0.0.0.0 is not browseable)."""
    if bind_host in {"0.0.0.0", "::", "[::]"}:
        return "127.0.0.1"
    return bind_host


def _lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        out = subprocess.check_output(
            ["ip", "-4", "-o", "addr", "show", "scope", "global"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (FileNotFoundError, subprocess.CalledProcessError, OSError):
        out = ""
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4:
            addr = parts[3].split("/", 1)[0]
            if addr and addr not in ips:
                ips.append(addr)
    if ips:
        return ips
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            addr = info[4][0]
            if not addr.startswith("127.") and addr not in ips:
                ips.append(addr)
    except OSError:
        pass
    return ips


def _port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def _wait_for_port(host: str, port: int, *, timeout: float = 45.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _port_open(host, port):
            return True
        time.sleep(0.25)
    return False


def _pids_listening_on(port: int) -> list[int]:
    """Return PIDs with a listener on ``port`` (Linux-oriented, best-effort)."""
    pids: set[int] = set()

    # Prefer lsof: -sTCP:LISTEN scopes to listeners only.
    lsof = shutil.which("lsof")
    if lsof:
        try:
            out = subprocess.check_output(
                [lsof, "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for token in out.split():
                if token.isdigit():
                    pids.add(int(token))
            if pids:
                return sorted(pids)
        except (subprocess.CalledProcessError, OSError):
            # Exit 1 = no matches; treat as empty.
            pass

    # ss: parse users:(("name",pid=N,fd=M)) from listening sockets.
    ss = shutil.which("ss")
    if ss:
        try:
            out = subprocess.check_output(
                [ss, "-ltnp", f"sport = :{port}"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for match in out.split("pid="):
                if match is out:
                    continue
                digits = []
                for ch in match:
                    if ch.isdigit():
                        digits.append(ch)
                    else:
                        break
                if digits:
                    pids.add(int("".join(digits)))
            if pids:
                return sorted(pids)
        except (subprocess.CalledProcessError, OSError):
            pass

    # fuser fallback (may include non-listeners using the port).
    fuser = shutil.which("fuser")
    if fuser:
        try:
            proc = subprocess.run(
                [fuser, "-n", "tcp", str(port)],
                capture_output=True,
                text=True,
            )
            for stream in (proc.stdout, proc.stderr):
                for token in stream.replace(":", " ").split():
                    if token.isdigit():
                        pids.add(int(token))
        except OSError:
            pass

    return sorted(pids)


def _signal_pid(pid: int, sig: signal.Signals) -> bool:
    try:
        os.kill(pid, sig)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        print(f"  permission denied signaling PID {pid}", file=sys.stderr)
        return False


def _wait_port_free(host: str, port: int, *, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _port_open(host, port):
            return True
        time.sleep(0.15)
    return not _port_open(host, port)


def _free_port(host: str, port: int, *, name: str) -> bool:
    """Kill listener(s) on ``port`` so this script can bind it. Returns success."""
    pids = _pids_listening_on(port)
    if not pids:
        # Something answers on the probe host but we couldn't resolve a PID
        # (permissions / tooling). Still try a brief wait in case it exits.
        if not _port_open(host, port):
            return True
        print(
            f"{name} port {host}:{port} is in use, but no listener PID was found. "
            "Stop the other process (or pick another port) and try again.",
            file=sys.stderr,
        )
        return False

    label = ", ".join(str(p) for p in pids)
    print(f"Port {port} in use by PID {label} — stopping it")

    for pid in pids:
        _signal_pid(pid, signal.SIGTERM)

    if _wait_port_free(host, port, timeout=2.0):
        return True

    remaining = _pids_listening_on(port) or pids
    for pid in remaining:
        print(f"  PID {pid} still holding port {port} — sending SIGKILL")
        _signal_pid(pid, signal.SIGKILL)

    if _wait_port_free(host, port, timeout=2.0):
        return True

    print(
        f"{name} port {host}:{port} is still in use after stopping PID {label}.",
        file=sys.stderr,
    )
    return False


def _stream(prefix: str, pipe) -> None:
    assert pipe is not None
    for line in iter(pipe.readline, ""):
        if not line:
            break
        sys.stdout.write(f"[{prefix}] {line}")
        sys.stdout.flush()
    pipe.close()


def _spawn(
    label: str,
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
) -> subprocess.Popen[str]:
    print(f"→ starting {label}: {' '.join(argv)}")
    proc = subprocess.Popen(
        argv,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        start_new_session=True,
    )
    threading.Thread(target=_stream, args=(label, proc.stdout), daemon=True).start()
    return proc


def _stop(proc: subprocess.Popen[str] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start FWMS frontend and backend.")
    parser.add_argument(
        "--api-host",
        default=DEFAULT_API_HOST,
        help="API bind address (default: 0.0.0.0 for LAN).",
    )
    parser.add_argument("--api-port", type=int, default=DEFAULT_API_PORT)
    parser.add_argument(
        "--fe-host",
        default=DEFAULT_FE_HOST,
        help="Vite bind address (default: 0.0.0.0 for LAN).",
    )
    parser.add_argument("--fe-port", type=int, default=DEFAULT_FE_PORT)
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open the frontend URL in a browser.",
    )
    parser.add_argument(
        "--backend-only",
        action="store_true",
        help="Start only the API server.",
    )
    parser.add_argument(
        "--frontend-only",
        action="store_true",
        help="Start only the Vite frontend.",
    )
    parser.add_argument(
        "--dev",
        action="store_true",
        help=(
            "Solo development: Vite DEV + API --reload. "
            "Default is multi-user mode (build + preview, no reload)."
        ),
    )
    parser.add_argument(
        "--skip-build",
        action="store_true",
        help="In multi-user mode, skip `npm run build` if dist/ already exists.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.backend_only and args.frontend_only:
        print("Choose at most one of --backend-only / --frontend-only", file=sys.stderr)
        return 2

    python = _venv_python()
    npm = shutil.which("npm")
    if not args.backend_only and npm is None:
        print("npm not found on PATH — install Node.js first.", file=sys.stderr)
        return 1
    if not (BACKEND / "app" / "main.py").is_file():
        print(f"Backend not found at {BACKEND}", file=sys.stderr)
        return 1
    if not args.backend_only and not (FRONTEND / "package.json").is_file():
        print(f"Frontend not found at {FRONTEND}", file=sys.stderr)
        return 1

    missing = _preflight(
        backend_only=args.backend_only,
        frontend_only=args.frontend_only,
        python=python,
    )
    if missing is not None:
        return missing

    api_probe = _probe_host(args.api_host)
    fe_probe = _probe_host(args.fe_host)

    for host, port, name in (
        (api_probe, args.api_port, "API"),
        (fe_probe, args.fe_port, "Frontend"),
    ):
        if args.backend_only and name != "API":
            continue
        if args.frontend_only and name != "Frontend":
            continue
        if _port_open(host, port) and not _free_port(host, port, name=name):
            return 1

    children: list[subprocess.Popen[str]] = []
    stopping = False

    def shutdown(*_sig: object) -> None:
        nonlocal stopping
        if stopping:
            return
        stopping = True
        print("\nStopping FWMS…")
        for child in reversed(children):
            _stop(child)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    backend_env = os.environ.copy()
    backend_env["PYTHONPATH"] = str(BACKEND)
    # Default: multi-user (production preview, no reload). --dev opts into hot reload.
    multi_user = not bool(args.dev)

    if multi_user and not args.frontend_only:
        print(
            "Multi-user mode: production frontend + API without reload "
            "(better for concurrent browsers). Use --dev for hot reload."
        )

    if multi_user and not args.backend_only:
        dist_index = FRONTEND / "dist" / "index.html"
        if not args.skip_build or not dist_index.is_file():
            print("→ building frontend…")
            build = subprocess.run(
                [npm, "run", "build"],  # type: ignore[list-item]
                cwd=FRONTEND,
            )
            if build.returncode != 0:
                print("Frontend build failed.", file=sys.stderr)
                return build.returncode or 1
        elif args.skip_build:
            print("→ reusing existing frontend/dist (--skip-build)")

    if not args.frontend_only:
        api_cmd = [
            str(python),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            args.api_host,
            "--port",
            str(args.api_port),
        ]
        if not multi_user:
            api_cmd.insert(4, "--reload")
        children.append(
            _spawn(
                "api",
                api_cmd,
                cwd=BACKEND,
                env=backend_env,
            )
        )

    if not args.backend_only:
        if multi_user:
            web_cmd = [
                npm,  # type: ignore[list-item]
                "run",
                "preview",
                "--",
                "--host",
                args.fe_host,
                "--port",
                str(args.fe_port),
            ]
        else:
            web_cmd = [
                npm,  # type: ignore[list-item]
                "run",
                "dev",
                "--",
                "--host",
                args.fe_host,
                "--port",
                str(args.fe_port),
            ]
        children.append(
            _spawn(
                "web",
                web_cmd,
                cwd=FRONTEND,
            )
        )

    fe_local = f"http://{fe_probe}:{args.fe_port}/"
    api_local = f"http://{api_probe}:{args.api_port}/"
    lan_bound = args.api_host in {"0.0.0.0", "::", "[::]"} and args.fe_host in {
        "0.0.0.0",
        "::",
        "[::]",
    }

    if not args.frontend_only:
        if _wait_for_port(api_probe, args.api_port):
            print(f"API ready  → {api_local}  (docs: {api_local}docs)")
            print(f"API bind   → {args.api_host}:{args.api_port}")
        else:
            print("API did not become ready in time.", file=sys.stderr)

    if not args.backend_only:
        if _wait_for_port(fe_probe, args.fe_port):
            print(f"Web ready  → {fe_local}")
            print(f"Web bind   → {args.fe_host}:{args.fe_port}")
            lan = _lan_ips()
            if lan and lan_bound:
                print(f"LAN UI    → http://{lan[0]}:{args.fe_port}/")
                print(f"LAN API   → http://{lan[0]}:{args.api_port}/docs")
                if multi_user:
                    print(
                        "Tip: one browser tab per person when possible; "
                        "unused focused tabs still cost CPU/network."
                    )
            elif not lan_bound:
                print(
                    "WARNING: bound to loopback only — LAN clients cannot connect. "
                    "Restart with defaults (0.0.0.0) or omit --api-host/--fe-host.",
                    file=sys.stderr,
                )
            if not args.no_browser:
                webbrowser.open(fe_local)
        else:
            print("Frontend did not become ready in time.", file=sys.stderr)

    print("Running. Press Ctrl+C to stop.")
    try:
        while not stopping:
            for child in children:
                code = child.poll()
                if code is not None:
                    print(f"A child process exited (code {code}). Shutting down.")
                    shutdown()
                    return code or 1
            time.sleep(0.4)
    finally:
        shutdown()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
