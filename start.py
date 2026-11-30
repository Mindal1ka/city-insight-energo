"""City Insight Map: запуск FastAPI + зібраного фронтенду (frontend/build) на 127.0.0.1:3839.

    python start.py            # prepare + сервер на передньому плані (Ctrl+C — зупинка)
    python start.py prepare    # лише перевірки перед запуском (pre_start у M1 Control)
    python start.py --port N   # інший порт (для перевірок)

Сервер запускається тим самим Python, яким запущено скрипт. Під M1 Control процес сервера —
сам uvicorn, а цей скрипт лише pre_start (`prepare`). Перезапуск: scripts/restart.py.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
BUILD_INDEX = ROOT / "frontend" / "build" / "index.html"
PORT = 3839


def prepare() -> int:
    """Перевіряє залежності з backend/requirements.txt і наявність збірки фронтенду.

    Нічого не встановлює: сервер працює на глобальному Python, тож pip — лише вручну.
    """
    missing, other = [], []
    for line in (BACKEND / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        m = re.match(r"([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?\s*(?:==\s*([^\s;]+))?", line)
        name, pinned = m.group(1), m.group(2)
        try:
            got = version(name)
        except PackageNotFoundError:
            missing.append(line)
            continue
        if pinned and got != pinned:
            other.append(f"{name} {got} (requirements: {pinned})")
    if missing:
        print(f"  ERROR: missing packages for {sys.executable}: {', '.join(missing)}", file=sys.stderr)
        print(f'  install: "{sys.executable}" -m pip install -r backend\\requirements.txt', file=sys.stderr)
        return 1
    for s in other:
        print(f"  warning: {s}")
    if not BUILD_INDEX.exists():
        # API працює й без фронтенду, але https://pl.mindal1ka.com віддасть 404
        print("  warning: frontend\\build\\index.html missing (cd frontend && npm ci && npm run build)")
    return 0


def serve(port: int) -> int:
    print()
    print("  City Insight Map - Poltava Open Data Hackathon")
    print(f"  address  http://127.0.0.1:{port}  (Caddy: https://pl.mindal1ka.com)")
    print("  restart  python scripts\\restart.py")
    print(flush=True)
    cmd = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port),
           "--proxy-headers", "--forwarded-allow-ips=*"]
    while True:
        proc = subprocess.Popen(cmd, cwd=BACKEND)
        try:
            code = proc.wait()
        except KeyboardInterrupt:
            # Ctrl+C отримує й uvicorn (та сама консоль) — чекаємо, доки він завершиться сам
            try:
                return proc.wait()
            except KeyboardInterrupt:
                proc.kill()
                return proc.wait()
        if code != 0:
            return code
        # код 0 без Ctrl+C — сервер завершився на прапорець .restart-api: піднімаємо знову
        print("  server stopped (restart requested), starting again", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="City Insight Map launcher")
    ap.add_argument("mode", nargs="?", choices=["start", "prepare"], default="start")
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    code = prepare()
    if code or args.mode == "prepare":
        return code
    return serve(args.port)


if __name__ == "__main__":
    sys.exit(main())
