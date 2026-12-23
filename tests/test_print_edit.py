"""Правка прямо на печатном листе (turntables/print_edit.py): личность, вещи, монеты, свои строки, «Не печатать»;
кому что можно; числа ведут в редактор."""
import json
import re
from common import *
import seed
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, pl, pl2 = seed.gm, client("pl"), client("pl2")
AB = {"str": 10, "dex": 14, "con": 12, "int": 10, "wis": 10, "cha": 16}
bard = seed.char("Певец", seed.uid["pl"], {"class": "bard", "subclass": "eloquence", "race": "tiefling", "level": 5, "abilities_base": AB,
                                           "personality": {"traits": "Шучу.", "ideals": "Свобода."}, "backstory": "Порт.", "languages": "Жаргон"})
URL = f"/character/{bard}/print/edit"
get = lambda what, c=pl: c.get(URL, query_string={"what": what})                                   # noqa: E731
post = lambda what, c=pl, **kw: c.post(URL, data=dict({"csrf_token": c.t, "what": what}, **kw))     # noqa: E731
hero = lambda: json.loads(q("SELECT data FROM characters WHERE id = ?", (bard,))[0]["data"])        # noqa: E731


def sheet(c=pl):
    return c.get(f"/character/{bard}/print").get_data(as_text=True)


# --- кому можно ---
ok(get("story", pl2).status_code == 403 and post("coins", pl2, gp="5").status_code == 403, "чужому герою — 403")
ok(get("ерунда").status_code == 404 and get("item:abc").status_code == 404 and get("item:999999").status_code == 404 and get("num:zzz").status_code == 404, "мусор — 404")
p, g = sheet(), sheet(gm)
ok("print-edit.js" in p and "briefs.js" not in p and "data-brief-edit" not in p.split('id="flow-src"')[1], "игроку — правка своего, без карандаша")
ok("briefs.js" in g and 'data-brief-edit="c:bard:1:Вдохновение барда"' in g and 'data-pe-skip="c:bard:1:Вдохновение барда"' in g, "Мастеру — карандаш у умений")

# --- личность и предыстория ---
j = get("story").get_json()
ok([f["id"] for f in j["fields"]] == ["traits", "ideals", "bonds", "flaws", "backstory"] and j["fields"][0]["value"] == "Шучу." and "только у этого героя" in j["note"], "окно личности")
rev = len(q("SELECT 1 FROM character_revisions WHERE character_id = ?", (bard,)))
ok(post("story", bonds="Лютня.\r\nМать.", backstory="Порт и море.").get_json()["ok"], "сохранено")
h = hero()
ok(h["personality"] == {"traits": "Шучу.", "ideals": "Свобода.", "bonds": "Лютня.\nМать."} and h["backstory"] == "Порт и море." and h["class"] == "bard", "изменились только тронутые поля")
ok(len(q("SELECT 1 FROM character_revisions WHERE character_id = ?", (bard,))) == rev + 1, "версия листа записана — можно вернуть")
post("lang", languages="Язык чаек")
ok(hero()["languages"] == "Язык чаек" and "Язык чаек" in sheet(), "свои языки")
ok(post("story", traits="x" * 5000).get_json()["ok"] and len(hero()["personality"]["traits"]) == 2000, "длина ограничена")
x("UPDATE characters SET approval = 'pending' WHERE id = ?", (bard,))
post("lang", languages="Язык чаек и крабов")
ok(q("SELECT approval FROM characters WHERE id = ?", (bard,))[0]["approval"] == "draft", "правка отправленного героя — отправить заново, как в редакторе")
x("UPDATE characters SET approval = 'approved' WHERE id = ?", (bard,))

# --- монеты ---
post("coins", gp="12", sp="3", cp="-4")
c = {f["id"]: f["value"] for f in get("coins").get_json()["fields"]}
ok((c["gp"], c["sp"], c["cp"]) == (12, 3, 0), f"монеты ({c})")
post("coins", gp="7")
c = {f["id"]: f["value"] for f in get("coins").get_json()["fields"]}
ok((c["gp"], c["sp"]) == (7, 3), "меняется только тронутая монета")

# --- вещи ---
ok(post("new", name="").status_code == 400, "без названия — отказ")
post("new", name="Рапира", qty="1")
post("new", name="Письмо от матери", qty="2")
it = {r["name"]: r for r in q("SELECT * FROM items WHERE owner_id = ? AND owner_kind = 'pc'", (bard,))}
rap, let = it["Рапира"], it["Письмо от матери"]
d = json.loads(rap["data"])
ok(rap["kind"] == "weapon" and d["srd"] == "rapier" and d["damage"] and d["proficient"], "вещь из справочника пришла со свойствами и владением")
ok(let["qty"] == 2 and json.loads(let["data"])["srd"] == "", "незнакомая — своя")
ok(f'data-pe="item:{rap["id"]}"' in sheet().split("Атаки и оружие")[1].split("</table>")[0], "строка атаки ведёт к своему оружию")
j = get(f"item:{let['id']}").get_json()
ok([f["id"] for f in j["fields"]] == ["name", "notes", "qty"] and j["remove"], "окно своей вещи")
post(f"item:{let['id']}", name="Письмо", notes="Пахнет морем.", qty="1")
r = q("SELECT * FROM items WHERE id = ?", (let["id"],))[0]
ok((r["name"], r["qty"], json.loads(r["data"])["notes"]) == ("Письмо", 1, "Пахнет морем."), "название, заметка и количество")
ok(post(f"item:{let['id']}", name="  ").status_code == 400, "пустое название — отказ")
j = get(f"item:{rap['id']}", gm).get_json()
ok([f["id"] for f in j["fields"]] == ["name", "desc", "qty"] and "на всём сайте" in j["note"], "Мастеру у вещи справочника — описание для всех")
ok("на всём сайте" not in get(f"item:{rap['id']}").get_json()["note"], "игроку — только своё")
other = seed.char("Чужой", seed.uid["pl2"], {"class": "bard"})
foreign = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Чужое', 'gear', 1, 0, '{}', 1, ?)", (other, A.now()))
ok(post(f"item:{foreign}", name="Моё").status_code in (403, 404) and post(f"remove:{foreign}").status_code in (403, 404)
   and post(f"remove:{foreign}", gm).status_code == 404, "чужая вещь через свой лист не меняется")
x("UPDATE items SET data = ? WHERE id = ?", (json.dumps(dict(d, unid=True, true_name="Жало")), rap["id"]))
ok([f["id"] for f in get(f"item:{rap['id']}").get_json()["fields"]] == ["qty"], "неопознанное: игроку только количество")
post(f"item:{rap['id']}", name="Взлом")
ok(q("SELECT name FROM items WHERE id = ?", (rap["id"],))[0]["name"] == "Рапира" and "Жало" not in json.dumps(get(f"item:{rap['id']}").get_json(), ensure_ascii=False), "и настоящее имя не видно")
ok(post(f"remove:{let['id']}").get_json()["ok"] and not q("SELECT 1 FROM items WHERE id = ?", (let["id"],)), "вещь убрана")

# --- «Не печатать» и обратно, свои строки ---
rid = "c:bard:2:Песнь отдыха"
ok(get("skill:" + rid).get_json()["skip"] == rid, "игроку — окно умения с «Не печатать»")
post("skip:" + rid)
s = sheet()
ok("Песнь отдыха</b>" not in s and f'data-pe-back="{rid}"' in s, "снятое ушло с листа и лежит в списке «Не печатаются»")
post("print:" + rid)
ok("Песнь отдыха</b>" in sheet() and "data-pe-back" not in sheet().split('<main')[0], "вернулось")
ok(post("skip:нет такого").status_code == 404, "неизвестная строка — 404")
post("own", own="Долг: 5 зм\nДАР ФЕИ - вопрос озеру")
ok(re.search(r'data-pe="own">Долг: 5 зм<', sheet()), "свои строки")

# --- числа ведут в редактор; в печать правка не попадает ---
j = get("num:abil").get_json()
ok(not j["fields"] and j["links"][0]["href"].endswith("/edit#sec-abilities") and post("num:abil").status_code == 400, "характеристики — ссылка в редактор")
page = gm.get(f"/character/{bard}/edit").get_data(as_text=True)
from turntables import print_edit
ok(all(f'id="sec-{sec}"' in page for _t, sec, _n in print_edit.NUMBERS.values() if sec) and 'id="sec-appearance"' in page, "разделы редактора, куда ведут ссылки, есть")
ok(post("story", pl, csrf_token="bad").status_code in (400, 403), "без знака страницы — отказ")
print("ALL OK")
