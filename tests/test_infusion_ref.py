"""Инфузии изобретателя в справочнике, «Варианты умений»: набор и фильтры, карточка, таблица копируемых предметов, карандаш —
общий с листом героя. Наборы конструктора и повышения при этом не меняются."""
import html as H
import re
from common import *
import seed
from turntables import class_options as CO, classes_data as CD, dnd_data as D, full_texts as FT, magic_items as MI, reference as R

gm, pl = seed.gm, client("pl")
CTX = {"spell_nums": {}, "spell_checked": set(), "banned": set(), "rules": None, "camp": None}
AB = {"str": 10, "dex": 14, "con": 12, "int": 16, "wis": 10, "cha": 8}
card = lambda oid: f"/ref/options/infusion/{oid}"      # noqa: E731


def page(c, url):
    r = c.get(url)
    ok(r.status_code == 200, f"{url}: ответ {r.status_code}")
    t = H.unescape(r.get_data(as_text=True))
    r.close()
    return t


letters = lambda s: re.sub(r"[^0-9a-zа-яё]", "", s.lower())      # noqa: E731


def row(t, rid):
    """Строка списка справочника."""
    return next(x for x in t.split('<li class="ref-li"')[1:] if f'data-id="{rid}"' in x)


def edit(status=200, c=gm, **data):
    r = c.post("/brief", data=dict(data, csrf_token=c.t))
    ok(r.status_code == status, f"правка: ответ {r.status_code}")
    return r.get_json() if status == 200 else None


# --- список и фильтры ---
mine = [i for i in R.options_items(CTX) if i["id"].startswith("infusion/")]
ok(len(mine) == 16 and {i["id"][9:] for i in mine} == set(CD.INFUSIONS_BY_ID), "в «Вариантах умений» все 16 инфузий")
ok(all({"set:infusion", "cls:artificer", "src:TCoE"} <= set(i["f"].split()) and i["grp"] == "Инфузии" for i in mine), "метки набора, класса и источника")
levels = [CD.INFUSIONS_BY_ID[i["id"][9:]]["level"] for i in mine]
ok(levels == sorted(levels) and all(i["cols"] == [f"{n} ур.", "TCoE"] for i, n in zip(mine, levels)), "по уровням, уровень виден в строке")
groups = {g["key"]: dict(g["opts"]) for g in R.options_groups()}
ok(groups["set"]["infusion"] == "Инфузии" and groups["cls"]["artificer"] == "Изобретатель" and "TCoE" in groups["src"], "фильтры «Набор», «Класс», «Источник»")
t = page(pl, "/ref/options")
ok('data-n="слуга-гомункул' in t and 'value="set:infusion"' in t, "поиск по названию и фильтр есть у игрока")

# --- карточка ---
for i in CD.INFUSIONS:
    t = page(pl, card(i["id"]) + "?frag=1")
    where = f"«{i['name']}»"
    ok(f"<dd>{'со' if i['level'] == 2 else 'с'} {i['level']} уровня изобретателя</dd>" in t and f"<dd>{i['item']}</dd>" in t, f"{where}: с какого уровня и на какой предмет")
    ok(f"<dd>{'не нужна' if i['attune'] is False else 'нужна' if i['attune'] is True else i['attune']}</dd>" in t, f"{where}: настройка")
    ok(len(i["full"]) > len(i["desc"]) and i["full"] != i["desc"], f"{where}: полный текст длиннее краткого")
    ok(all(letters(line) in letters(re.sub(r"<[^>]+>", "", t)) for line in i["full"].split("\n")), f"{where}: полный текст в карточке целиком")
    ok(i["attune"] is not True or "астройка" in i["desc"], f"{where}: о настройке сказано и в краткой строке")
ok(pl.get(card("нет")).status_code == 404 and pl.get("/ref/options/infusion").status_code == 404, "незнакомая инфузия — 404")
t = page(gm, card("mind_sharpener") + "/print")
ok("Усилитель разума" in t and "brf-pen" not in t, "печатается, без карандаша")

# --- таблица «Копии» ---
t = page(pl, card("replicate_item"))
part = t.split('<div class="ref-copies">')[1].split("</article>")[0]
tables = re.findall(r"<caption>(.*?)</caption>(.*?)</table>", part, re.S)
ok([c for c, _b in tables] == [f"С{'о' if n == 2 else ''} {n} уровня изобретателя" for n in (2, 6, 10, 14)], "таблицы по уровням: 2, 6, 10, 14")
got = [(re.sub(r"<[^>]+>", "", a).strip(), int(re.search(r"\d+", cap)[0]), b == "нужна")
       for cap, body in tables for a, b in re.findall(r"<tr><td>(.*?)</td><td[^>]*>(.*?)</td></tr>", body)]
ok(got == [(n, lv, at) for lv0 in (2, 6, 10, 14) for _i, n, lv, at in CD.REPLICATE_ITEMS if lv == lv0], f"все {len(got)} предметов, уровень и настройка — как в правилах")
links = re.findall(r'href="/ref/magic/([^"]+)"', part)
ok(len(links) == len(CD.REPLICATE_ITEMS) == len(set(links)), "каждое название ведёт на свою карточку магического предмета")
ok(all(pl.get(f"/ref/magic/{x}").status_code == 200 for x in links), "карточки открываются")
wrong = [x["name"] for _l, rows in R.replicate_table() for x in rows if bool(MI.entry(x["id"])[1].get("attune")) != x["attune"]]
ok(not wrong, f"настройка — та же, что на карточке предмета ({wrong})")
ok("ref-copies" not in page(pl, card("homunculus")), "у других инфузий таблицы нет")
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": "options/infusion/replicate_item"}, headers={"X-Requested-With": "fetch"})
tv = gm.get("/tv/frame").get_json()["html"]
ok(r.status_code == 200 and tv.count("<caption>") == 4 and "Сумка хранения" in tv and "/ref/magic/" not in tv, "на телевизоре таблицы есть, ссылок нет")

# --- наборы конструктора и повышения прежние ---
ok(R.INFUSION_SET not in CO.OPTIONS and not any(i["id"] in s["by_id"] for i in CD.INFUSIONS for s in CO.OPTIONS.values() if "by_id" in s), "в наборы вариантов на выбор инфузии не попали")
with A.app.test_request_context():
    sent = D.client_data()["infusions"]
ok(len(sent) == len(CD.infusion_choices()) > 15 + len(CD.REPLICATE_ITEMS) and all("full" not in i for i in sent), "конструктору уходит только краткий текст")

# --- карандаш: одна правка на справочник и лист героя ---
art = seed.char("Мастеровой", seed.uid["pl"], {"class": "artificer", "race": "human", "subrace": "standard", "level": 6, "abilities_base": AB,
                                               "infusions": ["mind_sharpener", "homunculus", "replicate_item:bag_of_holding"]})
key, url, sheet = "n:mind_sharpener", card("mind_sharpener"), f"/character/{art}"
it = CD.INFUSIONS_BY_ID["mind_sharpener"]
short, full = it["desc"], it["full"]
box = lambda c: page(c, sheet).split('<div class="trk-label">Инфузии</div>')[1].split('<div class="trk-label">')[0]      # noqa: E731
t = box(pl)
ok("превращаете проваленную проверку" in t and t.count("Полное описание</summary>") == 3 and "brf-pen" not in t, "в листе — краткая строка, полный текст раскрывается")
ok("весит всегда 15" in t and "/ref/magic/bag-of-holding" in t and "Копия магического предмета «" not in t, "у копии видно, что делает предмет, и есть ссылка на его карточку")
ok(t.index("превращаете проваленную") < t.index("Полное описание</summary>") < t.index("возвращает внимание к заклинанию"), "полный текст спрятан под «Полное описание»")
ok(f'data-brief-edit="{key}"' in page(gm, url) and f'data-brief-edit="{key}"' in box(gm) and "brf-pen" not in page(pl, url), "карандаш у Мастера — один ключ в справочнике и в листе, у игрока его нет")
f = {x["id"]: x for x in gm.get("/brief", query_string={"key": key}).get_json()["fields"]}
ok(list(f) == ["summary", "full"] and (f["summary"]["value"], f["full"]["value"]) == (short, full), "в окне — «Кратко» и «Полное описание»")
edit(403, pl, key=key, full="взлом")
ok("hb:edit" not in row(page(gm, "/ref/options"), "infusion/mind_sharpener"), "до правки пометки нет")
edit(key=key, summary="Шлем помнит заклинание.", full="Шесть зарядов вместо четырёх.")
for c in (gm, pl):
    ok("Шлем помнит заклинание." in page(c, url) and "Шесть зарядов вместо четырёх." in page(c, url), "правка в карточке справочника")
    ok("Шлем помнит заклинание." in box(c) and "Шесть зарядов вместо четырёх." in box(c), "и в листе героя")
    ok("Изменено Мастером</span>" in page(c, url), "пометка «Изменено Мастером» над карточкой")
    li = row(page(c, "/ref/options"), "infusion/mind_sharpener")
    ok("hb:edit" in li and "изменено" in li and "Шлем помнит заклинание." in li, "в списке — пометка, фильтр «Изменено Мастером» и новая строка")
ok("hb:edit" not in row(page(gm, "/ref/options"), "infusion/homunculus"), "у соседней инфузии пометки нет")
f = {x["id"]: x for x in gm.get("/brief", query_string={"key": key}).get_json()["fields"]}
ok((f["summary"]["default"], f["full"]["default"]) == (short, full), "«Сбросить» помнит справочные тексты")
edit(key=key, summary="", full="")
ok((it["desc"], it["full"]) == (short, full) and "Изменено Мастером</span>" not in page(gm, url) and "hb:edit" not in row(page(gm, "/ref/options"), "infusion/mind_sharpener"), "после сброса — как было")

# --- прежняя правка (её единственный текст был кратким) переезжает в «Кратко», и только один раз ---
x("DELETE FROM text_edits")
x("DELETE FROM wiki_seeds WHERE id = 'infusion-summary'")
for k in (key, "c:artificer:2:Инфузии"):
    x("INSERT INTO text_edits (key, field, text, rev, updated_at) VALUES (?, 'full', 'Старая правка.', 900, ?)", (k, A.now()))
A.init_db()
ok({r["key"]: r["field"] for r in q("SELECT key, field FROM text_edits")} == {key: "summary", "c:artificer:2:Инфузии": "full"}, "правка инфузии стала краткой строкой, чужие не тронуты")
gm.get("/")
ok((it["desc"], it["full"]) == ("Старая правка.", full), "полный текст при этом справочный")
edit(key=key, full="Новый полный текст.")
A.init_db()
ok(sorted(r["field"] for r in q("SELECT field FROM text_edits WHERE key = ?", (key,))) == ["full", "summary"], "следующий запуск ничего не переносит")
print("ALL OK")
