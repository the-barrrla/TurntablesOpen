"""Все проверки сайта в несколько процессов: около 11 минут вместо 25.

    python tools/run_tests_fast.py                       все проверки этой папки
    python tools/run_tests_fast.py combat loot           только названные, без приставки test_
    python tools/run_tests_fast.py --root <копия>        проверки другой копии проекта
    python tools/run_tests_fast.py --out <файл> -n 4     итог ещё и в файл, четыре процесса вместо шести

Упавшие прогоняются ещё раз по одной: под нагрузкой бывают случайные сбои. В конце — «ALL OK» или список упавших.
Пока идёт прогон, файлы в этой папке лучше не менять: для работы рядом с другими сессиями берите отдельную копию,
git worktree add --detach <папка> <коммит>, и --root. Дольше всех идёт ritual, 2–4 минуты, это не зависание.
"""
import argparse
import glob
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def short(path):
    return os.path.basename(path)[5:-3]


def main():
    p = argparse.ArgumentParser(description="Все проверки сайта в несколько процессов")
    p.add_argument("names", nargs="*", help="имена проверок без test_; пусто — все")
    p.add_argument("--root", default=ROOT, help="папка проекта или его копии")
    p.add_argument("--out", help="файл, куда ещё записать итог")
    p.add_argument("-n", type=int, default=6, help="сколько процессов, по умолчанию 6")
    o = p.parse_args()
    here = os.path.join(os.path.abspath(o.root), "tests")
    files = {short(f): f for f in sorted(glob.glob(os.path.join(here, "test_*.py")))}
    lost = [x for x in o.names if x not in files]
    if lost or not files:
        sys.exit("Нет таких проверок: " + ", ".join(lost) if lost else f"В {here} нет проверок")
    todo = [files[x] for x in dict.fromkeys(o.names)] or list(files.values())
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    log = open(o.out, "w", encoding="utf-8", buffering=1) if o.out else None
    start = time.time()

    def say(text):
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
        if log:
            log.write(text + "\n")

    def run(f):
        r = subprocess.run([sys.executable, f], cwd=here, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode == 0 and r.stdout.rstrip().endswith("ALL OK"), r

    def first(f):
        good, _ = run(f)
        say(f"{'✓' if good else '…'} {short(f)}")
        return good

    with ThreadPoolExecutor(max(1, o.n)) as pool:
        again = [f for f, good in zip(todo, pool.map(first, todo)) if not good]
    failed = []
    for f in again:
        good, r = run(f)
        say(f"{'✓' if good else '✗'} {short(f)}, повторно")
        if not good:
            failed.append(short(f))
            say(r.stdout[-3000:] + "\n" + r.stderr[-3000:])
    say(f"Проверок: {len(todo)}, повторно: {len(again)}, минут: {(time.time() - start) / 60:.1f}")
    say("УПАЛИ: " + ", ".join(failed) if failed else "ALL OK")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
