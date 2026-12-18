"""Раздел 16: подача повышения уровня — шапка с эмблемой класса и коротким резюме получаемого, блоки
«Получите автоматически» (карточки с источником и причиной) и «Нужно выбрать» (решения со счётчиками), итоговая
карточка после сохранения (рост чисел, полученное, заставка — только на ней) и «Последние приобретения» листа героя
(«Новое с N-го уровня» с отметками «прочитано», история по уровням)."""
import json
import os
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import levelup_view as V

gm = seed.gm
cid = seed.cid
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
BASE = {"race": "human", "abilities_base": {"str": 12, "dex": 16, "con": 14, "int": 14, "wis": 14, "cha": 14}}


def setup(**data):
    """Переписать героя игрока pl под нужный класс и уровень; вернуть (герой, план повышения)."""
    data = dict(BASE, **data)
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), hero))
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(hero)
        return ch, A.levelup_plan(ch)


def gist(**data):
    ch, plan = setup(**data)
    return {g["key"]: g["text"] for g in V.gist(ch["calc"], plan)}


def page():
    """Открыть страницу повышения героя под Мастером (заявка создаётся заново)."""
    x("DELETE FROM levelups WHERE character_id = ?", (hero,))
    lvl = json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])["level"]
    x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, hero, lvl, A.now()))
    lid = q("SELECT id FROM levelups ORDER BY id DESC LIMIT 1")[0]["id"]
    return lid, gm.get(f"/levelup/{lid}").get_data(as_text=True)


# ---------- шапка: резюме уровня ----------
ok(V.plural(1, "а", "б", "в") == "а" and V.plural(3, "а", "б", "в") == "б" and V.plural(11, "а", "б", "в") == "в"
   and V.plural(22, "а", "б", "в") == "б" and V.plural(5, "а", "б", "в") == "в", "склонение по числу")

CLERIC = {"class": "cleric", "subclass": "twilight", "level": 2, "spell_ids": ["guidance", "sacred-flame", "light"]}
g = gist(**CLERIC)
ok(g["hp"] == "Хиты +к8+2", "жрец 2 → 3: хиты до броска — формулой (кость и Телосложение)")
ok(g["auto"] == "2 заклинания от подкласса" and g["circle"] == "открыт 2 круг заклинаний",
   "жрец сумерек 2 → 3: заклинания домена и новый круг — в резюме")
ok(g["choose"] == "нужно выбрать: 1", "уровень без выборов: решить нужно одно — бросок хитов")

g = gist(**{"class": "barbarian", "subclass": "berserker", "level": 4})
ok(g["feat"] == "2 новых умения" and g["prof"] == "бонус мастерства +3" and "auto" not in g and "circle" not in g,
   "варвар 4 → 5: умения и бонус мастерства, про заклинания — ни слова")
g = gist(**{"class": "barbarian", "subclass": "berserker", "level": 3})
ok(g["choose"] == "нужно выбрать: 2", "варвар 3 → 4: хиты и увеличение характеристик или черта")
g = gist(**{"class": "fighter", "level": 2})
ok(g["choose"] == "нужно выбрать: 2", "воин 2 → 3: хиты и выбор архетипа")
g = gist(**{"class": "wizard", "level": 2, "spell_ids": []})
ok(g["choose"].startswith("нужно выбрать") and g["circle"] == "открыт 2 круг заклинаний", "волшебник 2 → 3: заклинания выбирают")
g = gist(**{"class": "rogue", "level": 1})
ok(g["feat"] == "новое умение" and g["choose"] == "нужно выбрать: 2", "плут 1 → 2: одно умение (без «1» перед ним); хиты и долг по компетентности — в резюме")

x("UPDATE campaigns SET hp_mode = 'avg' WHERE id = ?", (cid,))
ch, plan = setup(**CLERIC)
gs = {g["key"]: g["text"] for g in V.gist(ch["calc"], plan)}
ok(plan["hp_policy"] == "avg" and gs["hp"] == "Хиты +7" and "choose" not in gs, "хиты по среднему (правило кампании): в резюме сразу число, решать нечего")
ok(V.debts(plan) == [], "хиты по среднему и уровень без выборов: список «Нужно выбрать» пуст")
lid, html = page()
get, need = html.split('id="lu-get"')[1].split('id="lu-need"')
ok('name="hp_mode" value="avg"' in get and 'data-debt="hp"' not in html and "выбирать нечего" in need and 'id="lu-debts"' not in html,
   "хиты по среднему: блок хитов — в «Получите автоматически», в «Нужно выбрать» — «выбирать нечего»")
x("UPDATE campaigns SET hp_mode = 'choice' WHERE id = ?", (cid,))

# ---------- шапка: страница ----------
setup(**CLERIC)
lid, html = page()
ok('class="lu-emblem"' in html and "#k-cleric" in html and 'aria-label="Класс: Жрец"' in html, "шапка: эмблема именно класса")
ok("Уровень 2 → <b>3</b>" in html and "Домен сумерек" in html, "шапка: «Уровень 2 → 3», класс и подкласс")
ok('id="lu-gist"' in html and 'data-gist="hp"' in html and 'data-wait="Хиты +к8+2"' in html
   and "2 заклинания от подкласса" in html, "шапка: резюме уровня, хиты ждут броска")
ok("levelup.css" in html, "стили повышения подключены")
setup(**{"class": "barbarian", "subclass": "berserker", "level": 4})
lid, html = page()
ok("#k-barbarian" in html and "2 новых умения" in html and "от подкласса" not in html.split('id="lu-gist"')[1].split("</ul>")[0],
   "варвар: своя эмблема, в резюме нет заклинаний")

# ---------- «Получите автоматически»: карточки с источником и причиной ----------
ch, plan = setup(**CLERIC)
cards = V.auto_cards(ch["calc"], plan)
moon = next(c for c in cards["spells"] if c["sp"]["name"] == "Лунный луч")
ok(moon["src"] == "Домен сумерек" and moon["kind"] == "sub" and "всегда подготовлено" in moon["why"], "заклинание домена: источник — подкласс, причина — всегда подготовлено")
ch, plan = setup(**{"class": "barbarian", "subclass": "berserker", "level": 5})
cards = V.auto_cards(ch["calc"], plan)
ok(cards["features"] and all(f["is_sub"] and f["src"] == ch["calc"]["subclass"]["name"] and f["why"] == "умение подкласса на 6 уровне" for f in cards["features"])
   and not cards["spells"], "варвар 5 → 6: умение подкласса — источник и причина; заклинаний нет")
ch, plan = setup(**{"class": "barbarian", "subclass": "berserker", "level": 4})
cards = V.auto_cards(ch["calc"], plan)
ok({f["src"] for f in cards["features"]} == {"Варвар"} and cards["features"][0]["why"] == "умение класса на 5 уровне", "варвар 4 → 5: умения класса")
ch, plan = setup(**{"class": "sorcerer", "subclass": "aberrant_mind", "level": 2, "spell_ids": []})
cards = V.auto_cards(ch["calc"], plan)
ok(cards["spells"] and all("в число известных не входит" in c["why"] for c in cards["spells"]), "чародей: заклинания подкласса — «в число известных не входит»")

# ---------- «Нужно выбрать»: строки решений ----------
def rows(**data):
    ch, plan = setup(**data)
    return [(d["key"], d["need"], d["optional"]) for d in V.debts(plan, ch["calc"]["cls"]["id"] == "wizard")]


ok(rows(**CLERIC) == [("hp", 0, False)], "жрец 2 → 3: только хиты")
ok(rows(**{"class": "barbarian", "subclass": "berserker", "level": 3}) == [("hp", 0, False), ("asi", 0, False)], "варвар 3 → 4: хиты и характеристики")
ok(rows(**{"class": "fighter", "level": 2}) == [("hp", 0, False), ("sub", 0, False)], "воин 2 → 3: хиты и архетип; выборы архетипа добавит страница")
ok(rows(**{"class": "rogue", "level": 1})[-1] == ("exp", 2, False), "плут 1 → 2: долг по компетентности — со счётом")
WIZ = {"class": "wizard", "subclass": "abjuration", "level": 2, "spell_ids": []}
r = rows(**WIZ)
ok(any(k == "spells" and n >= 2 for k, n, _o in r) and any(k == "cantrips" for k, _n, _o in r), "волшебник 2 → 3: заговоры и заклинания в книгу — со счётом")

setup(**CLERIC)
lid, html = page()
ok(html.index('id="lu-get"') < html.index('id="lu-need"') and "Получите автоматически" in html and "Нужно выбрать" in html, "на странице два блока: сначала получаемое, потом решения")
get, need = html.split('id="lu-get"')[1].split('id="lu-need"')
ok('class="lu-card sub"' in get and "Лунный луч" in get and '<span class="lu-src">Домен сумерек</span>' in get and "всегда подготовлено" in get,
   "«Получите автоматически»: карточка заклинания с источником и причиной")
ok('id="lu-debts"' in need and 'data-debt="hp"' in need and 'data-die="8"' in need and "впишите" not in get and 'name="hp_roll"' in need,
   "«Нужно выбрать»: список решений и блок хитов с броском")
ok('data-left-btn' in html and 'data-gist="choose"' in html, "счётчик оставшегося — в шапке и у кнопки")
setup(**{"class": "barbarian", "subclass": "berserker", "level": 3})
lid, html = page()
asi_block = html.split('data-debt="asi"')[1].split("</section>")[0]
ok('name="asi_mode"' in asi_block and not re.search(r'name="asi_mode"[^>]*checked', asi_block),
   "характеристики: варианта по умолчанию нет — ни один не отмечен заранее")
# игрок не тронул блок: браузер не шлёт asi_mode — уровень не сохраняется, сообщение «Не всё выбрано» (раньше молча «+2 к Силе»)
r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "roll", "hp_roll": "7", "a1": "str", "a2": "str", "feat": "actor"})
d = json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])
html = r.get_data(as_text=True)
ok(r.status_code == 200 and d["level"] == 3 and not d.get("abilities_extra", {}).get("str")
   and "Не всё выбрано: увеличение характеристик или черта" in html, "характеристики не выбраны — уровень не сохранён, «Не всё выбрано»")
html = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "roll", "hp_roll": "99", "asi_mode": "plus2", "a1": "con"}).get_data(as_text=True)
ok(re.search(r'value="plus2" checked', html) and re.search(r'<option value="con" selected', html) and "от 1 до 12" in html,
   "после ошибки сервера выбранное в характеристиках остаётся отмеченным")
setup(**{"class": "fighter", "level": 2})
lid, html = page()
ok('data-debt="sub"' in html and "зависят от вашего выбора" in html and 'data-debt="count"' in html and 'data-need="' in html,
   "выбор подкласса: строка решения, пометка в «Получите автоматически», выборы подкласса со счётом")
setup(**WIZ)
lid, html = page()
ok('data-debt="spells"' in html and 'data-need-s="' in html and 'data-name-s="Заклинания в книгу"' in html and " data-c>" in html and "data-defer" in html,
   "заклинания: счёт заговоров и заклинаний отдельно, недобор можно отложить")

# после ошибки на форме («не всё выбрано», бросок хитов) сделанный выбор возвращается отмеченным
setup(**WIZ)
lid, html = page()
sp = re.findall(r'name="spell" value="([^"]+)"', html)
html = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "roll", "hp_roll": "", "spell": [sp[0], sp[-1]]}).get_data(as_text=True)
on = re.findall(r'name="spell" value="([^"]+)"[^>]*checked', html)
ok("Не всё выбрано" in html and json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])["level"] == 2
   and on == [sp[0], sp[-1]], "после ошибки отмеченные заклинания остаются отмеченными")
setup(**{"class": "rogue", "subclass": "thief", "level": 5, "expertise": ["stealth", "acrobatics"],
         "proficiency_choices": {"class:rogue:skills": ["skill:stealth", "skill:acrobatics", "skill:perception", "skill:deception"]}})
lid, html = page()
html = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "roll", "hp_roll": "", "expertise": ["perception"]}).get_data(as_text=True)
ok(re.search(r'name="expertise" value="perception"[^>]*checked', html) and not re.search(r'name="expertise" value="deception"[^>]*checked', html),
   "после ошибки отмеченная компетентность остаётся отмеченной")

# форма после перестановки блоков сохраняется как раньше
setup(**{"class": "barbarian", "subclass": "berserker", "level": 3})
lid, html = page()
r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "roll", "hp_roll": "7", "asi_mode": "plus11", "a1": "str", "a2": "con"})
d = json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])
ok(r.status_code == 302 and d["level"] == 4 and (d["abilities_extra"]["str"], d["abilities_extra"]["con"], d["abilities_extra"]["dex"]) == (1, 1, 0) and d["hp_rolls"]["4"] == 7,
   "повышение с новой страницы применяется: уровень, характеристики, бросок хитов")

# ---------- итоговая карточка после сохранения ----------
ok(r.headers["Location"].endswith(f"/levelup/{lid}/done"), "после сохранения — на итоговую карточку")
row = q("SELECT * FROM levelups WHERE id = ?", (lid,))[0]
done = json.loads(row["summary"])
grow = {x["name"]: (x["old"], x["new"]) for x in done["rows"]}
ok(row["status"] == "done" and (done["from"], done["to"]) == (3, 4) and done["hp"]["roll"] == 7 and not done["hp"]["avg"]
   and done["hp"]["gain"] == done["hp"]["new"] - done["hp"]["old"] > 0, "итог сохранён вместе с уровнем: хиты и бросок")
ok(grow["Уровень"] == (3, 4) and grow["Максимум хитов"] == (done["hp"]["old"], done["hp"]["new"]) and grow["Сила"] == (12, 13)
   and grow["Телосложение"] == (14, 15), "рост чисел — по сохранённому: уровень, хиты, выбранные характеристики")
ok(any("+1" in c for c in done["chosen"]), "выбор игрока — в итоге")
pl = client("pl")
html = pl.get(f"/levelup/{lid}/done").get_data(as_text=True)
ok("Уровень применён" in html and "Уровень 3 → <b>4</b>" in html and "Что выросло" in html and "Что получено" in html
   and f'+{done["hp"]["gain"]}</span>' in html and "#k-barbarian" in html, "итоговая карточка: шапка, рост чисел, полученное")
ok(f'href="/character/{hero}"' in html and "Перейти к герою" in html, "итоговая карточка: ссылка «Перейти к герою»")
ok("data-fresh" in html and "FX.scene('level'" in html and f'data-lid="{lid}"' in html, "заставка «Новый уровень!» — на свежей итоговой карточке")
ok(client("pl2").get(f"/levelup/{lid}/done").status_code == 403 and gm.get(f"/levelup/{lid}/done").status_code == 200,
   "итог видят владелец героя и Мастер, чужой игрок — нет")
x("UPDATE levelups SET done_at = '2020-01-01 00:00:00' WHERE id = ?", (lid,))
ok("data-fresh" not in pl.get(f"/levelup/{lid}/done").get_data(as_text=True), "старый итог открывается без заставки")
live = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static", "live.js"), encoding="utf-8").read()
ok("playScene('fx-' + n.key" not in live and "'итог повышения'" in live, "перед формой повышения заставка больше не играет — только окно «Новый уровень!»")
x("UPDATE levelups SET summary = '' WHERE id = ?", (lid,))
r = pl.get(f"/levelup/{lid}/done")
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/character/{hero}"), "повышение без сохранённого итога (старое) — сразу на лист")
setup(**CLERIC)
lid, html = page()
r = pl.get(f"/levelup/{lid}/done")
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/levelup/{lid}"), "итог ещё не применённого повышения — на форму")
r = pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "avg"})
done = json.loads(q("SELECT summary FROM levelups WHERE id = ?", (lid,))[0]["summary"])
ok(r.status_code == 302 and done["hp"]["avg"] and {s_["id"] for s_ in done["spells"] if s_["auto"]} == {"moonbeam", "see-invisibility"}
   and all(s_["src"] == "Домен сумерек" for s_ in done["spells"]), "жрец 2 → 3: заклинания домена — в итоге, с источником")
html = pl.get(f"/levelup/{lid}/done").get_data(as_text=True)
ok("Лунный луч" in html and "Домен сумерек" in html and "Ячейки 2 круга" in html, "итоговая карточка жреца: заклинания и ячейки")
ok(f'href="/character/{hero}#lu-new"' in html, "есть новые заклинания — «Перейти к герою» ведёт сразу к блоку «Новое» на листе")
setup(**{"class": "fighter", "level": 2})
lid, html = page()
sub = re.search(r'name="subclass" value="([a-z_]+)"', html).group(1)
r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", "subclass": sub, "defer_choices": "1"})
if r.status_code != 302:      # у архетипа есть обязательный выбор — берём первый вариант каждого набора
    form = {"csrf_token": gm.t, "hp_mode": "avg", "subclass": sub, "defer_choices": "1"}
    block = html.split(f'data-sub="{sub}"')[1].split('class="lu-sub-picks"')[0] if f'data-sub="{sub}"' in html else ""
    for name, val in re.findall(r'name="(pick:[a-z_0-9]+)" value="([^"]+)"', block):
        form.setdefault(name, val)
    r = gm.post(f"/levelup/{lid}", data=form)
done = json.loads(q("SELECT summary FROM levelups WHERE id = ?", (lid,))[0]["summary"] or "{}")
ok(r.status_code == 302 and any(f["sub"] for f in done["features"]) and any(c.startswith("Воинский архетип") for c in done["chosen"]),
   "воин 2 → 3: умения выбранного архетипа и сам выбор — в итоге")

# ---------- «Последние приобретения» на листе героя ----------
def gains():
    with A.app.test_request_context():
        A.session["uid"] = 1
        return V.gains(A.get_db(), A.get_character(hero))


x("DELETE FROM levelups WHERE character_id = ?", (hero,))
setup(**CLERIC)
ok(gains()["new"] is None and [h["level"] for h in gains()["history"]] == [2, 1] and not any(h["saved"] for h in gains()["history"]),
   "герой без сохранённых итогов: «Нового» нет, история — по таблице класса")
sheet = pl.get(f"/character/{hero}").get_data(as_text=True)
ok('id="lu-new"' in sheet and "История приобретений по уровням" in sheet and "Новое с" not in sheet and "levelup.css" in sheet,
   "лист без недавнего повышения: только история")
lid, html = page()
pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "avg"})
g = gains()
ok(g["new"]["to"] == 3 and g["new"]["unread"] == g["new"]["total"] == 2 and g["history"][0]["saved"] and g["history"][0]["level"] == 3
   and set(g["history"][0]["spells"]) == {"Лунный луч", "Видение невидимого"} and g["history"][0]["hp"] == 7,
   "после повышения: «Новое с 3-го уровня» — два заклинания, оба не прочитаны; уровень — в истории с итогом")
sheet = pl.get(f"/character/{hero}").get_data(as_text=True)
box = sheet.split('id="lu-new"')[1].split("</section>")[0]
ok("Новое с 3-го уровня" in box and "не прочитано: 2" in box and '<details class="lu-new-box" open>' in box and "Лунный луч" in box
   and box.count('name="key"') == 2 and 'name="all"' in box and "Домен сумерек" in box, "лист: блок открыт, у каждой карточки — «Прочитано»")
ok(f'/levelup/{lid}/done' in box and "По таблице класса" in box, "лист: ссылка на итог уровня, старые уровни — по таблице класса")
key = re.search(r'name="key" value="(s:[^"]+)"', box).group(1)
r = pl.post(f"/levelup/{lid}/seen", data={"csrf_token": pl.t, "key": key}, headers={"X-Requested-With": "fetch"})
ok(r.get_json() == {"ok": True, "left": 1} and gains()["new"]["unread"] == 1, "«Прочитано» у одной карточки — осталась одна")
r = pl.post(f"/levelup/{lid}/seen", data={"csrf_token": pl.t, "key": "s:fireball"})
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/character/{hero}#lu-new") and gains()["new"]["unread"] == 1,
   "чужой ключ ничего не отмечает; без сценария — возврат на лист к блоку")
pl2 = client("pl2")
ok(pl2.post(f"/levelup/{lid}/seen", data={"csrf_token": pl2.t, "all": "1"}).status_code == 403 and gains()["new"]["unread"] == 1,
   "чужой игрок отметить не может")
pl.post(f"/levelup/{lid}/seen", data={"csrf_token": pl.t, "all": "1"})
sheet = pl.get(f"/character/{hero}").get_data(as_text=True)
box = sheet.split('id="lu-new"')[1].split("</section>")[0]
ok(gains()["new"]["unread"] == 0 and '<details class="lu-new-box">' in box and "всё прочитано" in box and 'name="key"' not in box
   and box.count("✓ прочитано") >= 2 and "История приобретений по уровням" in box, "всё прочитано — блок свёрнут, история остаётся")
x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, 3, ?)", (cid, hero, A.now()))
lid2 = q("SELECT id FROM levelups ORDER BY id DESC LIMIT 1")[0]["id"]
r = pl.post(f"/levelup/{lid2}", data={"csrf_token": pl.t, "hp_mode": "avg", "asi_mode": "plus2", "a1": "wis", "defer_choices": "1"})
g = gains()
ok(r.status_code == 302 and [h["level"] for h in g["history"]][:2] == [4, 3] and any("МДР" in c for c in g["history"][0]["chosen"]),
   "следующий уровень: история пополнилась, выбор игрока записан")
ok(g["new"]["to"] == 3 and g["new"]["unread"] == 0, "уровень без новых умений и заклинаний не вытесняет «Новое с 3-го уровня»")
x("UPDATE characters SET data = json_set(data, '$.level', 2) WHERE id = ?", (hero,))
ok(all(h["level"] <= 2 for h in gains()["history"]) and gains()["new"] is None, "уровень героя понизили — приобретения старших уровней не показываются")

print("ALL OK: страница повышения")
print("ALL OK")
