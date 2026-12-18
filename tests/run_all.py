"""Прогон всех проверок: python tests/run_all.py (или с именами: python tests/run_all.py combat loot).

Каждая проверка — отдельный процесс со своей временной базой. В конце — «ALL OK» или список упавших.
"""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    names = sys.argv[1:]
    files = sorted(glob.glob(os.path.join(HERE, "test_*.py")))
    if names:
        files = [f for f in files if any(os.path.basename(f) in (f"test_{n}.py", n) for n in names)]
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    failed = []
    for f in files:
        name = os.path.basename(f)[5:-3]
        r = subprocess.run([sys.executable, f], cwd=HERE, env=env, capture_output=True, text=True, encoding="utf-8")
        good = r.returncode == 0 and r.stdout.rstrip().endswith("ALL OK")
        print(f"{'✓' if good else '✗'} {name}")
        if not good:
            failed.append(name)
            print(r.stdout[-3000:])
            print(r.stderr[-3000:])
    if failed:
        print("УПАЛИ: " + ", ".join(failed))
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
