"""Скрипты ритуала в Node.js, без рабочей базы: сцена (очередь входов, финал по часам хозяина, знамёна),
телевизор и планшет участника — что они делают по ответам сервера; касание своего предмета каждой заставки."""
import os
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

SHARES = max(3, min(8, (os.cpu_count() or 4) // 2))      # длинный перебор «каждая заставка с каждой комнатой» — независимыми частями сразу
jobs = [("ritual_scene.cjs", f"{i}/{SHARES}") for i in range(1, SHARES + 1)] + [("ritual_tv.cjs",), ("ritual_player.cjs",), ("ritual_touch.cjs",)]


def run(job):
    script, *args = job
    done = subprocess.run(["node", str(pathlib.Path(__file__).with_name(script)), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return " ".join(job), done.returncode, done.stdout + done.stderr


with ThreadPoolExecutor(SHARES) as pool:
    results = list(pool.map(run, jobs))
for name, code, text in results:
    print(f"{'  ✓' if not code else 'FAIL'} {name}")
    if code:
        print(text)
if any(code for _, code, _ in results):
    sys.exit(1)
print("ALL OK")
