"""Обновление с сайта: сравнение версий, проверка выпуска, скачивание с проверкой, готовность для окна запуска,
зелёный «!» на кнопке перезапуска и окошко — только у Мастера (turntables/site_update.py, static/site-update.js)."""
import hashlib
import json
import pathlib
import shutil
import tempfile
import time
import urllib.error
import urllib.request

from common import *  # noqa: F401,F403
from turntables import site_update as SU

# ---------- версии и «Что нового» ----------
ok(SU.is_newer("11", "10") and not SU.is_newer("10", "10") and not SU.is_newer("9", "10"), "номера сравниваются числами")
ok(SU.is_newer("12", "9") and SU.is_newer("v11", "10"), "11 и 12 новее 9 и 10, приставка v не мешает")
ok(SU.is_newer("11", "2026.12.18.2") and not SU.is_newer("2026.12.18.2", "11"), "выпуски-даты старше любого номера")
ok(SU.is_newer("11", "") and not SU.is_newer("", "10") and not SU.is_newer("бета", "10"), "без своей версии — обновиться; не номер — не обновление")
ok(SU.is_newer("16.1", "16") and SU.is_newer("16.10", "16.9") and SU.is_newer("17", "16.10") and not SU.is_newer("16", "16.1")
   and not SU.is_newer("16.1", "16.1"), "номера с точкой: 16 < 16.1 < 16.9 < 16.10 < 17")
body = "## Что нового\n\n- Первое\n- Второе\n\n## Как поставить\n\n- не это"
ok(SU.whats_new(body) == [{"text": "Первое", "more": []}, {"text": "Второе", "more": []}],
   "пункты «Что нового» берутся из описания выпуска до следующего заголовка")
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("build_release", os.path.join(A.BASE_DIR, "tools", "build_release.py"))
BR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BR)
ok(BR.next_number({"v2026.12.18.3"}) == "4" and BR.next_number({"v15", "v9", "v2026.12.18.3"}) == "16"
   and BR.next_number({"v16", "v16.1"}) == "17", "следующий выпуск — целый номер")
ok(BR.next_number({"v15", "v16"}, minor=True) == "16.1" and BR.next_number({"v16", "v16.9", "v16.10"}, minor=True) == "16.11",
   "--minor — номер с точкой")
listed = ["Генераторы", {"text": "Исправление анимаций", "more": ["Меню «⋯» плавное", "Окна не дёргаются"]}, {"text": "Пусто"}]
notes = "## Что нового\n\n" + "".join(BR.note_item(i) for i in listed) + "\n## Как установить\n\n1. Скачайте"
ok("- Исправление анимаций\n  - Меню «⋯» плавное\n  - Окна не дёргаются\n" in notes, "в описании выпуска подробности — вложенным списком")
ok(SU.whats_new(notes) == [SU.item(i) for i in listed] and SU.whats_new(notes)[1]["more"] == ["Меню «⋯» плавное", "Окна не дёргаются"],
   "окошко обновления читает общий пункт вместе с подробностями")


# ---------- что вышло на GitHub ----------
def fake_root(version="10"):
    root = pathlib.Path(tempfile.mkdtemp())
    (root / "python").mkdir()
    (root / "python" / "python.exe").write_bytes(b"")
    (root / "UPDATE_REPO").write_text("someone/Turntables", encoding="utf-8")
    (root / "VERSION").write_text(version, encoding="utf-8")
    return root


root = fake_root()
u = SU.Updater(str(root), tempfile.mkdtemp(), 75)
ok(u.kind == "portable" and u.api.endswith("/repos/someone/Turntables/releases/latest"), "архив ищет выпуски своего репозитория")
release = {"tag_name": "v11", "body": body,
           "assets": [{"name": "Turntables-11.zip", "size": 2048, "browser_download_url": "https://example.invalid/t.zip",
                       "digest": "sha256:" + "ab" * 32}]}
u._get_json = lambda url: release
info = u._check_portable()
ok(info and info["version"] == "11" and info["items"] == [{"text": "Первое", "more": []}, {"text": "Второе", "more": []}] and info["size"] == 2048 and info["digest"] == "ab" * 32,
   "новый выпуск: номер, пункты, размер и контрольная сумма архива")
u._get_json = lambda url: dict(release, tag_name="v10")
ok(u._check_portable() is None, "тот же выпуск, что стоит, — не обновление")
u._get_json = lambda url: (_ for _ in ()).throw(OSError("нет сети"))
u.check()
ok(u.info is None, "без интернета проверка молчит")
ok(SU.Updater(tempfile.mkdtemp(), tempfile.mkdtemp(), 75).kind is None, "без своего Python и без git — проверять нечего")

# ---------- как часто: раз в 3,5 минуты, а когда лимит GitHub кончился — пауза до срока из его ответа ----------
ok(SU.CHECK_EVERY == 210, "проверка раз в 3,5 минуты")


def limited(code, **headers):
    v = SU.Updater(str(fake_root()), tempfile.mkdtemp(), 75)
    asked = []

    def answer(req, timeout=0):
        asked.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, code, "нет", {k.replace("_", "-"): x for k, x in headers.items()}, None)
    real, urllib.request.urlopen = urllib.request.urlopen, answer
    try:
        v.check()
        v.check()
    finally:
        urllib.request.urlopen = real
    return len(asked), v._quiet_until - time.time()


n, pause = limited(403, X_RateLimit_Remaining="0", X_RateLimit_Reset=str(int(time.time()) + 900))
ok(n == 1 and 850 < pause <= 900, "лимит кончился — до срока сброса GitHub не спрашивают")
n, pause = limited(429, Retry_After="5")
ok(n == 1 and 50 < pause <= 60, "пауза не короче минуты")
n, pause = limited(403, X_RateLimit_Remaining="0", X_RateLimit_Reset=str(int(time.time()) + 999999))
ok(n == 1 and 3500 < pause <= 3600, "и не дольше часа, даже если часы компьютера врут")
n, pause = limited(500)
ok(n == 2 and pause < 0, "обычная ошибка паузы не ставит: следующая проверка по расписанию")

# ---------- скачивание: архив, размер, контрольная сумма, ready.json, выход с кодом перезапуска ----------
payload = b"PK" + bytes(range(256)) * 40
src = pathlib.Path(tempfile.mkdtemp()) / "Turntables-11.zip"
src.write_bytes(payload)
good = {"kind": "portable", "version": "11", "title": "версия 11", "items": [], "size": len(payload),
        "url": src.as_uri(), "name": "Turntables-11.zip", "digest": hashlib.sha256(payload).hexdigest()}


def run_download(info):
    r = fake_root()
    exits = []
    up = SU.Updater(str(r), tempfile.mkdtemp(), 75, exit_fn=exits.append)
    up.info = info
    started, err = up.start()
    for _ in range(100):
        if up.progress["state"] != "download" and (exits or up.progress["state"] == "error"):
            break
        time.sleep(0.05)
    return r, up, exits, started


r, up, exits, started = run_download(good)
ready = json.loads((r / ".update" / "ready.json").read_text(encoding="utf-8"))
ok(started and up.progress["state"] == "ready" and exits == [75], "скачал — сайт выходит с кодом перезапуска")
ok(ready == {"kind": "portable", "version": "11", "zip": "Turntables-11.zip", "size": len(payload)}
   and (r / ".update" / "Turntables-11.zip").read_bytes() == payload, "окну запуска оставлены архив и ready.json")
r, up, exits, _ = run_download(dict(good, digest="00" * 32))
ok(up.progress["state"] == "error" and "контрольная сумма" in up.progress["error"] and not exits, "чужая контрольная сумма — ошибка, без перезапуска")
ok(not (r / ".update" / "ready.json").exists() and not list((r / ".update").glob("*.zip*")), "испорченный архив удалён, ставить нечего")
r, up, exits, _ = run_download(dict(good, size=len(payload) + 1, digest=""))
ok(up.progress["state"] == "error" and "не целиком" in up.progress["error"], "недокачанный архив — ошибка")

# ---------- ошибка замены файлов от окна запуска ----------
d = pathlib.Path(tempfile.mkdtemp())
(d / "update_result.json").write_text('{"ok": false, "version": "11", "why": "в архиве нет app.py"}', encoding="utf-8")
f = SU.Updater(str(fake_root()), str(d), 75).failed
ok(f and f["version"] == "11" and f["why"] == "в архиве нет app.py" and f["at"] and not (d / "update_result.json").exists(),
   "ошибку окна запуска сайт читает один раз и показывает Мастеру")

# ---------- по файлам: оглавление архива кусками, только изменённое, удаление пропавшего ----------
import io  # noqa: E402
import zipfile  # noqa: E402


def build_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, data in files.items():
            z.writestr("Turntables/" + rel, data)
    return buf.getvalue()


old_files = {"VERSION": b"10", "app.py": b"print(1)\n", "static/a.js": b"A" * 5000, "static/old.js": b"gone",
             "python/python.exe": b"", "static/big.bin": os.urandom(300_000)}
new_files = dict(old_files, **{"VERSION": b"11", "static/a.js": b"B" * 5000, "static/new.css": b"x{}"})
del new_files["static/old.js"]
blob = build_zip(new_files)
droot = fake_root()
for rel, data in old_files.items():
    (droot / rel).parent.mkdir(parents=True, exist_ok=True)
    (droot / rel).write_bytes(data)
for rel in ("data/wiki.db", "мои заметки.txt", "static/__pycache__/x.pyc"):
    (droot / rel).parent.mkdir(parents=True, exist_ok=True)
    (droot / rel).write_bytes(b"mine")
calls = []


def from_blob(url):
    def fetch(a, b, sink=None, progress=None):
        calls.append((a, b))
        data = blob[a:b]
        if sink is None:
            return data
        sink.write(data)
        if progress:
            progress(len(data))
    return fetch


with zipfile.ZipFile(SU.RangeFile(len(blob), from_blob(""))) as zf:
    plan = SU.plan_delta(str(droot), zf)
ok(sorted(r for r, _ in plan["changed"]) == ["VERSION", "static/a.js", "static/new.css"], "качается только новое и изменённое")
ok(plan["gone"] == ["static/old.js"], "удаляется только пропавшее из папок программы: data, файлы рядом и __pycache__ не трогаются")
ok(len(plan["spans"]) == 2 and plan["bytes"] < len(blob) / 2, "соседние изменённые файлы — одним куском, большой неизменённый пропущен")
ok(len(calls) <= 4, "оглавление архива — парой небольших запросов")

src12 = pathlib.Path(tempfile.mkdtemp()) / "Turntables-11.zip"
src12.write_bytes(blob)
info11 = {"kind": "portable", "version": "11", "title": "версия 11", "items": [], "size": len(blob), "url": src12.as_uri(),
          "name": "Turntables-11.zip", "digest": hashlib.sha256(blob).hexdigest()}


def delta_run(break_fetch=False):
    exits = []
    up = SU.Updater(str(droot), tempfile.mkdtemp(), 75, exit_fn=exits.append)
    up.range_fetch = from_blob
    up.info = dict(info11)
    up.plan = up._make_plan(up.info)
    st = up.status()
    if break_fetch:
        up.range_fetch = lambda url: (lambda a, b, sink=None, progress=None: (_ for _ in ()).throw(ValueError("нет кусков")))
    up.start()
    for _ in range(100):
        if exits:
            break
        time.sleep(0.05)
    ready = json.loads((droot / ".update" / "ready.json").read_text(encoding="utf-8"))
    return st, ready, exits


st, ready, exits = delta_run()
ok(st["delta"] and st["size_mb"] == 1, "окошко называет размер изменённого, а не всего архива")
ok(exits == [75] and ready["kind"] == "delta" and sorted(ready["files"]) == ["VERSION", "static/a.js", "static/new.css"]
   and ready["delete"] == ["static/old.js"], "ready.json для окна запуска: что заменить и что удалить")
ok((droot / ".update" / "delta" / "static" / "a.js").read_bytes() == b"B" * 5000 and not (droot / ".update" / "delta.part").exists(),
   "новые файлы ждут в .update/delta, временный файл убран")
shutil.rmtree(droot / ".update")
st, ready, exits = delta_run(break_fetch=True)
ok(exits == [75] and ready["kind"] == "portable" and (droot / ".update" / "Turntables-11.zip").read_bytes() == blob,
   "кусками не вышло — скачан архив целиком")
shutil.rmtree(droot / ".update")
up = SU.Updater(str(droot), tempfile.mkdtemp(), 75)
up.range_fetch = lambda url: (lambda a, b, sink=None, progress=None: (_ for _ in ()).throw(ValueError("нет кусков")))
up.info = dict(info11)
ok(up._make_plan(up.info) is None and not up.status()["delta"] and up.status()["size_mb"] == 1, "GitHub не отдаёт кусками — сразу архив целиком")
for rel, data in new_files.items():          # всё уже как в новой версии — качать нечего, план «целиком» не нужен
    (droot / rel).parent.mkdir(parents=True, exist_ok=True)
    (droot / rel).write_bytes(data)
(droot / "static" / "old.js").unlink()
same = SU.Updater(str(droot), tempfile.mkdtemp(), 75)
same.range_fetch = from_blob
ok(same._make_plan(dict(info11)) == {"version": "11", "full": True}, "свои файлы уже новые — проверка по файлам ничего не находит")

# ---------- страницы: значок, окошко, маршруты — только Мастер ----------
U = A.app.extensions["site_update"]
ok(U.kind is None, "сайт запущен не окном запуска — обновление с сайта выключено")
A.app.jinja_env.globals["RESTART_BY_BUTTON"] = True
gm = client("мастер-обновлений", admin=True)
pl = client("игрок-обновлений")
home = gm.get("/").get_data(as_text=True)
ok("upd-alert" not in home and "SITE_UPDATE" not in home, "выключено — ни значка, ни окошка")
U.kind = "portable"
U.info = None
home = gm.get("/").get_data(as_text=True)
ok("SITE_UPDATE" in home and "upd-alert" not in home and "если что-то зависло\"" in home, "обновлений нет: обычная кнопка, проверка тихо ждёт")
U.info = dict(good, items=["Первое"])
home = gm.get("/").get_data(as_text=True)
ok('class="upd-alert"' in home and 'data-update="11"' in home and "Обновление доступно|версия 11" in home,
   "вышло обновление: зелёный «!» на кнопке и подсказка «Обновление доступно»")
ok("site-update.js" in home and "site-update.css" in home and "SiteUpdate.offer()" in home, "кнопка при обновлении открывает окошко")
ph = pl.get("/").get_data(as_text=True)
ok("SITE_UPDATE" not in ph and "upd-alert" not in ph, "игрокам — ничего")
s = gm.get("/admin/update/status").get_json()
ok(s["available"] and s["version"] == "11" and s["items"] == ["Первое"] and s["size_mb"] == 1, "состояние для окошка")
ok(pl.get("/admin/update/status").status_code == 403 and pl.post("/admin/update/start", data={"csrf_token": pl.t}).status_code == 403,
   "игроку маршруты закрыты")
ok(gm.post("/admin/update/start").status_code == 400, "без CSRF-токена не обновить")
U.root = str(fake_root())
U.update_dir = str(pathlib.Path(U.root) / ".update")
exits = []
U.exit_fn = exits.append
r = gm.post("/admin/update/start", data={"csrf_token": gm.t})
for _ in range(100):
    if exits:
        break
    time.sleep(0.05)
ok(r.get_json() == {"ok": True} and exits == [75] and (pathlib.Path(U.update_dir) / "ready.json").exists(), "«Обновить» Мастера: скачал и перезапуск")
U.info, U.progress = None, None
ok(gm.post("/admin/update/start", data={"csrf_token": gm.t}).status_code == 400, "обновлений нет — нечего ставить")

# копия из git: ставит окно запуска (git pull), сайт только просит
U.info, U.progress, exits[:] = {"kind": "git", "version": "git-3", "title": "версия 12", "items": [], "size": 0}, None, []
gm.post("/admin/update/start", data={"csrf_token": gm.t})
time.sleep(1.8)
ok(json.loads((pathlib.Path(U.update_dir) / "ready.json").read_text(encoding="utf-8")) == {"kind": "git"} and exits == [75],
   "копия из git: ready.json для git pull и перезапуск")
print("ALL OK")
