"""Мультикласс, повышение уровня: какой класс растёт, новый класс героя (требования, владения, навык), режимы кампании
«Нельзя» / «По правилам книги» / «Свободно», общие ячейки, сводка, итог, уведомление Мастеру."""
import json
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import dnd_data as D, multiclass as M

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
hero, owner = [(r["id"], r["owner_id"]) for r in q("SELECT c.id, c.owner_id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")][0]
BASE = {"race": "human", "background": "sage", "abilities_base": {"str": 13, "dex": 15, "con": 14, "int": 15, "wis": 15, "cha": 12}, "skills": []}


def setup(**data):
    data = A.clean_character_data(dict(BASE, **data))
    x("UPDATE characters SET data = ?, approval = 'approved', updated_at = ? WHERE id = ?", (json.dumps(data), A.now(), hero))
    x("DELETE FROM levelups WHERE character_id = ?", (hero,))
    return x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, hero, data["level"], A.now()))


def mode(m):
    x("UPDATE campaigns SET multiclass = ? WHERE id = ?", (m, cid))


def now():
    data = json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])
    return data, D.compute(data)


def html(lid, as_=""):
    r = pl.get(f"/levelup/{lid}" + (f"?as={as_}" if as_ else ""))
    assert r.status_code == 200, r.status_code
    return r.get_data(as_text=True)


def fill(page, **more):
    """Ответы на всё обязательное: берутся первые варианты каждого блока страницы."""
    form = {"csrf_token": pl.t, "hp_mode": "roll", "hp_roll": "5", "defer_choices": "1"}
    m = re.search(r'name="as" value="(\w+)"', page)
    if m:
        form["as"] = m.group(1)
    main = re.split(r'<div class="lu-sub-picks"', page)[0]
    for block in re.findall(r'data-pick="([^"]+)"[^>]*data-need="(\d+)"([^>]*)>(.*?)</section>', main, re.S):
        if "data-debt-optional" in block[2]:
            continue
        opts = re.findall(r'name="pick:' + re.escape(block[0]) + r'" value="([^"]+)"', block[3])
        form["pick:" + block[0]] = opts[:int(block[1])]
    sub = re.search(r'name="subclass" value="([^"]+)"', page)
    if sub:
        form["subclass"] = sub.group(1)
        part = page.split(f'data-sub="{sub.group(1)}"')
        for block in re.findall(r'data-pick="([^"]+)"[^>]*data-need="(\d+)"([^>]*)>(.*?)</section>', part[1].split('<div class="lu-sub-picks"')[0].split("Увеличение характеристик")[0], re.S) if len(part) > 1 else []:
            if "data-debt-optional" not in block[2]:
                form["pick:" + block[0]] = re.findall(r'name="pick:' + re.escape(block[0]) + r'" value="([^"]+)"', block[3])[:int(block[1])]
    if 'data-debt="asi"' in page:
        form.update(asi_mode="plus2", a1="dex")
    form.update(more)
    return form


RANGER = {"class": "ranger", "subclass": "hunter", "level": 4, "spell_ids": ["hunters-mark", "cure-wounds", "goodberry"],
          "choices": {"favored_enemy": ["beasts"], "favored_terrain": ["forest"], "fstyle": ["archery"], "hunter_prey": ["colossus"]}}

# ---------- «Нельзя» (по умолчанию): всё как раньше ----------
ok(A.rules_of({"multiclass": None})["multiclass"] == "off" if hasattr(A, "rules_of") else True, "без настройки мультикласс выключен")
mode("off")
lid = setup(**RANGER)
h = html(lid)
ok("Какой класс растёт" not in h and "Уровень 4 → <b>5</b>" in h, "«Нельзя»: блока выбора класса нет")
h = html(lid, "rogue")
ok("Какой класс растёт" not in h and 'aria-label="Класс: Следопыт"' in h, "«Нельзя»: ?as=плут не действует")
r = pl.post(f"/levelup/{lid}", data=dict(fill(h), **{"as": "rogue"}))
ok(r.status_code == 200 and now()[0]["level"] == 4 and "мультикласс в кампании выключен" in r.get_data(as_text=True), "«Нельзя»: подделанная форма с новым классом не проходит")

# ---------- «По правилам книги» ----------
mode("book")
h = html(lid)
ok("Какой класс растёт" in h and "Следопыт 4 → 5" in h and "Новый класс" in h, "по книге: блок выбора, свой класс и «Новый класс»")
ok('href="?as=rogue"' in h and 'href="?as=bard"' not in h and "Харизма 12, нужно\u00a013" in h, "по книге: доступные — ссылками, бард с Харизмой 12 — нет, причина написана")
h = html(lid, "bard")
ok("по правилам книги не хватает характеристик" in h and 'aria-label="Класс: Следопыт"' in h, "по книге: класс без характеристик взять нельзя")
r = pl.post(f"/levelup/{lid}", data=dict(fill(h), **{"as": "bard"}))
ok(now()[0]["level"] == 4, "по книге: и подделанной формой тоже")

h = html(lid, "rogue")
ok("Плут 1, новый класс" in h and "Уровень 4 → <b>5</b>" in h and "Применить: Плут 1" in h, "новый класс: шапка и кнопка называют плута")
ok("Владения нового класса" in h and "воровские инструменты" in h.lower() and "навыки: 1 вместо 4" in h, "новый класс: владения — меньший набор")
ok("Навык класса — выберите 1" in h and "data-needs=\"skill:" in h, "новый класс: навык на выбор и компетентность в нём")
r = pl.post(f"/levelup/{lid}", data=dict(fill(h), expertise=["perception"]))
d, c = now()
ok(r.status_code == 302 and d["level"] == 5 and d["class_path"] == ["ranger"] * 4 + ["rogue"], "повышение: путь следопыт ×4, плут")
ok(c["class_name"] == "Следопыт 4 / Плут 1" and c["prof"] == "+3", "лист: «Следопыт 4 / Плут 1», мастерство — по уровню героя")
ok(d["class"] == "ranger" and d["subclasses"] == {"ranger": "hunter"} and d["spells_by"]["ranger"] == RANGER["spell_ids"], "первый класс, подкласс и его заклинания на месте")
ok(len(d["proficiency_choices"]["multiclass:rogue:skills"]) == 1, "навык нового класса записан")
ok(d["hp_rolls"]["5"] == 5, "бросок хитов — за уровень героя")
note = q("SELECT * FROM toasts ORDER BY id DESC LIMIT 1")
ok(note and "новый класс: Плут" in json.dumps(note[0], ensure_ascii=False), "Мастеру пришло уведомление о новом классе")
done = pl.get(f"/levelup/{lid}/done").get_data(as_text=True)
ok("Плут 1, новый класс" in done and "теперь Следопыт 4 / Плут 1" in done and "Кости хитов" in done and "4к10 + 1к8" in done, "итог: новый класс, кости хитов двух видов")
view = pl.get(f"/character/{hero}").get_data(as_text=True)
ok("Плут 1" in view and "Скрытая атака" in view, "лист: история и умения плута")

# следующий уровень: по умолчанию растёт тот, что рос последним
x("DELETE FROM levelups WHERE character_id = ?", (hero,))
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, hero, 5, A.now()))
h = html(lid)
ok("Плут 1 → 2" in h and "Следопыт 4 → 5" in h and "Уровень 5 → <b>6</b>" in h and 'aria-label="Класс: Плут"' in h, "дальше растёт последний класс, оба — в карточках")
h = html(lid, "ranger")
ok("Дополнительная атака" in h and "открыт 2 круг" in h, "следопыт 5: дополнительная атака и 2 круг — по уровню класса, а не героя")
r = pl.post(f"/levelup/{lid}", data=fill(h))
d, c = now()
ok(d["class_path"][-1] == "ranger" and c["class_name"] == "Следопыт 5 / Плут 1", "растёт выбранный класс")

# выключили настройку: набранное остаётся, свои классы растут, новых нет
mode("off")
x("DELETE FROM levelups WHERE character_id = ?", (hero,))
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, hero, 6, A.now()))
h = html(lid)
ok("Какой класс растёт" in h and "data-mcl-new" not in h.split("<script>")[0] and "Следопыт 5 → 6" in h, "«Нельзя» у героя с двумя классами: растут свои, новых нет")

# ---------- «Свободно»: каждый класс — вторым, каждый — первым ----------
mode("free")
lid = setup(**RANGER)
ok("Нужны характеристики" not in html(lid) and 'href="?as=bard"' in html(lid), "«Свободно»: характеристики не проверяются")
for one in D.CLASSES:
    if one["id"] == "ranger":
        continue
    lid = setup(**RANGER)
    h = html(lid, one["id"])
    r = pl.post(f"/levelup/{lid}", data=fill(h))
    if r.status_code != 302:
        print(re.findall(r'class="flash[^"]*"[^>]*>(.*?)<', r.get_data(as_text=True), re.S)[:4])
    d, c = now()
    assert r.status_code == 302 and d["class_path"] == ["ranger"] * 4 + [one["id"]], (one["id"], r.status_code)
    assert pl.get(f"/levelup/{lid}/done").status_code == 200 and pl.get(f"/character/{hero}").status_code == 200, one["id"]
ok(True, "каждый из 12 классов берётся вторым: страница, сохранение, итог, лист")
for one in D.CLASSES:
    if one["id"] == "wizard":
        continue
    subs = [s["id"] for s in one["subclasses"]]
    lid = setup(**{"class": one["id"], "subclass": subs[0], "level": 4})
    h = html(lid, "wizard")
    r = pl.post(f"/levelup/{lid}", data=fill(h, spell=["fire-bolt", "light", "mage-hand", "shield", "sleep", "magic-missile", "detect-magic", "mage-armor", "identify"]))
    d, c = now()
    assert r.status_code == 302 and d["class_path"][-1] == "wizard" and len(d["spells_by"]["wizard"]) == 9, (one["id"], r.status_code, d.get("spells_by"))
ok(True, "к каждому из 12 классов добавляется волшебник: 3 заговора и 6 заклинаний в книгу")

# ---------- ячейки ----------
lid = setup(**{"class": "paladin", "subclass": "devotion", "level": 4})
h = html(lid, "sorcerer")
ok("Ячейки общие для всех классов. Чародей: учить можно до 1 круга" in h, "ячейки общие, а учить можно по уровню класса")
pl.post(f"/levelup/{lid}", data=fill(h))
ok(M.slots(now()[1])[0] == [4, 2], "паладин 4 / чародей 1: уровень заклинателя 3 — ячейки 4 и 2")

# сводка: своё «Сл» у каждого класса
lid = setup(**RANGER)
h = html(lid, "wizard")
ok("Сл заклинаний (следопыт)" in h and "Сл заклинаний (волшебник)" in h and "Уровень героя" in h, "сводка: у каждого класса своя строка Сл (у следопыта вырос бонус мастерства)")
ok("Стандартн" not in h and re.search(r'<form[^>]*class="[^"]*plates', h), "страница — с плашками, без системных галочек")
print("ALL OK")
