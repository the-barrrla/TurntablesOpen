"""Собирает готовый архив для Windows: сайт, свой Python с библиотеками и Turntables.exe — без установки и без интернета.

    python tools/build_release.py                       # только архив
    python tools/build_release.py --publish             # архив и выпуск; «Что нового» — из turntables/updates.json
    python tools/build_release.py --minor --publish     # небольшое обновление: номер с точкой (после 16 — 16.1, потом 16.2)

Результат — release/Turntables-<версия>.zip. Нужны интернет (Python с python.org и библиотеки) и Windows:
Turntables.exe собирается компилятором C#, который есть в каждой Windows (.NET Framework 4).

Версия — номер выпуска: 4, 5, 6… (следующий после самого большого тега v<номер>), а с --minor — 16.1, 16.2… Она ложится в архив файлом
VERSION, а выпуск на GitHub получает тег v<версия>. По нему Turntables.exe при запуске узнаёт, что вышло обновление,
поэтому каждое обновление — новый выпуск: старый архив заменять (gh release upload --clobber) нельзя, его никто не увидит.
--publish выкладывает выпуск сам (нужен gh с входом); коммит должен быть запушен в main, правок без коммита быть не должно.
«Что нового» берётся из turntables/updates.json (его же показывает окно «Обновления» на сайте): перед выпуском
впишите туда версию и её пункты. --whats-new — свои строки вместо них (только для описания выпуска на GitHub).
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

PY_VERSION = "3.13.17"
NUMBER = r"\d{1,3}(?:\.\d{1,3})?"        # номер выпуска: 16 или 16.1
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "release"
CACHE = OUT / "cache"
STAGE = OUT / "Turntables"
SKIP_TOP = {"tests", "docs", "release", "Запустить.bat", ".gitignore", ".gitattributes"}
NOTES = """Готовый архив для Windows — ничего ставить не нужно.

1. Скачайте `{zip}` ниже (раздел Assets).
2. Распакуйте в обычную папку, например на рабочий стол.
3. Запустите `Turntables.exe` — сайт откроется в браузере, а в окне будет адрес для телефонов и телевизора из той же сети Wi-Fi.

Внутри уже есть Python и все библиотеки, интернет не нужен. Данные игры хранятся в папке `data` рядом с exe.

Обновляться вручную не придётся: сайт сам находит новую версию и предлагает её Мастеру, скачиваются только изменённые файлы. Папка `data` при обновлении остаётся как есть.

Если Windows покажет «Система Windows защитила ваш компьютер» — нажмите «Подробнее» → «Выполнить в любом случае».
При первом запуске можно загрузить тестовых героев (вход `test_gm`, пароль `test1234`); удалите папку `data`, чтобы начать с чистого листа.
"""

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


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def next_number(tags, minor=False):
    """Номер после самого большого из тегов: целый (16, 16.1 → 17), а с minor — с точкой (16 → 16.1, 16.1 → 16.2).
    Первые выпуски были датами (v2026.12.18.3): это не номера, номера идут после них с 4."""
    numbers = [tuple(int(p) for p in t[1:].split(".")) for t in tags if re.fullmatch(r"v" + NUMBER, t)]
    top = max(numbers, default=(3,))
    return f"{top[0]}.{(top[1] if len(top) > 1 else 0) + 1}" if minor else str(top[0] + 1)


def next_version(minor=False):
    """Следующий номер выпуска по тегам — своим и на GitHub."""
    tags = set(git("tag", "--list").stdout.split())
    remote = git("ls-remote", "--tags", "origin")
    if remote.returncode == 0:
        tags |= {line.split("refs/tags/", 1)[1].removesuffix("^{}") for line in remote.stdout.splitlines() if "refs/tags/" in line}
    return next_number(tags, minor)


def github_repo(required):
    """владелец/репозиторий из адреса origin: туда выкладываются выпуски, оттуда Turntables.exe берёт обновления"""
    url = git("remote", "get-url", "origin").stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url)
    if m:
        return m.group(1)
    text = f"origin не похож на репозиторий GitHub ({url or 'нет origin'}): не знаю, откуда архиву брать обновления."
    if required:
        sys.exit(text)
    say(text + " Архив соберу без проверки обновлений.")
    return None


def check_publishable():
    """Выпуск — только с запушенного коммита без незакоммиченных правок: архив должен совпадать с тем, что на GitHub."""
    if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        sys.exit("Есть незакоммиченные правки: закоммитьте и запушьте их, потом выкладывайте выпуск.")
    git("fetch", "--quiet", "origin")
    head, main = git("rev-parse", "HEAD").stdout.strip(), git("rev-parse", "origin/main").stdout.strip()
    if head != main:
        sys.exit("Этот коммит не совпадает с origin/main: сначала git push (или переключитесь на main).")
    return head


def note_item(it):
    """Пункт «Что нового» для описания выпуска: общий пункт ({"text", "more"}) — с подробностями вложенным списком
    (сайт показывает их подсказкой при наведении)."""
    def plain(text):                       # [«Отряд»](/campaign/~/party) ведёт на страницу сайта: на GitHub — просто текст
        return re.sub(r"\[([^\]]+)\]\(/[^)]*\)", r"\1", str(text))
    if isinstance(it, dict):
        return f"- {plain(it.get('text', ''))}\n" + "".join(f"  - {plain(m)}\n" for m in it.get("more") or [])
    return f"- {plain(it)}\n"


def publish(archive, version, commit, whats_new, repo):
    gh = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"
    notes = NOTES.format(zip=archive.name)
    if whats_new:
        # заголовок после списка: по нему окно обновления понимает, где «Что нового» кончается
        notes = "## Что нового\n\n" + "".join(note_item(i) for i in whats_new) + "\n## Как установить\n\n" + notes
    notes_file = CACHE / "release-notes.md"
    notes_file.write_text(notes, encoding="utf-8")
    say(f"Выкладываю выпуск v{version} на GitHub…")
    subprocess.run([gh, "release", "create", f"v{version}", str(archive), "--repo", repo, "--target", commit,
                    "--title", f"Turntables {version}", "--notes-file", str(notes_file)], check=True)
    say(f"Выпуск готов: https://github.com/{repo}/releases/tag/v{version}")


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


def listed_items(version):
    """Пункты «Что нового» этой версии из turntables/updates.json — того же списка, что на странице «Обновления»."""
    try:
        listed = json.loads((ROOT / "turntables" / "updates.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return next((list(e.get("items") or []) for e in listed if str(e.get("version")) == str(version)), [])


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Готовый архив для Windows и выпуск на GitHub")
    parser.add_argument("--version", help="свой номер выпуска вместо следующего, например 7 или 16.1")
    parser.add_argument("--minor", action="store_true", help="небольшое обновление: номер с точкой, 16.1 после 16")
    parser.add_argument("--publish", action="store_true", help="выложить выпуск на GitHub (gh release create)")
    parser.add_argument("--whats-new", action="append", default=[], metavar="СТРОКА", help="строка раздела «Что нового»")
    args = parser.parse_args()
    if args.version and not re.fullmatch(NUMBER, args.version):
        sys.exit(f"Номер выпуска — целый или с точкой (16 или 16.1), а не «{args.version}».")
    commit = check_publishable() if args.publish else None
    repo = github_repo(required=args.publish)
    version = args.version or next_version(args.minor)
    say(f"Версия {version}")
    whats_new = args.whats_new or listed_items(version)
    if args.publish and not whats_new:
        sys.exit(f"В turntables/updates.json нет версии {version}: впишите, что в ней нового, закоммитьте и запушьте.")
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
    (STAGE / "VERSION").write_text(version + "\n", encoding="ascii")     # по нему Turntables.exe узнаёт об обновлениях
    if repo:
        (STAGE / "UPDATE_REPO").write_text(repo + "\n", encoding="ascii")    # и где их искать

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

    name = f"Turntables-{version}.zip"
    say(f"Упаковываю {name}…")
    archive = OUT / name
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(STAGE.rglob("*")):
            if f.is_file():
                z.write(f, pathlib.Path("Turntables") / f.relative_to(STAGE))
    shutil.rmtree(STAGE)
    say(f"Готово: {archive}  ({archive.stat().st_size / 1024 / 1024:.0f} МБ)")
    if args.publish:
        publish(archive, version, commit, whats_new, repo)


if __name__ == "__main__":
    main()
