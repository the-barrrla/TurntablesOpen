"""Предел длины у полей (27.12.2026): сайт предупреждает, а не обрезает молча (static/limits.js). Здесь — то, что держит сервер:
у НПС длинные поля до 30 000 знаков, перевод строки считается одним знаком, предел в поле — тот же, что на сервере."""
import json
import os
import re

import seed
from common import A, client, ok, q

cid, gm = seed.cid, seed.gm
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX = A.NPC_TEXT_MAX
LONG = ("appearance", "personality", "description", "gm_notes")
data = lambda n: json.loads(q("SELECT data FROM npcs WHERE id = ?", (n,))[0]["data"])
page = lambda c, url: c.get(url).get_data(as_text=True)


def full(ch):
    """Ровно предел, и каждый сотый знак — перевод строки, как его присылает браузер."""
    return ((ch * 99 + "\n") * (MAX // 100)).replace("\n", "\r\n")


# НПС: полная правка и быстрая из «Отряда»
ok(MAX == 30000, "предел длинных полей НПС — 30 000")
form = {"csrf_token": gm.t, "name": "Летописец", "campaign_id": cid, "listed": "1", "place": "scene", "show_name": "1", "show_description": "1"}
r = gm.post("/npc/new", data=dict(form, **{k: full(c) for k, c in zip(LONG, "абвг")}), content_type="multipart/form-data")
nid = q("SELECT MAX(id) i FROM npcs")[0]["i"]
d = data(nid)
ok(r.status_code == 302 and all(len(d[k]) == MAX and "\r" not in d[k] for k in LONG), "30 000 знаков с переводами строк сохраняются целиком, в заметках Мастера тоже")
gm.post(f"/npc/{nid}/quick", data={"csrf_token": gm.t, "name": "Летописец", "listed": "1", "show_description": "1", "description": full("д")})
ok(data(nid)["description"] == full("д").replace("\r\n", "\n"), "быстрая правка из «Отряда» — тоже целиком")
gm.post(f"/npc/{nid}/quick", data={"csrf_token": gm.t, "name": "Летописец", "listed": "1", "description": "е" * (MAX + 5)})
ok(len(data(nid)["description"]) == MAX, "больше предела сервер не хранит")

# предел в самих полях
html = page(gm, f"/npc/{nid}/edit")
ok(all(re.search(rf'<textarea name="{k}"[^>]*maxlength="{MAX}"', html) for k in LONG), "в правке НПС предел стоит у всех четырёх полей")
html = page(gm, f"/campaign/{cid}/party")
ok(all(re.search(rf'<textarea name="{k}"[^>]*maxlength="{MAX}"', html) for k in LONG[:3]), "в быстрой правке — тоже")

# лист героя: предел поля — тот же, что в clean_character_data
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
html = page(gm, f"/character/{hero}/edit")
want = {k: n for k, n in A._STR_LIMITS.items() if n >= 2000}
want.update({"personality." + k: n for k, n in A._PERSONALITY.items()}, **{"appearance.description": A._APPEARANCE["description"]})
for k, n in want.items():
    ok(f'data-bind="{k}" maxlength="{n}"' in html, f"лист героя: {k} — {n}")

# предупреждение подключено и на страницах без общего шаблона
for url, who in (("/", gm), ("/login", A.app.test_client()), (f"/character/{hero}/print", gm)):
    html = page(who, url)
    ok("limits.js" in html and "limits.css" in html, f"подсказка о пределе подключена: {url}")

# у каждого большого поля есть предел; без него — только там, где сервер хранит текст целиком
FREE = {("bestiary_edit.html", "notes"), ("campaign_edit.html", "summary"), ("edit.html", "content"), ("session_edit.html", "recap"),
        ("session_edit.html", "npcs"), ("wiki_base_edit.html", "content"), ("components.html", "")}
bare = []
for f in sorted(os.listdir(os.path.join(ROOT, "templates"))):
    if f.endswith(".html"):
        s = open(os.path.join(ROOT, "templates", f), encoding="utf-8").read()
        for m in re.finditer(r"<textarea\b((?:\{\{.*?\}\}|\{%.*?%\}|\"[^\"]*\"|[^>\"])*)>", s, re.S):
            name = (re.search(r'\bname="([^"]*)"', m[1]) or ["", ""])[1]
            if not re.search(r"maxlength=|data-max-rows=", m[1]) and (f, name) not in FREE:
                bare.append(f"{f}: {name or m[1][:60]}")
ok(not bare, "новое большое поле — с maxlength, как на сервере: " + "; ".join(bare))
print("ALL OK")
