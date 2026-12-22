#!/usr/bin/env python3
"""Sobe backend (FastAPI/uvicorn) e frontend (Vite) com um comando.

Uso:
    python scripts/dev.py              # subir servidores
    python scripts/dev.py --stop       # parar servidores
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
PID_FILE = ROOT / ".vtt-dev-pids"

PREFIX_COLOR = {"api": "\033[36m", "web": "\033[35m", "dev": "\033[2m"}
RESET = "\033[0m"

_print_lock = threading.Lock()


def _enable_ansi() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.name == "nt":
        os.system("")  # habilita sequências ANSI no console do Windows
    return True


USE_COLOR = _enable_ansi()


def say(name: str, message: str) -> None:
    prefix = f"[{name}]".ljust(7)
    if USE_COLOR:
        prefix = f"{PREFIX_COLOR[name]}{prefix}{RESET}"
    with _print_lock:
        print(f"{prefix} {message}", flush=True)


def pump(name: str, proc: subprocess.Popen) -> None:
    assert proc.stdout is not None
    for line in proc.stdout:
        say(name, line.rstrip())


def launch(name: str, argv: list[str], cwd: Path) -> subprocess.Popen:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["FORCE_COLOR"] = "1"

    kwargs = dict(
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=env,
    )
    if os.name == "nt":
        proc = subprocess.Popen(subprocess.list2cmdline(argv), shell=True, **kwargs)
    else:
        proc = subprocess.Popen(argv, start_new_session=True, **kwargs)

    threading.Thread(target=pump, args=(name, proc), daemon=True).start()
    return proc


def kill_tree(proc: subprocess.Popen) -> None:
    """Mata a árvore inteira de processos filhos."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
        )
    else:
        try:
            os.setpgid(proc.pid, os.getpgid(proc.pid))
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            pass


def save_pid() -> None:
    """Salva PID atual em arquivo para uso por make stop."""
    PID_FILE.write_text(str(os.getpid()), encoding="utf-8")


def unload_pid() -> None:
    """Remove o arquivo de PID."""
    PID_FILE.unlink(missing_ok=True)


def stop_services() -> int:
    """Para serviços usando o PID salvo."""
    if not PID_FILE.exists():
        print("Nenhum servidor em execução (arquivo .vtt-dev-pids não encontrado)")
        return 0

    try:
        pid = int(PID_FILE.read_text(encoding="utf-8").strip())
    except ValueError:
        print("PID inválido no arquivo")
        PID_FILE.unlink(missing_ok=True)
        return 1

    if os.name == "nt":
        result = subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
        if result.returncode == 0:
            print(f"servidores parados (PID {pid})")
        else:
            print(f"processo {pid} não encontrado ou já parado")
    else:
        try:
            os.killpg(pid, signal.SIGTERM)
            print(f"servidores parados (PID {pid})")
        except ProcessLookupError:
            print(f"processo {pid} não encontrado")

    unload_pid()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Sobe backend e frontend do Caverna VTT")
    parser.add_argument("--port", type=int, default=8000, help="porta do backend (padrão 8000)")
    parser.add_argument("--no-backend", action="store_true")
    parser.add_argument("--no-frontend", action="store_true")
    parser.add_argument("--stop", action="store_true", help="para os servidores")
    args = parser.parse_args()

    # Se --stop, para serviços
    if args.stop:
        return stop_services()

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    # Salva PID para make stop
    save_pid()

    procs: dict[str, subprocess.Popen] = {}

    if not args.no_backend:
        uv = shutil.which("uv")
        if not uv:
            print("uv não encontrado no PATH", file=sys.stderr)
            return 1
        if not (BACKEND / ".venv").is_dir():
            say("dev", "backend/.venv ausente — rodando uv sync…")
            subprocess.run([uv, "sync"], cwd=BACKEND, check=True)
        procs["api"] = launch(
            "api",
            [uv, "run", "uvicorn", "app.main:app", "--reload", "--port", str(args.port)],
            BACKEND,
        )

    if not args.no_frontend:
        npm = shutil.which("npm")
        if not npm:
            print("npm não encontrado no PATH", file=sys.stderr)
            return 1
        if not (FRONTEND / "node_modules").is_dir():
            say("dev", "frontend/node_modules ausente — rodando npm install…")
            subprocess.run([npm, "install"], cwd=FRONTEND, check=True)
        procs["web"] = launch("web", [npm, "run", "dev"], FRONTEND)

    say("dev", "serviços iniciados — Ctrl+C ou 'make stop' para encerrar")
    if "api" in procs:
        say("dev", f"API -> http://127.0.0.1:{args.port}  (docs em /docs)")
    if "web" in procs:
        say("dev", "Web -> http://localhost:5173")

    try:
        while True:
            for name, proc in procs.items():
                code = proc.poll()
                if code is not None:
                    say("dev", f"{name} encerrou (código {code}); parando os demais")
                    return code or 0
            time.sleep(0.3)
    except KeyboardInterrupt:
        say("dev", "encerrando…")
        return 0
    finally:
        for proc in procs.values():
            kill_tree(proc)
        unload_pid()


if __name__ == "__main__":
    raise SystemExit(main())