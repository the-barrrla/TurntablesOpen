"""Безумие и «Ужас» (turntables/madness.py, madness_win.py): к100 у игрока, строка Мастера, причуда, «Не хочу это играть», сроки, лечение."""
import json

from common import *
import seed

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # герой игрока pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # герой игрока pl2
uid2 = q("SELECT id FROM users WHERE username='pl2'")[0]["id"]
F = {"X-Requested-With": "fetch"}
DAY = 1440
mirra = seed.char("Мирра", uid2, {"class": "cleric", "race": "human", "level": 11, "abilities_base": {"str": 10, "dex": 10, "con": 14, "int": 10, "wis": 16, "cha": 12},
                                 "spell_ids": ["lesser-restoration", "greater-restoration", "calm-emotions", "remove-curse"]})
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * DAY + 12 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})


def post(c, url, **kw):
    return c.post(url, data=dict(kw, csrf_token=c.t), headers=F)


def win(view="now"):
    r = gm.get(f"/campaign/{cid}/afflictions", query_string={"view": view})
    assert r.status_code == 200, view
    return r.get_data(as_text=True)


def cast(spell, *to, by=None, who=pl2, **kw):
    """Заклинание героя → строки лога, которые добавились: (общие, Мастеру)."""
    n = (q("SELECT MAX(id) m FROM log_entries")[0]["m"]) or 0
    d = {"csrf_token": who.t, "actor": f"pc:{by or mirra}", "type": "spell", "desc": spell, "src_sel": f"src-spell={spell}", "src_spell": spell, "econ": "", "slot": "",
         "effect": "none", "target": [f"pc:{t}" for t in to], "targets": [f"pc:{t}" for t in to]}
    r = who.post(f"/campaign/{cid}/action", data=dict(d, **kw))
    assert r.status_code in (200, 302), r.status_code
    rows = q("SELECT text, gm_only FROM log_entries WHERE id > ? ORDER BY id", (n,))
    return "\n".join(r["text"] for r in rows if not r["gm_only"]), "\n".join(r["text"] for r in rows if r["gm_only"])


def log(n=6, pub=None):
    rows = q("SELECT text, gm_only FROM log_entries ORDER BY id DESC LIMIT ?", (n,))
    return "\n".join(r["text"] for r in rows if pub is None or bool(r["gm_only"]) != pub)


state = lambda ch: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])
marks = lambda ch: [m for m in state(ch).get("marks") or [] if (m.get("src") or "").startswith("aff:")]
conds = lambda ch: [c["key"] for c in state(ch).get("conditions") or []]
prompts = lambda c, kind: [p for p in c.get("/live").get_json()["prompts"] if p["type"] == kind]
notes = lambda c: prompts(c, "affnote")
party = lambda c=gm: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
sheet = lambda c, ch: c.get(f"/character/{ch}").get_data(as_text=True)
clock = lambda mins: post(gm, f"/campaign/{cid}/time", action="add", minutes=str(mins))
last = lambda: (lambda r: dict(r, d=json.loads(r["data"])))(q("SELECT * FROM afflictions ORDER BY id DESC LIMIT 1")[0])
hints = lambda k: [dict(json.loads(r["data"]), id=r["id"]) for r in q("SELECT * FROM gm_hints WHERE kind = ? AND status = 'open' ORDER BY id", (k,))]


def seen_all(*who):
    for c in who or (pl, pl2):
        for p in notes(c):
            post(c, p["url"])


def give(kind, row, n=None, who=torin, **kw):
    r = post(gm, f"/campaign/{cid}/afflictions/madness", kind=kind, hero=who, **{f"row_{kind}": row, **({f"dur_{kind}": n} if n else {})}, **kw)
    assert r.status_code == 200, r.get_data(as_text=True)
    return last()


def clean():
    for r in q("SELECT id FROM afflictions WHERE stage = 'shown'"):
        post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{r['id']}")
    x("UPDATE gm_hints SET status = 'done'")
    seen_all()


# ---------- окно ----------
h = win("mad")
ok("Свести с ума" in h and "Видения" in h and "61–70" in h and "Бросит игрок" in h and "Своими словами" in h, "вкладка «Свести с ума»: виды, строки таблицы, «Бросит игрок»")
ok("Когда применять" in h and "Дальний Предел" in h, "есть подсказка, когда применять")
ok(pl.get(f"/campaign/{cid}/afflictions?view=mad").status_code in (302, 403), "игроку окно не открыть")
r = post(gm, f"/campaign/{cid}/afflictions/madness", kind="short", hero=torin)
ok(r.status_code == 400 and "строку" in r.get_json()["error"], "строку не выбрали — говорим об этом")
r = post(gm, f"/campaign/{cid}/afflictions/madness", kind="short", hero=torin, row_short="61")
ok(r.status_code == 400 and "1к10" in r.get_json()["error"], "без срока короткое безумие не дать")

# ---------- бросает игрок ----------
post(gm, f"/campaign/{cid}/afflictions/madness", kind="short", hero=torin, src="Идол из склепа", do="ask")
p = prompts(pl, "madroll")
ok(len(p) == 1 and p[0]["dur"] and p[0]["die"] == 100 and p[0]["name"] == "Торин" and p[0]["alts"] == [], f"у игрока окно с к100 и 1к10: {p}")
ok(not prompts(pl2, "madroll") and "Идол" not in json.dumps(p, ensure_ascii=False), "у другого игрока окна нет; откуда безумие, игрок не видит")
ok("Торин: ждём бросок" in party() and "Впишу сам" in party() and "ждём бросок" not in party(pl), "у Мастера полоса ожидания")
ok(post(pl2, p[0]["url"], d100="64", dur="6").status_code == 403, "чужой игрок за Торина не впишет")
ok(post(pl, p[0]["url"], d100="0", dur="6").status_code == 400 and post(pl, p[0]["url"], d100="64", dur="11").status_code == 400, "числа проверяются")
ok(post(pl, p[0]["url"], d100="64", dur="6").get_json()["ok"], "игрок вписал 64 и 6")
ok(not prompts(pl, "madroll") and post(pl, p[0]["url"], d100="1", dur="1").status_code == 409, "второй раз не вписать")
n = notes(pl)
ok(len(n) == 1 and n[0]["title"] == "Видения" and n[0]["head"] == "Как это играть" and "Отвечайте тому, кого нет" in json.dumps(n, ensure_ascii=False)
   and "Пройдёт через 6 минут, в 12:06" in json.dumps(n, ensure_ascii=False), f"карточка: что видит герой, как играть и срок: {n}")
ok(n[0]["no"].endswith("/refuse"), "на карточке есть «Не хочу это играть»")
a = last()
ok(a["d"]["src"] == "Идол из склепа" and a["d"]["roll"] == 64 and a["due"] == 100 * DAY + 12 * 60 + 6, "недуг помнит, откуда, что выпало и до скольких")
m = marks(torin)
ok(any("dis:ab" in (z.get("rf") or "") for z in m) and all(z["rounds"] == 60 for z in m), f"помеха на проверки, 60 раундов: {m}")
ok("🌀 Торин: не в себе" in log(pub=True) and "Видения" not in log(pub=True) and "«Видения»" in log(pub=False), "в общем логе только «не в себе», Мастеру — строка")
ok("Не в себе" in party(pl2) and "Видения" not in party(pl2) and "Видения" in party(pl), "другой игрок видит «Не в себе», хозяин — «Видения»")
ok("Видения" in sheet(pl, torin) and "Не хочу это играть" in sheet(pl, torin) and "Не хочу это играть" not in sheet(gm, torin), "лист хозяина: недуг и тихая кнопка")
h = win()
ok("Торин знает, остальные нет" in h and "выпало 64" in h and "ещё 6 минут" in h and "в 12:06" in h and "Прислать видение" in h and "Идол из склепа" in h, "карточка Мастера: кто знает, сроки, что действует")
seen_all()
clock(5)
ok(last()["stage"] == "shown" and not notes(pl), "пять минут прошло, безумие держится")
clock(2)
ok(last()["stage"] == "cured" and not marks(torin), "срок вышел: метки ушли, недуг прошёл")
n = notes(pl)
ok(len(n) == 1 and n[0]["title"] == "Отпустило" and "Помехи больше нет" in json.dumps(n, ensure_ascii=False), f"игроку — «Отпустило»: {n}")
ok("Торин: отпустило" in party() and "Продлить" in party() and "отпустило" not in party(pl2), "Мастеру полоса с «Продлить»")
aid = a["id"]
ok("продлить" in win(f"mad-more:{aid}"), "окно «Продлить»")
ok(post(gm, f"/affliction/{aid}/more", n="0", unit="0").status_code == 400, "продлить на ноль нельзя")
post(gm, f"/affliction/{aid}/more", n="2", unit="1")
a = last()
ok(a["stage"] == "shown" and a["due"] == 100 * DAY + 12 * 60 + 7 + 120 and marks(torin) and not hints("mad-over"), "продлено на два часа")
post(gm, f"/campaign/{cid}/undo")
ok(last()["stage"] == "cured" and not marks(torin), "«Продлить» отменяется")
clean()

# ---------- отмена ----------
give("short", "61", 3)
ok(marks(torin) and len(notes(pl)) == 1, "Мастер выбрал строку сам")
post(gm, f"/campaign/{cid}/undo")
ok(not marks(torin) and not notes(pl) and not q("SELECT 1 FROM afflictions WHERE id > ?", (aid,)), "«Отменить» убирает недуг, метки и карточку")

# ---------- долгое: срок игрок не знает ----------
a = give("long", "66", 2, words_long="Пальцы не держат кружку.")
n = json.dumps(notes(pl), ensure_ascii=False)
ok("Пальцы не держат кружку" in n and "Пройдёт само, но не скоро" in n and "20 часов" not in n, "слова Мастера в карточке, срока нет")
ok("20 часов" not in party(pl) and "20 часов" not in sheet(pl, torin) and "ещё 20 часов" in win(), "срок видит только Мастер")
ok(a["due"] == a["d"]["at"]["shown"] + 20 * 60, "2 на 1к10 — 20 часов")
seen_all()
post(gm, f"/campaign/{cid}/time", action="add", minutes=str(21 * 60))
ok(last()["stage"] == "cured" and [z["title"] for z in notes(pl)] == ["Отпустило"], "через 21 час прошло")
clean()

# ---------- «ослеп или оглох» ----------
h = win("mad:long")
ok("56–65" in h and "Слепота" in h and "Глухота" in h and "1–25" in h, "строка с выбором — двумя строками")
post(gm, f"/campaign/{cid}/afflictions/madness", kind="long", hero=torin, do="ask")
p = prompts(pl, "madroll")[0]
ok(p["alts"] == [[56, 65]], f"окно знает, когда нужен ещё один к100: {p}")
ok(post(pl, p["url"], d100="60", dur="1").status_code == 400, "без второго к100 — нельзя")
post(pl, p["url"], d100="60", dur="1", alt="20")
ok(last()["name"] == "Слепота" and conds(torin) == ["blinded"], "20 — ослеп")
ok("Пройдёт через 10 часов" in json.dumps(notes(pl), ensure_ascii=False), "срок игрок бросил сам, поэтому знает")
pub, _ = cast("lesser-restoration", torin, restore="blinded")
ok(last()["stage"] == "cured" and not conds(torin) and not marks(torin), f"слепота и есть всё безумие: сняли её — прошло целиком: {pub}")
ok("Отпустило" in [z["title"] for z in notes(pl)], "и игрок об этом узнал")
clean()

# ---------- бессрочное: новая слабость ----------
a = give("forever", "71", words_forever="За мной охотятся. Их люди повсюду, даже среди своих.", src="Идол")
n = notes(pl)[0]
ok(n["title"] == "Новая слабость" and "«За мной охотятся. Их люди повсюду, даже среди своих»." in n["text"] and n["btn"] == "Беру", f"карточка причуды: {n}")
ok(a["name"] == "За мной охотятся" and a["due"] is None and not marks(torin), "причуда без срока и без метки")
ok("охотятся" in sheet(pl, torin) and "безумие, видите вы и Мастер" in sheet(pl, torin) and "охотятся" not in sheet(pl2, torin) + party(pl2), "в листе — у «Слабостей», другим не видно")
ok("безумие" not in log(3, pub=True).lower() and "не в себе" not in log(1, pub=True), "в общем логе ничего")
h = win()
ok("без срока" in h and "когда вылечат" in h and "Подать повод" in h and "Изменить слова" in h and "ничего" in h, "карточка Мастера")
seen_all()
well, _ = cast("lesser-restoration", elara, restore="madness")
low, secret = cast("lesser-restoration", torin, restore="madness")
ok(low.replace("Торин", "Элара") == well and last()["stage"] == "shown", f"«Малое восстановление» причуду не лечит, и ответ её не выдаёт: {low} / {well}")
ok("За мной охотятся" in secret, f"Мастер видит, почему: {secret}")
ok("охотятся" in win(f"mad-row:{a['id']}") and "изменить слова" in win(f"mad-row:{a['id']}"), "«Изменить слова» открывает нынешние")
post(gm, f"/affliction/{a['id']}/row", row_forever="now", words_forever="За мной следят. Даже дома.")
ok(last()["name"] == "За мной следят" and last()["d"]["see"] == "Даже дома." and "следят" in sheet(pl, torin), "слова сменились, карточка пришла заново")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "2"})
ok("Причуды в этой сессии" in party() and "Подать повод" in party() and "Причуды" not in party(pl), "в начале сессии Мастеру напоминают о причудах")
seen_all()
cast("remove-curse", torin)
ok(hints("mad-curse") and "Причина в проклятии?" in party(), "«Снятие проклятия»: Мастера спрашивают, в нём ли причина")
post(gm, f"/hint/{hints('mad-curse')[0]['id']}/madness-off")
ok(last()["stage"] == "cured" and [z["title"] for z in notes(pl)] == ["Отпустило"] and "следят" not in sheet(pl, torin), "да — причуда ушла")
clean()
give("forever", "56")
high, secret = cast("greater-restoration", torin, restore="madness", override="1")
ok(last()["stage"] == "cured" and "лучше всех" in secret and "лучше всех" not in high, f"«Высшее восстановление» лечит и причуду: {high} / {secret}")
clean()

# ---------- «Малое восстановление» и «Умиротворение» ----------
give("short", "71", 5)
post_ = cast("lesser-restoration", torin, restore="madness")
ok(last()["stage"] == "cured" and not marks(torin), f"короткое безумие «Малое восстановление» снимает: {post_}")
clean()
give("short", "51", 9)
pub, _ = cast("calm-emotions", torin, conc="1", conc_spell="Умиротворение")
ok("безумие отступило" in pub and not marks(torin) and last()["stage"] == "shown" and "отступило" in win(), f"«Умиротворение»: безумие молчит: {pub}")
clock(2)
ok(marks(torin) and "снова не в себе" in log(pub=True), "заклинание кончилось — безумие вернулось")
ok(marks(torin)[0]["rounds"] == 70, f"время под заклинанием тоже прошло: {marks(torin)[0]['rounds']}")
clean()

# ---------- урон приводит в чувство ----------
give("short", "1", 8)
ok("paralyzed" in conds(torin), "оцепенение: парализован")
post(gm, f"/character/{torin}/track", op="damage", n="2")
ok(last()["stage"] == "cured" and "paralyzed" not in conds(torin) and "урон привёл в чувство" in log(4, pub=False) and hints("mad-over"), "урон — и отпустило")
post(gm, f"/campaign/{cid}/undo")
ok(last()["stage"] == "shown" and "paralyzed" in conds(torin), "отмена урона возвращает и безумие")
clean()

# ---------- бой: срок раундами ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [str(torin), str(elara)], "enemies": "[]"})
a = give("short", "61", 1)
ok("это 10 раундов" in json.dumps(notes(pl), ensure_ascii=False), "в бою срок — раундами")
clean()
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- «Не хочу это играть» ----------
a = give("short", "76", 4)
ok(post(pl2, f"/affliction/{a['id']}/refuse").status_code == 403, "чужую строку не отменить")
post(pl, notes(pl)[0]["no"])
ok(not marks(torin) and not notes(pl) and last()["stage"] == "shown" and last()["d"]["no"], "строка замолчала, карточка закрылась")
ok("Не хочу это играть" in party() and "Не хочу это играть" not in party(pl2) and "Не хочу это играть" not in log(4, pub=True) and "Не в себе" not in party(pl2), "знает только Мастер")
h = win(f"mad-no:{a['id']}")
ok("Перекинуть" in h and "Другая строка" in h and "Без безумия" in h and "Оставить" in h and "Написать лично" in h, "Мастер решает: четыре ответа и личное послание")
post(gm, f"/affliction/{a['id']}/answer", what="keep")
ok(marks(torin) and not notes(pl)[0].get("no"), "«Оставить»: действует, кнопки отказа больше нет")
seen_all()
post(pl, f"/affliction/{a['id']}/refuse")
post(gm, f"/affliction/{a['id']}/answer", what="again")
p = prompts(pl, "madroll")
ok(len(p) == 1 and not p[0]["dur"] and p[0]["title"] == "Бросьте ещё раз", f"«Перекинуть»: снова к100, срок прежний: {p}")
post(pl, p[0]["url"], d100="25")
ok(last()["name"] == "Истерика" and last()["d"]["n"] == 4 and conds(torin) == ["incapacitated"], "новая строка со старым сроком")
seen_all()
post(pl, f"/affliction/{last()['id']}/refuse")
ok(post(gm, f"/affliction/{last()['id']}/answer", what="row").get_json()["go"] == f"mad-row:{last()['id']}", "«Другая строка» ведёт к таблице")
post(gm, f"/affliction/{last()['id']}/row", row_short="41", dur_short="4", words_short="Слова льются сами.")
ok(last()["name"] == "Бормотание" and not last()["d"].get("no") and marks(torin), "другая строка действует")
seen_all()
post(pl, f"/affliction/{last()['id']}/refuse")
post(gm, f"/affliction/{last()['id']}/answer", what="none")
ok(last()["stage"] == "past" and not marks(torin) and notes(pl)[0]["title"] == "Этого не будет", "«Без безумия»: снято совсем")
clean()

# ---------- «Ужас» ----------
ok("Ужас" in gm.get(f"/campaign/{cid}/rolls").get_data(as_text=True), "«Ужас» — в окне «Мастер просит бросок»")
ok(post(gm, f"/campaign/{cid}/horror", dc="13").status_code == 400, "никого не отметили")
r = post(gm, f"/campaign/{cid}/horror", hero=[torin, elara], dc="13", note="Крышка сдвинулась. Вас зовут по имени.", fail="").get_json()
rid = int(r["aff"].split(":")[1])
mine = pl.get("/live").get_json()["rolls"]
ok(len(mine) == 1 and mine[0]["label"] == "Спасбросок: Харизма" and not mine[0].get("hidden") and "Крышка сдвинулась" in mine[0]["note"], f"игрок видит, что бросает: {mine}")
ok("13" not in json.dumps({k: v for k, v in mine[0].items() if k in ("label", "note", "dc")}, ensure_ascii=False), "сложности не видит")
out = post(pl, mine[0]["url"], die1="2").get_json()
ok("total" not in out and "провал" not in json.dumps(out, ensure_ascii=False), f"и итога тоже: {out}")
post(pl2, pl2.get("/live").get_json()["rolls"][0]["url"], die1="20")
h = win(f"save:{rid}")
ok("провал на" in h and "держится" in h and "Торин: что происходит" in h and "Кто бросит к100" in h, "итоги: кто не выдержал и что с ним")
go = post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply", **{f"do_{torin}": "long", "how": "player"}).get_json()["go"]
ok(go == "now" and prompts(pl, "madroll") and hints("madroll")[0]["kind"] == "long" and hints("madroll")[0]["src"] == "Ужас: Крышка сдвинулась", "долгое безумие: к100 у игрока")
post(gm, f"/hint/{hints('madroll')[0]['id']}/close")
ok(not prompts(pl, "madroll"), "Мастер передумал: окно ушло")
rid = int(post(gm, f"/campaign/{cid}/horror", hero=[torin], dc="17", note="").get_json()["aff"].split(":")[1])
post(pl, pl.get("/live").get_json()["rolls"][0]["url"], die1="1")
go = post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply", **{f"do_{torin}": "short", "how": "self"}).get_json()["go"]
ok(go.startswith("mad:|||") and not prompts(pl, "madroll") and "Торин: короткое безумие" in win(go), "«Я сам»: сразу таблица у Мастера")
hid = go.split("|")[-1]
post(gm, f"/campaign/{cid}/afflictions/madness", hid=hid, kind="short", hero=torin, d100="35", row_short="31", dur_short="3", src="Ужас")
ok(last()["name"] == "Бегство" and last()["d"]["roll"] == 35 and not hints("madroll") and "frightened" in conds(torin), "Мастер вписал выпавшее")
clean()
post(gm, f"/campaign/{cid}/horror", hero=[torin, elara], dc="15", fail="short", note="Бездна смотрит.")
post(pl, pl.get("/live").get_json()["rolls"][0]["url"], die1="1")
post(pl2, pl2.get("/live").get_json()["rolls"][0]["url"], die1="20")
ok(prompts(pl, "madroll") and not prompts(pl2, "madroll"), "«При провале: короткое» — окно к100 приходит сразу, выдержавшему ничего")
clean()

# ---------- своя таблица Мастера ----------
gm.post(f"/campaign/{cid}/tables/madness-short/copy", data={"csrf_token": gm.t})
own = q("SELECT id, rows FROM random_tables WHERE src = 'madness-short'")[0]
rows = json.loads(own["rows"])
rows[-1].update(text="Рыбья тоска. Герой молчит и смотрит на воду.", act=None)
x("UPDATE random_tables SET rows = ? WHERE id = ?", (json.dumps(rows, ensure_ascii=False), own["id"]))
h = win("mad")
ok("Рыбья тоска" in h and "Обморок" not in h and "Строки из вашей таблицы" in h and "Видения" in h, "своя копия таблицы важнее встроенной, нетронутые строки — с прежними словами")
a = give("short", str(rows[-1]["lo"]), 2)
ok(a["name"] == "Рыбья тоска" and "смотрит на воду" in json.dumps(notes(pl), ensure_ascii=False), "своя строка доходит до игрока")
print("ALL OK")
