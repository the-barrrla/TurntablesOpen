"""Слежение за папкой Obsidian (turntables/vault_watch.py): настройка, проверка, «Посмотреть», правки с обеих сторон, удалённые,
переименованные, крайние случаи — и что в саму папку сайт ничего не пишет."""
import ast
import hashlib
import json
import re
import subprocess
import tempfile
import time
from datetime import datetime, timedelta

from common import *
import seed  # noqa: F401
from turntables import vault_watch as W

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
V = tempfile.mkdtemp(prefix="turntables-vault-")
atexit.register(shutil.rmtree, V, True)
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")
tick = [time.time() - 5000]


def put(rel, data):
    """Файл в «хранилище» — руками Мастера; время каждый раз новое."""
    path = os.path.join(V, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data if isinstance(data, bytes) else data.encode())
    tick[0] += 10
    os.utime(path, (tick[0], tick[0]))


def drop(rel):
    os.remove(os.path.join(V, *rel.split("/")))


def tree():
    """Папка целиком: имена, время, размер и содержимое."""
    out = {}
    for base, dirs, files in os.walk(V):
        for n in dirs + files:
            p = os.path.join(base, n)
            st = os.stat(p)
            out[os.path.relpath(p, V)] = (st.st_mtime_ns, st.st_size if n in files else 0,
                                          hashlib.sha1(open(p, "rb").read()).hexdigest() if n in files else "")
    return out


def post(url, c=None, **data):
    c = c or gm
    return c.post("/wiki/publish/obsidian/" + url, data={"csrf_token": c.t, **data})


def found():
    """{название: изменение} после новой проверки."""
    post("check")
    with A.app.test_request_context("/"):
        return {i["title"]: dict(i) for i in W.changes()}


def art(title):
    return (q("SELECT * FROM articles WHERE title = ?", (title,)) or [None])[0]


def pick(**acts):
    """Решить по названиям: pick(Барон="take")."""
    items = found()
    return post("apply", **{"pick-" + items[t.replace("_", " ")]["key"]: a for t, a in acts.items()})


def edit(title, text):
    a = art(title)
    r = gm.post("/edit/" + title, data={"csrf_token": gm.t, "title": title, "category": a["category"], "content": text, "comment": "правка",
                                        **({"is_secret": "1"} if a["is_secret"] else {})})
    assert r.status_code == 302


def banner():
    return gm.get("/wiki/publish/obsidian/state").get_json()["html"]


# ---------- пока папка не указана ----------
h = gm.get("/wiki").get_data(as_text=True)
ok("vault-slot" not in h, "папка не указана: на страницах ничего нет")
ok(post("check").status_code == 302 and not q("SELECT * FROM vault_files"), "и проверять нечего")
ok("Следить за папкой Obsidian" in gm.get("/wiki/publish").get_data(as_text=True), "карточка настройки — на странице импорта")

# ---------- настройка ----------
put("География/Поселения/Каменный Брод.md", "---\naliases: [Брод]\n---\nГородок у реки.\nМост каменный.\n\n![[brod.png]]\n\nСм. [[Барон]].\n")
put("Фракции и NPC/NPC/Барон.md", "Местный правитель.\n\n%% оборотень %%\n")
put("Templates/Шаблон.md", "{{title}}")
put(".obsidian/workspace.json", "{}")
put(".trash/Старое.md", "мусор")
put("attachments/brod.png", PNG)
put("Карта.canvas", json.dumps({"nodes": [{"id": "a", "type": "text", "text": "Тут [[Барон]]", "x": 0, "y": 0, "width": 200, "height": 60},
                                           {"id": "b", "type": "file", "file": "attachments/brod.png", "x": 300, "y": 0, "width": 200, "height": 60}],
                                "edges": [{"id": "e", "fromNode": "a", "toNode": "b"}]}))
put("Цены.csv", "Товар,Цена\nЭль,4 мм\n")
put("Книги.base", "views:\n  - type: table\n    name: Все\n")
r = post("settings", path="не путь", skip="")
ok("полный путь" in gm.get("/wiki/publish").get_data(as_text=True), "неполный путь не принимается")
for bad in (A.DATA_DIR, os.path.dirname(A.DATA_DIR), A.UPLOAD_DIR):
    post("settings", path=bad, skip="")
    ok("данные самого сайта" in gm.get("/wiki/publish").get_data(as_text=True) and not q("SELECT * FROM vault_watch WHERE path != ''"),
       "папку с данными сайта указать нельзя: сайт писал бы в неё")
snap = tree()
post("settings", path=f' "{V}" ', skip=A.OBSIDIAN_SKIP)
h = gm.get("/wiki/publish").get_data(as_text=True)
ok(q("SELECT path FROM vault_watch")[0]["path"] == os.path.normpath(V), "путь в кавычках из Проводника понят")
ok("Папка найдена:" in h and "2 заметки, 1 доска, 1 таблица, 1 база" in h, "видно, что папка найдена и сколько в ней заметок")

# ---------- новые ----------
items = found()
ok(set(items) == {"Каменный Брод", "Барон", "Карта", "Цены", "Книги"} and all(i["state"] == "new" for i in items.values()),
   "новые: заметки, доска, таблица и база; шаблоны, .obsidian и .trash пропущены")
ok(not art("Барон"), "сам сайт ничего не импортирует")
ok("5 новых заметок" in banner() and "Импортировать" in banner(), "плашка у Мастера")
keys = re.search(r'name="keys" value="([^"]+)"', banner()).group(1)
post("apply", keys=keys)
ok(all(art(t) and art(t)["is_secret"] for t in items), "«Импортировать» берёт всё новое, и всё скрыто от игроков")
ok("/uploads/obs-" in art("Каменный Брод")["content"] and art("Каменный Брод")["category"] == "География / Поселения", "картинка и раздел — как у ручного импорта")
ok("tt_image" in art("Карта")["content"] and art("Карта")["kind"] == "board" and art("Цены")["kind"] == "sheet" and art("Книги")["kind"] == "base",
   "доска, таблица и база")
ok(art("Барон")["source"] == "Фракции и NPC/NPC/Барон.md", "путь — от корня папки, верхняя не отрезана")
ok(any("импортом" in b["reason"] for b in A.list_backups()), "перед импортом — копия базы")
ok(found() == {} and banner() == "", "после импорта изменений нет")
ok(tree() == snap, "папка хранилища не тронута")

# ---------- права ----------
for url in ("", "/state", "/diff/0123456789abcdef"):
    ok(pl.get("/wiki/publish/obsidian" + url).status_code == 403, f"игроку нельзя: {url or 'список'}")
for url in ("settings", "check", "later", "apply"):
    ok(post(url, c=pl, path="C:\\").status_code == 403, f"игроку нельзя: {url}")

# ---------- изменённая ----------
gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "publish", "aid": [str(art("Каменный Брод")["id"])]})
put("География/Поселения/Каменный Брод.md", "---\naliases: [Брод]\n---\nГородок у реки.\nМост деревянный.\n\n![[brod.png]]\n\nСм. [[Барон]].\n")
items = found()
ok(list(items) == ["Каменный Брод"] and items["Каменный Брод"]["state"] == "changed", "опубликовали на сайте, текст поменяли в хранилище — просто «изменена»")
ok("изменена 1 заметка" in banner() and "Каменный Брод" in banner(), "плашка называет заметку")
for url in ("/", "/wiki", "/wiki/Каменный Брод"):
    hp = pl.get(url).get_data(as_text=True)
    ok("vault" not in hp and V not in hp and "хранилище Obsidian" not in hp, f"игрок не видит ни плашки, ни пути: {url}")
ok("vault-slot" in gm.get("/").get_data(as_text=True) and "vw-bar" in gm.get("/wiki").get_data(as_text=True), "у Мастера плашка на страницах сайта")
ok("vault-slot" not in gm.get("/wiki/Каменный Брод?as=player").get_data(as_text=True), "«как видят игроки» — без плашки")
d = gm.get("/wiki/publish/obsidian/diff/" + items["Каменный Брод"]["key"]).get_data(as_text=True)
ok("<del>каменный</del>" in d and "<ins>деревянный</ins>" in d, "«Посмотреть»: видно, какое слово поменялось")

# «Позже»
key = items["Каменный Брод"]["key"]
post("later", keys=key)
ok(banner() == "" and found() and banner() == "", "«Позже»: о том же не напоминает и после новой проверки")
put("Новая.md", "Свежая заметка")
found()
ok("Новая" in banner() and "Каменный Брод" not in banner(), "о новом изменении напоминает")
with A.app.test_request_context("/"):
    ok(not W.clock_due(), "часы считаются от «Позже»")
x("UPDATE vault_watch SET clock_at = ?", ((datetime.now() - timedelta(hours=4, minutes=1)).strftime("%Y-%m-%d %H:%M:%S"),))
with A.app.test_request_context("/"):
    ok(W.clock_due(), "прошло 4 часа — пора проверить")
    W.check(clock=True)
    ok(not W.clock_due(), "проверка по часам прошла")
ok("Каменный Брод" in banner() and "Новая" in banner(), "после проверки по часам напоминает снова")

# взять и пропустить
pick(Каменный_Брод="take", Новая="skip")
b = art("Каменный Брод")
ok("деревянный" in b["content"] and not b["is_secret"], "взяли: текст новый, видимость прежняя")
ok(any("каменный" in r["content"] for r in q("SELECT content FROM revisions WHERE article_id = ?", (b["id"],))), "прежняя версия в истории")
ok(not art("Новая") and banner() == "" and found()["Новая"]["skipped"], "пропущенная не импортирована и не напоминает о себе")
put("Новая.md", "Свежая заметка, дописана")
ok(not found()["Новая"]["skipped"] and "Новая" in banner(), "пропущенную снова изменили — напоминает")
pick(Новая="skip")
post("apply", **{"pick-" + found()["Новая"]["key"]: "back"})
ok(not found()["Новая"]["skipped"], "пропущенную можно вернуть в список")
pick(Новая="take")

# ---------- правили с обеих сторон ----------
edit("Барон", "Местный правитель. Правка сайта.")
ok(found() == {}, "правка только на сайте — не изменение хранилища")
put("Фракции и NPC/NPC/Барон.md", "Местный правитель. Правка хранилища.")
it = found()["Барон"]
ok(it["state"] == "both", "правили и там, и там")
ok("Импортировать" not in banner() and "Посмотреть" in banner(), "плашка не предлагает взять это одной кнопкой")
post("apply", keys=it["key"])
ok("Правка сайта" in art("Барон")["content"], "быстрый импорт не затирает правку сайта")
h = gm.get("/wiki/publish/obsidian").get_data(as_text=True)
radios = re.findall(rf'name="pick-{it["key"]}" value="(\w+)"( checked)?', h)
ok(radios == [("skip", ""), ("take", "")], "в списке спрашивает, какую версию оставить, и сам не выбирает")
pick(Барон="skip")
ok("Правка сайта" in art("Барон")["content"] and banner() == "", "«Как на сайте»: статья прежняя, больше не спрашивает")
put("Фракции и NPC/NPC/Барон.md", "Местный правитель. Правка хранилища 2.")
ok(found()["Барон"]["state"] == "both", "следующая правка хранилища — снова спросит")
pick(Барон="take")
ok("хранилища 2" in art("Барон")["content"], "«Из Obsidian»: текст из хранилища")
ok(any("Правка сайта" in r["content"] for r in q("SELECT content FROM revisions WHERE article_id = ?", (art("Барон")["id"],))), "версия сайта осталась в истории")
edit("Барон", "Одинаково.")
put("Фракции и NPC/NPC/Барон.md", "Одинаково.")
ok(found() == {}, "с обеих сторон написали одно и то же — спрашивать не о чем")
# текст статьи поменялся мимо истории правок: прежний всё равно сохраняется
x("UPDATE articles SET content = 'Мимо истории' WHERE title = 'Барон'")
put("Фракции и NPC/NPC/Барон.md", "Ещё новее.")
pick(Барон="take")
ok(any(r["content"] == "Мимо истории" for r in q("SELECT content FROM revisions WHERE article_id = ?", (art("Барон")["id"],))), "прежний текст попадает в историю, даже если его там не было")

# статья на сайте с тем же названием, что и новая заметка
gm.post("/edit/", data={"csrf_token": gm.t, "title": "Дракон", "content": "Написано на сайте", "category": ""})
put("Дракон.md", "Написано в Obsidian")
ok(found()["Дракон"]["state"] == "both", "заметка с названием статьи сайта: спросит, а не затрёт")
pick(Дракон="skip")

# статью переименовали на сайте: файл ложится в неё же, а не в новую
aid = art("Новая")["id"]
gm.post("/edit/Новая", data={"csrf_token": gm.t, "title": "Свежая", "category": "", "content": art("Новая")["content"], "is_secret": "1"})
put("Новая.md", "Третий вариант")
ok(found()["Свежая"]["state"] == "changed", "переименованная на сайте статья узнаётся")
pick(Свежая="take")
ok(art("Свежая")["id"] == aid and art("Свежая")["content"] == "Третий вариант" and not art("Новая"), "второй статьи не появилось")

# пока смотрели список, файл изменился ещё раз
put("Новая.md", "Четвёртый вариант")
key = found()["Свежая"]["key"]
put("Новая.md", "Пятый вариант")
post("apply", **{"pick-" + key: "take"})
ok(art("Свежая")["content"] == "Третий вариант", "непросмотренная версия не берётся")
pick(Свежая="take")

# ---------- вложения ----------
put("attachments/brod.png", PNG + b"\0")
ok(found()["Каменный Брод"]["state"] == "changed", "поменялась картинка — заметка тоже изменилась")
pick(Каменный_Брод="take", Карта="take")
A.UPLOAD_MAX_BYTES, was = 100, A.UPLOAD_MAX_BYTES
put("Большое.md", "Вот: ![[big.png]]")
put("attachments/big.png", PNG + b"\0" * 200)
found()
pick(Большое="take")
ok(art("Большое")["content"] == "Вот: [[big.png]]", "слишком большое вложение не загружается, заметка берётся")
A.UPLOAD_MAX_BYTES = was

# ---------- переименование и перенос ----------
bid = art("Барон")["id"]
edit("Свежая", "Служит: [[Барон]].")
put("Новая.md", "Служит: [[Барон]].")
found()
os.makedirs(os.path.join(V, "Архив"), exist_ok=True)
os.replace(os.path.join(V, "Дракон.md"), os.path.join(V, "Архив", "Дракон.md"))
ok(found()["Дракон"]["skipped"], "заметку переложили в другую папку — решать нечего, решение помнится")
os.replace(os.path.join(V, "Фракции и NPC", "NPC", "Барон.md"), os.path.join(V, "Фракции и NPC", "NPC", "Граф.md"))
items = found()
ok(items["Граф"]["state"] == "moved" and items["Граф"]["old_title"] == "Барон" and "Барон" not in items, "переименование узнаётся: не «новая» и «удалённая»")
pick(Граф="take")
ok(art("Граф")["id"] == bid and not art("Барон"), "та же статья под новым названием")
ok("[[Граф" in art("Свежая")["content"], "ссылки в других статьях поправлены")
put("Новая.md", "Служит: [[Граф]]. Верно.")
ok(found()["Свежая"]["state"] == "changed", "поправка ссылок не считается правкой Мастера")
pick(Свежая="take")
long = "Старый замок на холме. " * 6
put("Замок.md", long)
found(); pick(Замок="take")
drop("Замок.md"); put("Крепость.md", long + "Теперь в руинах.")
ok(found()["Крепость"]["state"] == "moved", "переименовали и дописали — всё равно переименование")
pick(Крепость="take")
ok("руинах" in art("Крепость")["content"] and not art("Замок"), "взяты и название, и текст")

# ---------- удалённые ----------
drop("Большое.md")
ok(found()["Большое"]["state"] == "gone" and art("Большое"), "удалённая в хранилище — только показана")
ok("удалена 1 заметка" in banner() and "Импортировать" not in banner(), "плашка так и говорит")
post("apply", keys=found()["Большое"]["key"])
ok(art("Большое"), "быстрый импорт ничего не удаляет")
pick(Большое="skip")
ok(art("Большое") and banner() == "" and found()["Большое"]["skipped"], "«Оставить»: статья на месте, больше не спрашивает")
post("apply", **{"pick-" + found()["Большое"]["key"]: "back"})
pick(Большое="drop")
ok(not art("Большое") and set(found()) == {"Дракон"}, "«Удалить»: статьи нет")

# статью удалили на сайте: файл без изменений о себе не напоминает
gm.post("/delete/Книги", data={"csrf_token": gm.t})
ok("Книги" not in found(), "удалили на сайте — сайт не навязывает её снова")

# ---------- папка пропала ----------
n = len(q("SELECT id FROM articles"))
os.rename(V, V + "-off")
post("check")
h = gm.get("/wiki/publish").get_data(as_text=True)
ok("Папка не найдена" in h and banner() == "" and len(q("SELECT id FROM articles")) == n, "диск отключён: ничего не «удалено», видно, что папки нет")
ok(post("apply", keys="0123456789abcdef").status_code == 302 and gm.get("/wiki").status_code == 200, "и страницы работают")
os.mkdir(V)
post("check")
ok(banner() == "" and q("SELECT error FROM vault_watch")[0]["error"] == "missing", "пустая папка вместо хранилища — тоже не «всё удалили»")
os.rmdir(V)
os.rename(V + "-off", V)
ok(set(found()) == {"Дракон"}, "папка вернулась — всё как было")

real = os.scandir


def denied(p):
    if str(p).startswith(os.path.join(V, "География")):
        raise PermissionError(13, "нет доступа")
    return real(p)


W.os.scandir = denied
ok("Каменный Брод" not in found(), "папка внутри не открылась — её заметки не «удалены»")
ok("Не открылись: География" in gm.get("/wiki/publish").get_data(as_text=True), "и это видно")
W.os.scandir = lambda p: (_ for _ in ()).throw(PermissionError(13, "нет доступа"))
post("check")
h = gm.get("/wiki/publish").get_data(as_text=True)
ok("Сайту нельзя читать эту папку" in h and (os.name != "nt" or "icacls" in h), "нет прав на папку — подсказка, как дать")
W.os.scandir = real
found()

# ---------- файл занят ----------
put("Граф.md", "Дубль")          # второй файл с тем же названием
put("Фракции и NPC/NPC/Граф.md", "Пишут прямо сейчас")
read = W.read


def locked(root, rel, *a, **k):
    if rel.endswith("NPC/Граф.md"):
        raise PermissionError(13, "занят")
    return read(root, rel, *a, **k)


W.read = locked
items = found()
ok("Граф" not in items, "занятый файл — не изменён и не удалён, проверим позже")
ok("Сейчас заняты" in gm.get("/wiki/publish").get_data(as_text=True), "и это видно")
W.read = read
items = found()
ok(items["Граф"]["state"] == "changed" and items["Граф"]["path"].startswith("Фракции"), "освободился — изменение найдено; дубль статью не перехватывает")
h = gm.get("/wiki/publish/obsidian").get_data(as_text=True)
ok("Не получится взять" in h and "такое же название" in h, "о втором файле с тем же названием сказано")
put("Плохая.md", b"\xff\xfe\x00\xd8")
found()
ok("не UTF-8" in gm.get("/wiki/publish/obsidian").get_data(as_text=True), "нечитаемая заметка — в списке с причиной")
drop("Плохая.md"); drop("Граф.md")
pick(Граф="take")

# ---------- ссылки за пределы ----------
out = tempfile.mkdtemp(prefix="turntables-outside-")
atexit.register(shutil.rmtree, out, True)
with open(os.path.join(out, "Чужое.md"), "w", encoding="utf-8") as fh:
    fh.write("секрет вне хранилища")
link = os.path.join(V, "Ссылка")
if os.name == "nt":
    subprocess.run(["cmd", "/c", "mklink", "/J", link, out], check=True, capture_output=True)
else:
    os.symlink(out, link)
ok(os.path.exists(os.path.join(link, "Чужое.md")) and "Чужое" not in found(), "ссылка на другую папку: за пределы хранилища сайт не выходит")
put("Хитрая.md", "![[../../wiki.db]] и ![[Ссылка/Чужое.md]]")
found(); pick(Хитрая="take")
ok("uploads" not in art("Хитрая")["content"], "вставка с ../ ничего не вытаскивает")
with A.app.test_request_context("/"):
    try:
        W.read(V, "Ссылка/Чужое.md")
        ok(False, "чтение по ссылке наружу")
    except OSError:
        ok(True, "и прочитать файл через такую ссылку нельзя")
os.rmdir(link) if os.name == "nt" else os.unlink(link)

# ---------- только чтение ----------
put("Свежачок.md", "Текст ![[brod.png]]"); drop("Хитрая.md")
snap = tree()
items = found()
gm.get("/wiki/publish/obsidian")
for i in items.values():
    gm.get("/wiki/publish/obsidian/diff/" + i["key"])
pick(Свежачок="take", Хитрая="drop")
post("settings", path=V, skip="Архив")
ok("Дракон" not in found(), "папку добавили в пропуски — её заметки не «удалены»")
post("settings", path="", skip="")
ok(tree() == snap, "проверка, просмотр, импорт, удаление статьи и смена настройки не меняют в папке ни байта")
src = ast.parse(open(W.__file__, encoding="utf-8").read())
calls = [n for n in ast.walk(src) if isinstance(n, ast.Call)]
opens = [n for n in calls if isinstance(n.func, ast.Name) and n.func.id == "open"]
ok(opens and all(len(n.args) == 2 and ast.literal_eval(n.args[1]) == "rb" for n in opens), "файлы открываются только на чтение")
ok({n.func.attr for n in calls if isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == "os"}
   <= {"scandir", "stat"}, "из os — только scandir и stat")
ok("vault-slot" not in gm.get("/wiki").get_data(as_text=True), "папку убрали — слежения нет")

# ---------- после ручного импорта ----------
gm.post("/delete/Каменный Брод", data={"csrf_token": gm.t})
V2 = tempfile.mkdtemp(prefix="turntables-vault2-")
atexit.register(shutil.rmtree, V2, True)
import io, zipfile  # noqa: E402
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    for n in ("Один", "Два", "Три"):
        z.writestr(f"Мир/{n}.md", f"{n}: как было")
buf.seek(0)
gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": "", "archive": (buf, "v.zip")}, content_type="multipart/form-data")
V = V2
put("Один.md", "Один: как было"); put("Два.md", "Два: новое в хранилище"); put("Три.md", "Три: новое в хранилище")
edit("Один", "Один: правка сайта"); edit("Три", "Три: правка сайта")
post("settings", path=V, skip="")
ok({t: i["state"] for t, i in found().items()} == {"Два": "changed", "Три": "both"}, "первая встреча после ручного импорта: что где правили, видно по истории статей")

# ручной импорт: дубли и чужие названия не затирают друг друга
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("М/а/Повтор.md", "первая"); z.writestr("М/б/Повтор.md", "вторая"); z.writestr("М/Карта.md", "заметка с названием доски")
buf.seek(0)
gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": "", "archive": (buf, "v.zip")}, content_type="multipart/form-data")
ok(art("Повтор")["content"] == "первая" and art("Карта")["kind"] == "board" and "nodes" in art("Карта")["content"],
   "ручной импорт: заметка не затирает доску, а второй файл с тем же названием — первый")
print("ALL OK")
