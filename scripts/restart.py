"""Безпечний перезапуск City Insight Map на :3839, без прав адміністратора.

1) перевіряє, що бекенд імпортується і є frontend/build/index.html; якщо ні — робочий сервер не чіпає;
2) створює .restart-api у корені репозиторію: сервер (backend/app/main.py) помічає його за 2 с,
   видаляє й завершується з кодом 0; знову його піднімає M1 Control (restart_policy=always)
   або цикл у `python start.py`, якщо сервер запущено вручну;
3) чекає, доки новий сервер відповість на /api/auth/roles.

    python scripts\\restart.py [--port 3839]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLAG = ROOT / ".restart-api"


def main() -> int:
    ap = argparse.ArgumentParser(description="Safe restart of City Insight Map")
    ap.add_argument("--port", type=int, default=3839)
    args = ap.parse_args()

    print("  checking code...")
    env = {**os.environ, "RESTART_WATCH": "0"}  # перевірка не має сама чіпати прапорець
    r = subprocess.run([sys.executable, "-c", "import app.main"], cwd=ROOT / "backend", env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode:
        print("  ERROR: backend does not import, server NOT restarted:")
        print(r.stderr)
        return 1
    if not (ROOT / "frontend" / "build" / "index.html").exists():
        print("  ERROR: frontend\\build\\index.html missing, server NOT restarted")
        return 1

    FLAG.touch()
    print("  restart requested, waiting for the server to pick it up...")
    for _ in range(15):
        if not FLAG.exists():
            break
        time.sleep(1)
    else:
        FLAG.unlink(missing_ok=True)
        print("  ERROR: the server did not react in 15 s (is city-insight-map running in M1 Control?)")
        return 2

    print("  old server stopped, waiting for the new one...")
    url = f"http://127.0.0.1:{args.port}/api/auth/roles"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # localhost — без системного проксі
    for _ in range(30):
        time.sleep(2)
        try:
            with opener.open(url, timeout=2) as resp:
                if resp.status == 200:
                    print(f"  OK: server is back on http://127.0.0.1:{args.port}")
                    return 0
        except OSError:
            pass
    print("  WARNING: new server did not answer in 60 s, check the city-insight-map log in M1 Control")
    return 3


if __name__ == "__main__":
    sys.exit(main())
