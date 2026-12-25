"""«Мастер просит бросок»: бонус героя в просьбе — тот же, что на листе: с кольцом защиты, с половиной мастерства барда и чемпиона,
с «Потусторонним очарованием». Так же в погоне и в таблицах случайностей (один счётчик — app.roll_spec)."""
import json
from flask import has_request_context
from werkzeug.datastructures import MultiDict
from common import *
import seed
from turntables import chase_rules as CH
from turntables import dnd_data as D
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid, I = seed.cid, A.inventory
AB = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}


def give(chid, name):
    """Вещь из справочника — надета и настроена."""
    form = I.catalog_form(name)
    nm, kind, qty, weight, data = I.clean_item(MultiDict({**form, "props": list(form.get("props") or [])}))
    data["equipped"], data["attuned"] = True, bool(data.get("attunement"))
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, 1, ?, ?, 0, ?)",
      (chid, nm, kind, weight, json.dumps(data, ensure_ascii=False), A.now()))


def hero(chid):
    if has_request_context():
        return A.load_characters("c.id = ?", (chid,), everyone=True)[0]
    with A.app.test_request_context():
        return A.load_characters("c.id = ?", (chid,), everyone=True)[0]


def mod(chid, ab):
    return D.mod(next(a["score"] for a in hero(chid)["calc"]["abilities"] if a["id"] == ab))


def ask(chid, check, dc=""):
    """Мастер просит бросок → (номер просьбы, записанный бонус героя)."""
    r = gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "hero": [str(chid)], "check": [check], "dc": dc}, headers={"X-Requested-With": "fetch"})
    ok(r.status_code == 200 and r.get_json()["ok"], f"просьба «{check}» отправлена: {r.status_code}")
    row = q("SELECT request_id, bonus FROM roll_request_to WHERE character_id = ? ORDER BY request_id DESC LIMIT 1", (chid,))[0]
    return row["request_id"], row["bonus"]


def window(chid):
    return next(r for r in pl.get("/live").get_json()["rolls"] if r["hero_id"] == chid)


def close(rid, chid, die=10):
    ok(pl.post(f"/roll/{rid}/{chid}", data={"csrf_token": pl.t, "die1": str(die)}).get_json()["ok"], "игрок ответил")


# --- 1. Кольцо защиты: +1 ко всем спасброскам (Руководство Мастера, с. 172) — и в просьбе Мастера
f = seed.char("Рагнар", seed.uid["pl"], {"class": "fighter", "subclass": "champion", "level": 5, "abilities_base": AB})
rid, was = ask(f, "save:dex", "15")
ok(was == mod(f, "dex"), f"без вещей спасбросок Ловкости — голый модификатор: {was}")
close(rid, f)
give(f, "Кольцо защиты")
with A.app.test_request_context():
    sheet = A.check_lookup(hero(f), "sv:dex")
ok(sheet["bonus_n"] == mod(f, "dex") + 1 and ("Предмет: Кольцо защиты", 1) in [tuple(p) for p in sheet["parts"]], f"на листе кольцо посчитано: {sheet['bonus']} {sheet['parts']}")
rid, got = ask(f, "save:dex", "15")
ok(got == mod(f, "dex") + 1, f"в просьбе записан бонус с кольцом: {got}, на листе {sheet['bonus_n']}")
w = window(f)
ok(w["bonus"] == D.fmt_mod(got) and w["bonus_n"] == got, f"в окне игрока то же число: {w['bonus']}")
ok(w["parts"] and ["Предмет: Кольцо защиты", 1] in w["parts"] and sum(v for _, v in w["parts"]) == got, f"и разбор, из чего оно: {w['parts']}")
close(rid, f, 15 - got)                 # на кости ровно столько, чтобы с кольцом вышло 15
log = q("SELECT text FROM log_entries WHERE campaign_id = ? AND text LIKE '%Рагнар%Спасбросок: Ловкость%' ORDER BY id DESC LIMIT 1", (cid,))[0]["text"]
ok("= 15" in log and "успех" in log and "провал" not in log, f"Сл 15 взята благодаря кольцу: {log}")
for ab in ("str", "con", "int", "wis", "cha"):
    rid, got = ask(f, f"save:{ab}")
    with A.app.test_request_context():
        row = A.check_lookup(hero(f), f"sv:{ab}")
    ok(got == row["bonus_n"] and ("Предмет: Кольцо защиты", 1) in [tuple(p) for p in row["parts"]], f"спасбросок {ab}: просьба {got}, лист {row['bonus_n']}")
    close(rid, f)

# --- 2. Бард: «Мастер на все руки» — половина мастерства к проверкам без владения (Книга игрока, с. 54), в том числе к проверкам характеристик
b = seed.char("Лютня", seed.uid["pl"], {"class": "bard", "subclass": "lore", "level": 5, "abilities_base": {"str": 8, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 15},
                                         "skills": ["persuasion", "deception", "performance"]})
prof = hero(b)["calc"]["prof_n"]
for ab in D.ABILITY_IDS:
    rid, got = ask(b, f"ability:{ab}")
    ok(got == mod(b, ab) + prof // 2, f"бард, проверка {ab}: {got} = модификатор {mod(b, ab)} + половина мастерства {prof // 2}")
    close(rid, b)

# --- 3. Чемпион 7: «Выдающийся атлет» — половина мастерства (вверх) к проверкам Силы, Ловкости и Телосложения (Книга игрока, с. 73)
c = seed.char("Атлет", seed.uid["pl"], {"class": "fighter", "subclass": "champion", "level": 7, "abilities_base": AB, "skills": ["perception", "survival"]})
prof = hero(c)["calc"]["prof_n"]
for ab in D.ABILITY_IDS:
    rid, got = ask(c, f"ability:{ab}")
    want = mod(c, ab) + ((prof + 1) // 2 if ab in ("str", "dex", "con") else 0)
    ok(got == want, f"чемпион, проверка {ab}: {got}, по книге {want}")
    close(rid, c)

# --- 4. Странник фей: «Потустороннее очарование» — модификатор Мудрости к проверкам Харизмы (Котёл Таши)
fw = seed.char("Ива", seed.uid["pl"], {"class": "ranger", "subclass": "fey_wanderer", "level": 5, "abilities_base": {"str": 10, "dex": 15, "con": 13, "int": 8, "wis": 14, "cha": 12}})
rid, got = ask(fw, "ability:cha")
ok(got == mod(fw, "cha") + max(1, mod(fw, "wis")), f"странник фей, проверка Харизмы: {got} = {mod(fw, 'cha')} + Мудрость {mod(fw, 'wis')}")
close(rid, fw)

# --- 5. Всё, что может попросить Мастер, у каждого героя сходится с листом; название проверки прежнее
KEY = {"skill": "sk:", "save": "sv:", "ability": "ab:"}
n, off = 0, []
with A.app.test_request_context():
    for chid in (f, b, c, fw, seed.char("Свет", seed.uid["pl"], {"class": "paladin", "subclass": "devotion", "level": 6,
                                                                "abilities_base": {"str": 15, "dex": 10, "con": 13, "int": 8, "wis": 12, "cha": 15}})):
        ch = hero(chid)
        flat = {r["key"]: r for _, rows in A.check_sheet(ch)["groups"] for r in rows}
        for _, items in A.roll_choices():
            for v, _name in items:
                kind, _, ref = v.partition(":")
                spec, row = A.roll_spec(ch, kind, ref), flat[KEY[kind] + ref if kind in KEY else "init"]
                if spec != (A.roll_label(kind, ref), row["bonus_n"]):
                    off.append(f"{ch['name']}, {v}: просьба {spec}, лист {row['bonus_n']}")
                n += 1
    ok(A.roll_spec(hero(f), "skill", "nonsense") is None and A.roll_spec(hero(f), "ability", "xyz") is None and A.roll_spec(hero(f), "spell", "str") is None,
       "неизвестная проверка — по-прежнему None")
ok(n == 5 * 31 and not off, f"сверено проверок: {n}, расходятся: {off}")

# --- 6. Погоня и таблицы случайностей зовут тот же счётчик: лучший из вариантов и число в просьбе — с листа
with A.app.test_request_context():
    ch = hero(c)                 # чемпион: Атлетикой не владеет, но «Выдающийся атлет» даёт +2 к Силе (Атлетике)
    best = CH.best_check(A, ch, [("str", "Атлетика"), ("int", "История")])
    ok(best == ("skill", "athletics"), f"лучший вариант выбран по числу листа: {best}")
    lab = CH.ask_roll(A, cid, ch, "ability", "con", 10, "Погоня: рывок", {"chase": 1})
    A.get_db().commit()
    con = A.check_lookup(ch, "ab:con")["bonus_n"]
row = q("SELECT bonus FROM roll_request_to WHERE character_id = ? ORDER BY request_id DESC LIMIT 1", (c,))[0]
ok(lab == "Проверка: Телосложение" and row["bonus"] == con == mod(c, "con") + 2, f"просьба из погони: {lab}, бонус {row['bonus']}, на листе {con}")
print("ALL OK")
