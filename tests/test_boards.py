"""Доски вики — холсты Obsidian (turntables/boards.py): импорт .canvas, что видит игрок, поиск, ссылки, редактор, выгрузка."""
import io
import json
import re
import zipfile

from common import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def board_json(html):
    """JSON доски, вшитый в страницу (русский там кодами \\uXXXX — раскодируем)."""
    m = re.search(r'<script type="application/json" data-board-json>(.*?)</script>', html, re.S)
    return json.loads(m.group(1)) if m else None


def text_of(data):
    return json.dumps(data, ensure_ascii=False)


canvas = {
    "nodes": [
        {"id": "g1", "type": "group", "x": -100, "y": -100, "width": 900, "height": 600, "label": "Фракции", "color": "4"},
        {"id": "t1", "type": "text", "x": 0, "y": 0, "width": 300, "height": 120, "text": "## Совет\nСм. [[Барон Штейн|барона]]. %% предатель — казначей %%",
         "color": "1", "unknown": "мусор"},
        {"id": "t2", "type": "text", "x": 400, "y": 0, "width": 300, "height": 120, "text": "%% только для Мастера: культ в подвале %%"},
        {"id": "f1", "type": "file", "x": 0, "y": 200, "width": 400, "height": 300, "file": "Development/Фракции и NPC/NPC/Барон Штейн.md"},
        {"id": "f2", "type": "file", "x": 450, "y": 200, "width": 300, "height": 100, "file": "Development/Мастерская/Черновики/Идеи.md"},
        {"id": "f3", "type": "file", "x": 450, "y": 320, "width": 200, "height": 200, "file": "attachments/brod.png"},
        {"id": "f4", "type": "file", "x": 900, "y": 0, "width": 200, "height": 80, "file": "Нет такой.md"},
        {"id": "l1", "type": "link", "x": 900, "y": 200, "width": 300, "height": 80, "url": "https://example.org/wiki"},
        {"id": "l2", "type": "link", "x": 900, "y": 300, "width": 300, "height": 80, "url": "javascript:alert(1)"},
        {"id": "t1", "type": "text", "x": 5, "y": 5, "width": 10, "height": 10, "text": "повтор номера"},
        {"id": "bad", "type": "iframe", "x": 0, "y": 0, "width": 10, "height": 10},
        {"id": "big", "type": "text", "x": 1e12, "y": "abc", "width": -5, "height": 1e9, "text": "края"},
    ],
    "edges": [
        {"id": "e1", "fromNode": "t1", "fromSide": "right", "toNode": "t2", "toSide": "left", "label": "тайно связан"},
        {"id": "e2", "fromNode": "t1", "toNode": "f1", "toEnd": "arrow", "color": "#ff0000"},
        {"id": "e3", "fromNode": "t1", "toNode": "нет"},
        {"id": "e4", "fromNode": "f1", "toNode": "f1"},
        {"id": "e5", "fromNode": "l1", "toNode": "f4", "fromSide": "наискосок"},
    ],
}

# ---------- импорт хранилища с доской ----------
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("Vault/Development/Фракции и NPC/NPC/Барон Штейн.md", "Местный правитель. Хромает.")
    z.writestr("Vault/Development/Мастерская/Черновики/Идеи.md", "Совсем секретно")
    z.writestr("Vault/Development/Фракции и NPC/Расклад.canvas", json.dumps(canvas, ensure_ascii=False))
    z.writestr("Vault/Development/География/Карта.md", "Заметка о карте. Доска: [[Карта.canvas]], ещё [[Карта.canvas|схема]].")
    z.writestr("Vault/Development/География/Карта.canvas", json.dumps({"nodes": [{"id": "a", "type": "text", "x": 0, "y": 0, "width": 200,
                                                                                 "height": 60, "text": "Север"}], "edges": []}))
    z.writestr("Vault/Development/Сломанная.canvas", "{не json")
    z.writestr("Vault/attachments/brod.png", png)
buf.seek(0)
r = gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": A.OBSIDIAN_SKIP,
                                   "archive": (buf, "vault.zip")}, content_type="multipart/form-data")
ok(r.status_code == 302, "импорт архива с досками")
B = {a["title"]: a for a in q("SELECT * FROM articles WHERE kind='board'")}
ok(set(B) == {"Расклад", "Карта (доска)"}, "доски импортированы; доска с именем заметки — «Карта (доска)»")
ok(q("SELECT kind FROM articles WHERE title='Карта'")[0]["kind"] == "", "заметка «Карта» осталась статьёй")
ok(all(b["is_secret"] for b in B.values()) and B["Расклад"]["category"] == "Фракции и NPC", "доски скрыты, раздел — по папке")
d = json.loads(B["Расклад"]["content"])
ids = [n["id"] for n in d["nodes"]]
ok(ids == ["g1", "t1", "t2", "f1", "f2", "f3", "f4", "l1", "l2", "big"], "чистка: повтор номера и неизвестный вид карточки выброшены")
ok("unknown" not in d["nodes"][1] and d["nodes"][1]["color"] == "1", "лишние поля выброшены, цвет сохранён")
ok(d["nodes"][8]["url"] == "", "адрес не http(s) — выброшен")
big = d["nodes"][-1]
ok(big["x"] == 1_000_000 and big["y"] == 0 and big["width"] == 20 and big["height"] == 50_000, "координаты и размеры — в пределах")
ok(d["nodes"][5]["tt_image"].startswith("obs-") and d["nodes"][5]["file"] == "attachments/brod.png", "картинка доски загружена на сайт")
eids = [e["id"] for e in d["edges"]]
ok(eids == ["e1", "e2", "e5"], "стрелки к несуществующей карточке и сама к себе — выброшены")
ok("fromSide" not in d["edges"][2] and d["edges"][1]["color"] == "#ff0000", "неверная сторона выброшена, свой цвет сохранён")
flashes = gm.get("/wiki").get_data(as_text=True)
ok("досок 2" in flashes and "Сломанная.canvas" in flashes, "в итоге импорта — число досок и сломанный файл")

# ---------- показ Мастеру ----------
h = gm.get("/wiki/Расклад").get_data(as_text=True)
bd = board_json(h)
ok(bd and 'data-mode="view"' in h and "board.js" in h, "Мастер видит доску")
vt = {n["id"]: n["v"] for n in bd["nodes"]}
ok("предатель" in vt["t1"]["html"] and vt["t1"].get("secret"), "Мастер видит тайное в карточке с пометкой")
ok("t2" in vt and "культ в подвале" in vt["t2"]["html"], "и карточку из одного тайного текста")
ok("Хромает" in vt["f1"]["html"] and vt["f1"]["url"].endswith("/wiki/%D0%91%D0%B0%D1%80%D0%BE%D0%BD%20%D0%A8%D1%82%D0%B5%D0%B9%D0%BD"), "карточка-статья — с текстом и ссылкой")
ok(vt["f2"].get("secret") and "Совсем секретно" in vt["f2"]["html"], "скрытая статья у Мастера — с текстом и пометкой")
ok(vt["f3"]["img"].startswith("/uploads/obs-"), "картинка")
ok(vt["f4"]["state"] == "missing" and "/edit/" in vt["f4"]["url"], "ненаписанная статья — ссылка «создать»")
ok(vt["l1"]["host"] == "example.org", "ссылка на сайт")
ok("Скачать для Obsidian" in h and "Показать на ТВ" not in h, "скрытую доску на ТВ не показать, скачать можно")
ok(pl.get("/wiki/Расклад").status_code == 404, "игрок скрытую доску не видит")
ok(pl.get("/board/edit/Расклад").status_code == 403 and pl.get("/board/new").status_code == 403, "редактор — только Мастеру")

# ---------- публикация и вид игрока ----------
gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "publish", "aid": [str(B["Расклад"]["id"])]})
x("UPDATE articles SET is_secret=0 WHERE title='Барон Штейн'")
hp = pl.get("/wiki/Расклад").get_data(as_text=True)
bp = board_json(hp)
vp = {n["id"]: n["v"] for n in bp["nodes"]}
tp = text_of(bp)
ok("предатель" not in tp and "культ в подвале" not in tp, "игрок не видит тайного на доске")
ok(all("text" not in n and "file" not in n for n in bp["nodes"]) and "Черновики" not in tp, "игроку не уходят исходный текст карточек и пути файлов в хранилище")
ok("t2" not in vp and "e1" not in [e["id"] for e in bp["edges"]], "карточка из одного тайного текста пропала вместе со стрелкой")
ok("тайно связан" not in tp, "и подпись этой стрелки тоже")
ok(vp["f2"] == {"title": "Идеи", "state": "hidden"}, "скрытая статья — только название, без текста и ссылки")
ok("Совсем секретно" not in tp, "текст скрытой статьи не утёк")
ok("Хромает" in vp["f1"]["html"], "опубликованная статья в карточке видна")
ok("secret" not in tp.replace("gm-secret", ""), "пометок «тайное» у игрока нет")
hv = gm.get("/wiki/Расклад?as=player").get_data(as_text=True)
ok("предатель" not in text_of(board_json(hv)) and "Так доску видят игроки" in hv, "Мастер может посмотреть как игрок")

# ---------- поиск, список, ссылки ----------
sr = pl.get("/search?q=Совет").get_data(as_text=True)
ok("Расклад" in sr, "игрок находит доску по тексту карточки")
ok("Расклад" not in pl.get("/search?q=казначей").get_data(as_text=True).split("<main")[1], "но не по тайному")
ok("Расклад" in gm.get("/search?q=казначей").get_data(as_text=True), "Мастер находит и по тайному")
lst = gm.get("/articles").get_data(as_text=True)
ok("доска</span>" in lst and "Доска: 9 карточек" in lst, "в списке статей — пометка «доска» и число карточек")
x("UPDATE articles SET is_secret=0 WHERE title IN ('Карта', 'Карта (доска)')")
hk = pl.get("/wiki/Карта").get_data(as_text=True)
ok('href="/wiki/%D0%9A%D0%B0%D1%80%D1%82%D0%B0%20(%D0%B4%D0%BE%D1%81%D0%BA%D0%B0)">Карта (доска)</a>' in hk or "Карта%20(%D0%B4%D0%BE%D1%81%D0%BA%D0%B0)" in hk,
   "[[Карта.canvas]] в заметке ведёт на доску")
ok(">схема</a>" in hk, "и с другим текстом ссылки")
ok("Барон Штейн" in gm.get("/wiki/Барон Штейн").get_data(as_text=True) and "Расклад" in pl.get("/wiki/Барон Штейн").get_data(as_text=True),
   "у статьи — обратная ссылка с доски")

# ---------- редактор ----------
ok(gm.get("/edit/Расклад").headers["Location"].endswith("/board/edit/%D0%A0%D0%B0%D1%81%D0%BA%D0%BB%D0%B0%D0%B4"), "«Изменить» ведёт в редактор доски")
he = gm.get("/board/edit/Расклад").get_data(as_text=True)
ok('data-mode="edit"' in he and "data-bde-cfg" in he and "bde-titles" in he, "редактор открывается")
cfg = json.loads(re.search(r'<script type="application/json" data-bde-cfg>(.*?)</script>', he, re.S).group(1))
row = q("SELECT * FROM articles WHERE title='Расклад'")[0]
ok(cfg["base"] == row["updated_at"] and cfg["urls"]["save"] == f"/board/{row['id']}/save", "настройки редактора")
rr = gm.post("/board/render", data={"csrf_token": gm.t, "nodes": (io.BytesIO(json.dumps([
    {"id": "n1", "type": "text", "x": 0, "y": 0, "width": 100, "height": 50, "text": "**жирно** [[Барон Штейн]]"},
    {"id": "n2", "type": "file", "x": 0, "y": 0, "width": 100, "height": 50, "file": "Карта (доска).canvas"}]).encode()), "n.json")},
    content_type="multipart/form-data").get_json()
ok(rr["ok"] and "<strong>жирно</strong>" in rr["nodes"]["n1"]["html"] and "wikilink" in rr["nodes"]["n1"]["html"], "предпросмотр текста карточки")
ok(rr["nodes"]["n2"]["state"] == "board" and rr["nodes"]["n2"]["title"] == "Карта (доска)", "карточка-доска")


def save(data, **form):
    f = dict(csrf_token=gm.t, title=form.pop("title", "Расклад"), category="Фракции и NPC", base=form.pop("base", ""),
             board=(io.BytesIO(json.dumps(data, ensure_ascii=False).encode()), "board.json"))
    f.update(form)
    return gm.post(f"/board/{row['id']}/save", data=f, content_type="multipart/form-data", headers={"X-Requested-With": "fetch"})


x("UPDATE articles SET updated_at='2026-01-01 00:00:00' WHERE id=?", (row["id"],))      # чтобы «старая версия» точно отличалась
row = q("SELECT * FROM articles WHERE title='Расклад'")[0]
d2 = json.loads(row["content"])
d2["nodes"].append({"id": "new1", "type": "text", "x": 1200, "y": 0, "width": 200, "height": 60, "text": "Новое", "v": {"html": "<script>"}})
d2["edges"].append({"id": "new-e", "fromNode": "new1", "toNode": "f1"})
r = save(d2, base=row["updated_at"])
j = r.get_json()
ok(r.status_code == 200 and j["ok"], "доска сохранена")
row2 = q("SELECT * FROM articles WHERE title='Расклад'")[0]
d3 = json.loads(row2["content"])
ok(d3["nodes"][-1] == {"id": "new1", "type": "text", "x": 1200, "y": 0, "width": 200, "height": 60, "text": "Новое"}, "сохранено без v и лишнего")
ok(row2["is_secret"] == 0, "видимость — как в форме (без флажка — опубликована)")
ok(q("SELECT comment FROM revisions WHERE article_id=? ORDER BY id DESC LIMIT 1", (row["id"],))[0]["comment"] == "Правка доски", "версия в истории")
r = save(d2, base=row["updated_at"])
ok(r.status_code == 409 and r.get_json()["conflict"], "сохранение со старой версией — конфликт")
r = save(d2, base=row["updated_at"], force="1")
ok(r.status_code == 200, "можно сохранить поверх")
ok(save(d2, title="Плохое [имя]", base=j["updated_at"]).status_code == 400, "название проверяется")
ok(save(d2, title="Барон Штейн", base=j["updated_at"]).status_code == 400, "название не может совпасть с другой статьёй")
r = gm.post(f"/board/{row['id']}/save", data={"csrf_token": gm.t, "board": (io.BytesIO(b"{oops"), "b.json")},
            content_type="multipart/form-data")
ok(r.status_code == 400 and not r.get_json()["ok"], "сломанный JSON не сохраняется")
# переименование доски: ссылки в других статьях обновляются
x("UPDATE articles SET content = content || ' И [[Расклад]].' WHERE title='Барон Штейн'")
with A.app.test_request_context():
    A.save_links(A.get_db(), q("SELECT id FROM articles WHERE title='Барон Штейн'")[0]["id"],
                 q("SELECT content FROM articles WHERE title='Барон Штейн'")[0]["content"])
    A.get_db().commit()
r = save(d2, title="Расклад сил")
ok(r.get_json()["view"].endswith("/wiki/%D0%A0%D0%B0%D1%81%D0%BA%D0%BB%D0%B0%D0%B4%20%D1%81%D0%B8%D0%BB"), "доска переименована")
ok("[[Расклад сил|Расклад]]" in q("SELECT content FROM articles WHERE title='Барон Штейн'")[0]["content"], "ссылка на доску в статье обновилась")
# переименование статьи: карточка-статья на доске следует за ней
r = gm.post("/edit/Барон Штейн", data={"csrf_token": gm.t, "title": "Барон фон Штейн", "category": "", "content": "Местный правитель. Хромает.",
                                     "update_links": "1", "action": "save"})
ok(r.status_code == 302, "статья переименована")
d4 = json.loads(q("SELECT content FROM articles WHERE id=?", (row["id"],))[0]["content"])
f1 = next(n for n in d4["nodes"] if n["id"] == "f1")
t1 = next(n for n in d4["nodes"] if n["id"] == "t1")
ok(f1["file"] == "Development/Фракции и NPC/NPC/Барон фон Штейн.md", "карточка-статья на доске переименована")
ok("[[Барон фон Штейн|барона]]" in t1["text"], "и ссылка в тексте карточки")

# ---------- версии, выгрузка, новая доска ----------
rev = q("SELECT id FROM revisions WHERE article_id=? ORDER BY id LIMIT 1", (row["id"],))[0]["id"]
hr = gm.get(f"/revision/{rev}").get_data(as_text=True)
ok("Версия доски" in hr and board_json(hr) is not None, "старая версия доски показывается доской")
r = gm.post(f"/revision/{rev}", data={"csrf_token": gm.t})
ok(r.status_code == 302 and json.loads(q("SELECT content FROM articles WHERE id=?", (row["id"],))[0]["content"])["nodes"][-1]["id"] == "big",
   "доску можно вернуть к старой версии")
r = gm.get(f"/board/{row['id']}/canvas")
cv = json.loads(r.get_data())
ok("attachment" in r.headers["Content-Disposition"] and ".canvas" in r.headers["Content-Disposition"], "доска скачивается файлом .canvas")
ok(all("tt_image" not in n for n in cv["nodes"]) and any(n.get("file") == "attachments/brod.png" for n in cv["nodes"]), "без пометок сайта")
r.close()
ok(pl.get(f"/board/{row['id']}/canvas").status_code == 403, "игроку скачать нельзя")
r = gm.post("/board/new", data={"csrf_token": gm.t, "title": "План приключения", "category": "Мастерская", "is_secret": "1"})
ok(r.status_code == 302 and "/board/edit/" in r.headers["Location"], "новая пустая доска — сразу в редактор")
nb = q("SELECT * FROM articles WHERE title='План приключения'")[0]
ok(nb["kind"] == "board" and nb["is_secret"] == 1 and json.loads(nb["content"]) == {"nodes": [], "edges": []}, "пустая скрытая доска")
r = gm.post("/board/new", data={"csrf_token": gm.t, "title": "", "category": "",
                                "canvas": (io.BytesIO(json.dumps(canvas, ensure_ascii=False).encode()), "Связи.canvas")},
            content_type="multipart/form-data")
ok(r.status_code == 302 and len(json.loads(q("SELECT content FROM articles WHERE title='Связи'")[0]["content"])["nodes"]) == 10,
   "доска из файла .canvas, название — из имени файла")
r = gm.post("/board/new", data={"csrf_token": gm.t, "title": "Ещё", "canvas": (io.BytesIO(b"oops"), "x.canvas")}, content_type="multipart/form-data")
ok(r.status_code == 200 and "не похоже на доску" in r.get_data(as_text=True), "не доска — понятная ошибка")
ok("Новая доска" in gm.get("/wiki").get_data(as_text=True), "на главной вики — кнопка новой доски")

# ---------- телевизор ----------
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "wiki", "arg": "Расклад сил"}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 200, "доску можно вывести на телевизор")
F = gm.get("/tv/frame").get_json()["html"]
bt = board_json(F)
ok(bt and 'data-mode="tv"' in F and "предатель" not in text_of(bt) and "Совет" in text_of(bt), "на телевизоре — доска глазами игроков")
ok("board.js" in gm.get("/tv").get_data(as_text=True), "телевизор подключает скрипт доски")

# ---------- удаление ----------
r = gm.post("/delete/План приключения", data={"csrf_token": gm.t})
ok(r.status_code == 302 and not q("SELECT 1 FROM articles WHERE title='План приключения'"), "доска удаляется как статья")
print("ALL OK")
