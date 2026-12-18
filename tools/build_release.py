"""Собирает готовый архив для Windows: сайт, свой Python с библиотеками и Turntables.exe — без установки и без интернета.

    python tools/build_release.py

Результат — release/Turntables-ГГГГ-ММ-ДД.zip. Нужны интернет (Python с python.org и библиотеки) и Windows:
Turntables.exe собирается компилятором C#, который есть в каждой Windows (.NET Framework 4).
"""
import datetime
import os
import pathlib
import shutil
import subprocess
import sys
import urllib.request
import zipfile

PY_VERSION = "3.13.17"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "release"
CACHE = OUT / "cache"
STAGE = OUT / "Turntables"
SKIP_TOP = {"tests", "docs", "release", "Запустить.bat", ".gitignore", ".gitattributes"}

LAUNCHER = r'''
using System;
using System.Diagnostics;
using System.IO;
using System.Text;

class Turntables {
    static int Main() {
        try { Console.OutputEncoding = Encoding.UTF8; } catch {}
        Console.Title = "Turntables";
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string script = Path.Combine(root, "tools", "start.ps1");
        if (!File.Exists(script) || !File.Exists(Path.Combine(root, "python", "python.exe"))) {
            Console.WriteLine("Не нашёл файлы сайта рядом с Turntables.exe.");
            Console.WriteLine("Распакуйте архив целиком в обычную папку (например, на рабочий стол) и запустите Turntables.exe оттуда.");
            Console.WriteLine();
            Console.Write("Нажмите Enter, чтобы закрыть окно");
            Console.ReadLine();
            return 1;
        }
        string ps = Path.Combine(Environment.SystemDirectory, "WindowsPowerShell", "v1.0", "powershell.exe");
        var info = new ProcessStartInfo(ps, "-NoProfile -ExecutionPolicy Bypass -File \"" + script + "\"");
        info.UseShellExecute = false;
        info.WorkingDirectory = root;
        info.EnvironmentVariables["PSModulePath"] = "";
        var p = Process.Start(info);
        p.WaitForExit();
        return p.ExitCode;
    }
}
'''


def say(text):
    print(text, flush=True)


def tracked_files():
    """Файлы проекта из git (без мусора); без git — все файлы папки."""
    try:
        out = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
        return [ROOT / f for f in out.decode("utf-8").split("\0") if f]
    except (OSError, subprocess.CalledProcessError):
        skip = {".git", ".venv", "venv", "data", "__pycache__", ".test-tmp"}
        return [p for p in ROOT.rglob("*") if p.is_file() and not skip & set(p.relative_to(ROOT).parts)]


def fetch(url, dest):
    if not dest.exists():
        say(f"Скачиваю {url}")
        with urllib.request.urlopen(url) as r:
            dest.write_bytes(r.read())
    return dest


def make_icon():
    from PIL import Image
    ico = CACHE / "turntables.ico"
    Image.open(ROOT / "static" / "icons" / "icon-512.png").convert("RGBA").save(
        ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return ico


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    CACHE.mkdir(parents=True, exist_ok=True)
    if STAGE.exists():
        shutil.rmtree(STAGE)

    say("Копирую сайт…")
    for src in tracked_files():
        rel = src.relative_to(ROOT)
        if rel.parts[0] in SKIP_TOP or not src.is_file():
            continue
        dst = STAGE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    say("Кладу встроенный Python…")
    emb = fetch(f"https://www.python.org/ftp/python/{PY_VERSION}/python-{PY_VERSION}-embed-amd64.zip",
                CACHE / f"python-{PY_VERSION}-embed-amd64.zip")
    with zipfile.ZipFile(emb) as z:
        z.extractall(STAGE / "python")
    pth = next((STAGE / "python").glob("python3*._pth"))
    stdlib = next((STAGE / "python").glob("python3*.zip")).name
    # пути встроенного Python: стандартная библиотека, библиотеки сайта и сама папка сайта
    pth.write_text(f"{stdlib}\n.\nLib\\site-packages\n..\n", encoding="ascii")

    say("Ставлю библиотеки из requirements.txt…")
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--quiet",
                    "-r", str(ROOT / "requirements.txt"), "--target", str(STAGE / "python" / "Lib" / "site-packages"),
                    "--only-binary=:all:", "--platform", "win_amd64", "--implementation", "cp",
                    "--python-version", ".".join(PY_VERSION.split(".")[:2])], check=True,
                   env={**os.environ, "PYTHONUTF8": "1"})          # в requirements.txt есть русские комментарии

    say("Собираю Turntables.exe…")
    src = CACHE / "Turntables.cs"
    src.write_text(LAUNCHER, encoding="utf-8")
    csc = pathlib.Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    subprocess.run([str(csc), "/nologo", "/codepage:65001", "/target:exe", f"/win32icon:{make_icon()}",
                    f"/out:{STAGE / 'Turntables.exe'}", str(src)], check=True)

    name = f"Turntables-{datetime.date.today():%Y-%m-%d}.zip"
    say(f"Упаковываю {name}…")
    archive = OUT / name
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(STAGE.rglob("*")):
            if f.is_file():
                z.write(f, pathlib.Path("Turntables") / f.relative_to(STAGE))
    shutil.rmtree(STAGE)
    say(f"Готово: {archive}  ({archive.stat().st_size / 1024 / 1024:.0f} МБ)")


if __name__ == "__main__":
    main()
