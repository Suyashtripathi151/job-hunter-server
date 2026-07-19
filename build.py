#!/usr/bin/env python3
"""Cross-platform build entry point for the FastAPI backend.

Unlike the desktop client, this server has no OS-specific packaging
step - Python + optionally Docker both run the same way on Windows/
macOS/Linux. This script exists mainly to give the same one-command
build entry point as the other two repos and to wire in the admin
panel's build output (a separate repo) in the right order.

Usage (from server/):
    python build.py                  # venv + pip install
    python build.py --with-admin     # also builds ../job-hunter-admin into app/static/admin
    python build.py --docker         # also `docker build -t jobhunter-server .`
    python build.py --migrate        # also `alembic upgrade head`
    python build.py --dev            # also installs pytest/httpx/tzdata for running tests
"""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent
ADMIN_DIR = SERVER_DIR.parent / "job-hunter-admin"
VENV_DIR = SERVER_DIR / ".venv"


def venv_python() -> Path:
    if platform.system() == "Windows":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def ensure_venv() -> Path:
    py = venv_python()
    if not py.exists():
        print(f"Creating venv at {VENV_DIR} ...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)
    return py


def run(cmd: list[str], **kwargs) -> None:
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True, **kwargs)


def build_admin() -> None:
    if not ADMIN_DIR.exists():
        print(f"error: admin repo not found at {ADMIN_DIR} (expected as a sibling of server/)")
        return
    npm = shutil.which("npm")
    if not npm:
        print("npm not found on PATH - install Node.js to build the admin panel.")
        return
    run([npm, "install"], cwd=ADMIN_DIR)
    run([npm, "run", "build"], cwd=ADMIN_DIR)  # writes into server/app/static/admin


def build_docker() -> None:
    docker = shutil.which("docker")
    if not docker:
        print("docker not found on PATH - install Docker to use --docker.")
        return
    run([docker, "build", "-t", "jobhunter-server", "."], cwd=SERVER_DIR)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--with-admin", action="store_true", help="build ../job-hunter-admin first")
    parser.add_argument("--docker", action="store_true", help="also build the Docker image")
    parser.add_argument("--migrate", action="store_true", help="run 'alembic upgrade head' after installing")
    parser.add_argument("--dev", action="store_true", help="also install pytest/httpx/tzdata")
    args = parser.parse_args()

    print(f"Building server on {platform.system()}")

    if args.with_admin:
        build_admin()

    py = ensure_venv()
    run([str(py), "-m", "pip", "install", "-r", "requirements.txt"], cwd=SERVER_DIR)
    if args.dev:
        run([str(py), "-m", "pip", "install", "pytest", "httpx", "tzdata"], cwd=SERVER_DIR)

    if args.migrate:
        run([str(py), "-m", "alembic", "upgrade", "head"], cwd=SERVER_DIR)

    if args.docker:
        build_docker()

    activate = r".venv\Scripts\Activate.ps1" if platform.system() == "Windows" else "source .venv/bin/activate"
    print(
        "\nBuild done.\n"
        f"  {activate}\n"
        "  copy .env.example .env   (edit JWT_SECRET, and HOST/PORT if you want non-default)\n"
        "  python -m app.seed --email admin@example.com --password <password>\n"
        "  python -m app.main       (reads HOST/PORT from .env; default 127.0.0.1:8000)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
