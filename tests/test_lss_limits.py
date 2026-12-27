"""FZ-24: загрузка героя из LSS с огромными списками. Файл в 4 МБ вмещает сотни тысяч «вещей»; каждая незнакомая строка
сверялась со всем справочником (около 4 мс), пределов не было — один запрос игрока занимал сервер на десятки минут.
Теперь поиск по названиям идёт через словарь «начало слова → записи», а из листа читается не больше положенного:
что не взято, видно в предпросмотре строкой «Не переносится»."""
import html
import io
import json
import random
import re
import time

from common import *
import seed
from turntables import lss_import as L

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]


def doc(*paras):
    return {"value": {"data": {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in paras]}}}


def hero(text=None, weapons=(), att=(), cards=None, name="Проба Предельная", **extra):
    d = {"name": {"value": name},
         "info": {k: {"value": v} for k, v in {"charClass": "Волшебник", "level": 5, "race": "Человек", "background": "Мудрец"}.items()},
         "subInfo": {}, "stats": {a: {"score": 12} for a in ("str", "dex", "con", "int", "wis", "cha")}, "skills": {}, "vitality": {},
         "weaponsList": [{"name": {"value": w}, "mod": {"value": "+0"}, "dmg": {"value": "1к6 колющий"}} for w in weapons],
         "attunementsList": [{"value": a, "checked": True} for a in att], "coins": {}, "text": text or {}}
    d.update(extra)
    return {"tags": [], "disabledBlocks": {}, "spells": cards or {"mode": "cards", "prepared": [], "book": []},
            "data": json.dumps(d, ensure_ascii=False), "jsonType": "character", "version": "2"}


def built(h):
    """(герой сайта, строки «Не переносится», секунды процессора на чтение и разбор)."""
    raw = json.dumps([h], ensure_ascii=False).encode("utf-8")
    t = time.process_time()
    res = L.build(L.read_file(raw)[0], A.clean_character_data)
    return res, res["report"]["skipped"], time.process_time() - t


names = lambda n, w="Кинжал": [f"{w} {i}" for i in range(n)]          # noqa: E731

# ---------- 1. быстрый поиск находит то же, что прежний перебор всего справочника
def slow(idx, text):
    k = L._key(text)
    if not k:
        return None
    if k in idx.exact:
        return idx.exact[k]
    ws = L._words(text)
    return next((obj for _, nm, obj in idx.rows if L._same(ws, nm)), None)


def twists(name):
    """Название, как его пишут в листах: другие окончания, порядок слов, сокращения, лишнее и недостающее слово."""
    ws = name.split()
    yield name
    yield name.upper()
    yield " ".join(reversed(ws))
    for end in ("а", "ы", "ов", "ами", "ой", "ую", "ые"):
        yield " ".join(w + end for w in ws)
        yield " ".join(w[:-1] + end if len(w) > 4 else w for w in ws)
    yield " ".join(w[:-1] if len(w) > 4 else w for w in ws)
    yield " ".join(w[:-2] if len(w) > 5 else w for w in ws)
    yield " ".join(w[:4] + "." if len(w) > 5 else w for w in ws)
    yield " ".join(w[:3] + "." if len(w) > 4 else w for w in ws)
    yield name + " 2"
    yield "старый " + name
    if len(ws) > 1:
        yield " ".join(ws[1:])
        yield " ".join(ws[:-1])


random.seed(24)
total = 0
for title, idx in [("вещи", L._idx("items")), ("магические вещи", L._idx("magic")), ("заклинания", L._idx("spells")), ("черты", L._idx("feats"))] \
        + [(f"владения: {k}", i) for k, i in L._idx("prof").items()]:
    rows = idx.rows if len(idx.rows) <= 500 else random.sample(idx.rows, 500)
    asked = [t for nm, _ws, _obj in rows for t in twists(nm)]
    asked += names(60, "Кинжал") + names(60, "Плащ тёмный") + ["Кинж", "к", "12", "меч 12 12", "и", "", "  ", "Ё"]
    bad = [t for t in asked if idx.find(t) is not slow(idx, t)]
    hits = sum(1 for t in asked if idx.find(t) is not None)
    ok(not bad and hits > len(rows), f"{title}: {len(asked)} названий — быстрый поиск и перебор сошлись, найдено {hits}; расхождения: {bad[:5]}")
    total += len(asked)
ok(total > 20000, f"сверено названий: {total}")
idx = L._idx("items")
ones = {w for _nm, ws, _obj in idx.rows if len(ws) == 2 for w, _ in ws if len(w) >= 5}
for w in sorted(ones):
    q1 = L._words(w)
    fast = {id(obj) for _, nm, obj in idx.near(2, q1[0][0]) if L._within(nm, q1)}
    full = {id(obj) for _, nm, obj in idx.rows if len(nm) == 2 and L._within(nm, q1)}
    ok(fast == full, f"одно слово из двух («{w}»): тот же набор вещей") if fast != full else None
ok(len(ones) > 50 and L._catalog("капкан")["name"] == "Охотничий капкан", f"«капкан» — единственный «Охотничий капкан»; слов сверено: {len(ones)}")

# ---------- 2. сто тысяч «вещей» в одной строке: раньше — девять минут и больше
res, skipped, cpu = built(hero({"equipment": doc(", ".join(names(100000)))}))
ok(len(res["items"]) == L.MAX_ITEMS == 200, f"вещей у героя — {L.MAX_ITEMS}: {len(res['items'])}")
ok(cpu < 20, f"сто тысяч названий разобраны быстро: {cpu:.2f} с процессора")
ok(any(s.startswith("Текст «Снаряжение» дальше 60 000 знаков") for s in skipped), f"сказано, что текст прочитан не весь: {skipped}")
ok("Вещи из «Снаряжения» сверх 200 — остальной список сохранён текстом" in skipped, "… и что вещей взято двести")
ok("Кинжал 250" in res["data"]["equipment"] and len(res["data"]["equipment"]) <= 6000, "остальное — в текстовом списке снаряжения")

# три тысячи незнакомых названий — прежде 12 секунд
for title, h in (("через запятую", hero({"equipment": doc(", ".join(names(3000)))})), ("по строке", hero({"equipment": doc(*names(3000, "Плащ серый"))})),
                 ("оружие", hero(weapons=names(3000, "Меч рунный"))), ("настройка", hero({"equipment": doc(", ".join(names(150)))}, att=names(3000, "Кольцо"))),
                 ("заклинания", hero({"spells-level-1": doc(", ".join(names(3000, "Чары")))})),
                 ("карточки книги", hero(cards={"mode": "cards", "prepared": [], "book": [f"Чары {i} [Spell {i}]" for i in range(3000)]})),
                 ("владения", hero({"prof": doc("Языки: " + ", ".join(names(3000, "Язык")))})),
                 ("умения", hero({"features": doc(*names(3000, "Умение")), "traits": doc(*[f"Черта: Особая {i}" for i in range(3000)])}))):
    res, skipped, cpu = built(h)
    ok(cpu < 5, f"{title}: три тысячи строк — {cpu:.2f} с процессора")
    ok(len(res["items"]) <= L.MAX_ITEMS and len(res["report"]["unknown"]) <= L.MAX_ITEMS + L.MAX_PROFS, f"{title}: вещей и незнакомого — в пределах")

# ---------- 3. каждый предел назван в предпросмотре
res, skipped, _ = built(hero({"equipment": doc(", ".join(names(300)))}))
ok(len(res["items"]) == 200 and skipped == ["Вещи из «Снаряжения» сверх 200 — остальной список сохранён текстом"], f"300 вещей: {skipped}")
ok(res["data"]["equipment"].startswith("Кинжал 200, Кинжал 201") and "Кинжал 299" in res["data"]["equipment"], "вещи 201–300 сохранены текстом")
res, skipped, _ = built(hero({"equipment": doc(*names(260, "Плащ серый"))}))
ok(len(res["items"]) == 200 and "Плащ серый 259" in res["data"]["equipment"] and len(skipped) == 1, "то же, когда вещи записаны по строке")
res, skipped, _ = built(hero(weapons=names(150, "Меч рунный")))
ok(len(res["items"]) == 100 and skipped == ["Строки оружия сверх 100 — в файле их 150"], f"150 строк оружия: {skipped}")
res, skipped, _ = built(hero({"equipment": doc(", ".join(names(180)))}, weapons=names(60, "Меч рунный"), att=names(60, "Кольцо")))
ok(len(res["items"]) == 200 and skipped == ["Строки настройки сверх 50 — в файле их 60", "Вещи сверх 200 — в файле их 290 вместе с оружием и настройкой"],
   f"вещи, оружие и настройка вместе: {skipped}")
res, skipped, _ = built(hero(bonuses=[{"target": "ac", "mode": "add", "value": 0}] * 600))
ok(skipped == ["Бонусы сверх 500 — в файле их 600"], f"600 бонусов: {skipped}")
res, skipped, _ = built(hero(skills={f"skill-{i}": {"isProf": 1} for i in range(150)}))
ok(skipped == ["Отметки навыков сверх 100 — в файле их 150"], f"150 отметок навыков: {skipped}")
res, skipped, _ = built(hero({"spells-level-1": doc("Волшебная стрела, Щит, " + ", ".join(names(1200, "Чары")))}))
ok(skipped == ["Названия заклинаний сверх 1 000 — дальше сайт их не читает"], f"1 200 названий заклинаний: {skipped}")
ok({"Волшебная стрела", "Щит"} <= {s["name"] for s in res["report"]["spells"]} and len(res["report"]["spells_missing"]) == 998, "первая тысяча сверена: два найдены, 998 — нет")
every = [s["name"] for s in L.D.SPELLS]
res, skipped, _ = built(hero({"spells-level-1": doc(*[", ".join(every[i:i + 40]) for i in range(0, len(every), 40)])}))
ok(not skipped and len(res["report"]["spells"]) + len(res["report"]["spells_auto"]) == len(every) > 700, f"лист со всеми заклинаниями справочника ({len(every)}) читается целиком")
res, skipped, _ = built(hero({"prof": doc("Языки: Эльфийский, " + ", ".join(names(250, "Язык")))}))
ok(skipped == ["Владения сверх 200 названий — дальше сайт их не читает"], f"250 владений: {skipped}")
ok(len([u for u in res["report"]["unknown"] if u["kind"] == "language"]) == 199 and "Эльфийский" in res["report"]["prof_added"], "первые 200 сверены")
res, skipped, _ = built(hero({"background": doc("Вырос в порту. " + "я" * 100000)}))
ok(skipped == ["Текст «Предыстория» дальше 60 000 знаков или 1 000 абзацев — сайт читает только начало"], f"длинная предыстория: {skipped}")
ok(res["data"]["backstory"].startswith("Вырос в порту.") and len(res["data"]["backstory"]) == 30000, "начало предыстории на месте")
res, skipped, _ = built(hero({"notes-1": doc(*names(1500, "Заметка"))}))
ok(skipped == ["Текст «Заметки» дальше 60 000 знаков или 1 000 абзацев — сайт читает только начало"] and "Заметка 999" not in res["data"]["notes"],
   f"полторы тысячи абзацев: {skipped}")
res, skipped, _ = built(hero({"equipment": doc("Кинжал, Факел"), "spells-level-1": doc("Щит"), **{f"extra-{i}": doc("x") for i in range(100)}}))
ok(skipped == ["Тексты сверх 60 — в файле их 102"], f"сто лишних текстов: {skipped}")
ok({i["name"] for i in res["items"]} == {"Кинжал", "Факел"} and [s["name"] for s in res["report"]["spells"]] == ["Щит"], "знакомые тексты прочитаны первыми")
res, skipped, _ = built(hero(cards={"mode": "cards", "prepared": [], "book": [{"slug": f"spell-{i}"} for i in range(1500)]}))
ok(skipped == ["Карточки заклинаний сверх 1 000 в одном списке — в файле их 1 500"], f"1 500 карточек: {skipped}")

# обычный лист пределов не замечает
res, skipped, _ = built(hero({"equipment": doc("Кожаный доспех, два кинжала, Воровские инструменты, Странный амулет", "Верёвка пеньковая (50 футов)"),
                              "prof": doc("Языки: Общий, Эльфийский, Тайный свист"), "spells-level-1": doc("Волшебная стрела [Magic Missile]", "Щит"),
                              "background": doc("Выросла в мастерской стеклодува.")}, weapons=["Короткий меч"]))
ok(not skipped and {i["name"]: i["qty"] for i in res["items"]} == {"Кожаный доспех": 1, "Кинжал": 2, "Воровские инструменты": 1, "Странный амулет": 1,
                                                                "Верёвка пеньковая, 50 футов": 1, "Короткий меч": 1},
   f"обычный лист: всё как прежде — {skipped}, {[(i['name'], i['qty']) for i in res['items']]}")
ok(L.parse_equipment(names(250))[0][-1][0] == "Кинжал 199" and len(L.parse_prof(["Языки: " + ", ".join(names(250, "Язык"))])[1][0][2]) == 200,
   "разбор снаряжения и владений без отчёта тоже держит предел")

# ---------- 4. на сайте: игрок загружает файл — предпросмотр сразу, герой создаётся
big = json.dumps([hero({"equipment": doc(", ".join(names(100000)))})], ensure_ascii=False).encode("utf-8")
ok(1_500_000 < len(big) < L.MAX_BYTES, f"файл помещается в предел загрузки: {len(big) / 1e6:.1f} МБ")
t = time.process_time()
r = pl.post("/character/import-lss", data={"csrf_token": pl.t, "file": (io.BytesIO(big), "big.json")}, content_type="multipart/form-data")
cpu = time.process_time() - t
V = r.get_data(as_text=True)
ok(r.status_code == 200 and "Создать героя" in V and cpu < 30, f"предпросмотр открылся: {r.status_code}, {cpu:.2f} с процессора")
ok("Не переносится: Вещи из «Снаряжения» сверх 200 — остальной список сохранён текстом" in html.unescape(V), "в предпросмотре сказано, что взято двести вещей")
ok("Снаряжение: 200" in V and len(V) < 1_500_000, f"в предпросмотре двести вещей, страница — {len(V) / 1e6:.2f} МБ")
rk = re.search(r'name="rk" value="([^"]+)"', V).group(1)
one = html.unescape(re.search(r'<form[^>]*lss-create.*?name="payload" value="([^"]*)"', V, re.S).group(1))
ok(len(one) < 200_000, f"обратно сайту уходит уже обрезанный лист: {len(one) / 1e3:.0f} КБ")
r = pl.post("/character/import-lss/create", data={"csrf_token": pl.t, "payload": one, "campaign_id": seed.cid, "rk": rk})
ok(r.status_code == 302 and "/character/" in r.headers["Location"], f"герой создан: {r.status_code}")
new = int(re.search(r"/character/(\d+)", r.headers["Location"]).group(1))
ok(q("SELECT COUNT(*) n FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (new,))[0]["n"] == 200, "у героя двести вещей")
ok(pl.get(f"/character/{new}").status_code == 200, "лист героя открывается")

# обновление готового героя из такого же файла — тоже сразу
big = json.dumps([hero({"equipment": doc(", ".join(names(100000)))}, name="Торин")], ensure_ascii=False).encode("utf-8")
t = time.process_time()
r = pl.post(f"/character/{torin}/update-lss", data={"csrf_token": pl.t, "file": (io.BytesIO(big), "big.json")}, content_type="multipart/form-data")
cpu = time.process_time() - t
ok(r.status_code == 200 and cpu < 30, f"«Обновить из LSS» с огромным файлом: {r.status_code}, {cpu:.2f} с процессора")
print("ALL OK")
