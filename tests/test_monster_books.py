"""Существа из книг (turntables/monster_books): данные каждой книги, фильтр и подпись, бой и окно «Действие»,
облики друида, встречи. Числа сверяются сами с собой: хиты — со средним по костям, опыт и бонус мастерства — с опасностью."""
import json
import os
import re

from common import *
import seed  # noqa: F401  (Мастер gm, игрок pl, текущая кампания)

from turntables import bestiary as B
from turntables import combat_rules as CR
from turntables import companions
from turntables import generators as G
from turntables import monster_books as MB
from turntables import monster_spells as MS
from turntables import shapes

COUNT = {"Monster Manual": 126, "Dungeon Master's Guide": 10, "Player's Handbook": 1, "Monsters of the Multiverse": 266, "Spelljammer: Adventures in Space": 92, "Fizban's Treasury of Dragons": 83, "Guildmasters' Guide to Ravnica": 81, "Explorer's Guide to Wildemount": 76, "Bigby Presents: Glory of the Giants": 71, "Planescape: Adventures in the Multiverse": 55, "Mythic Odysseys of Theros": 52, "Acquisitions Incorporated": 40, "Eberron: Rising from the Last War": 38, "The Book of Many Things": 36, "Van Richten's Guide to Ravenloft": 32, "Volo's Guide to Monsters": 12, "Tasha's Cauldron of Everything": 2, "Mordenkainen's Tome of Foes": 2, "Xanathar's Guide to Everything": 2}      # сколько существ в файле каждой книги
XP = dict(zip(B.CR_STEPS, [10, 25, 50, 100, 200, 450, 700, 1100, 1800, 2300, 2900, 3900, 5000, 5900, 7200, 8400, 10000, 11500, 13000,
                           15000, 18000, 20000, 22000, 25000, 33000, 41000, 50000, 62000, 75000, 90000, 105000, 120000, 135000, 155000]))
KEYS = {"id", "name", "en", "size", "type", "type_key", "align", "ac", "ac_note", "hp", "hd", "speed", "ab", "saves", "skills", "vuln",
        "res", "imm", "cimm", "senses", "langs", "cr", "cr_n", "xp", "pb", "notes", "env", "source_url", "book"} | set(MB.PARTS)
ENV = set().union(*G.TERRAIN_ENV.values())
ALIGN = (r"(обычно )?((законно|нейтрально|хаотично)-(добрый|нейтральный|злой)|нейтральный)|хаотично-добрый или нейтрально-добрый|без мировоззрения|мировоззрение эйдолона|"
         r"любое (мировоззрение|доброе|нейтральное|злое|законное|хаотичное)|любое, кроме (законного|доброго)|")
norm = lambda s: " ".join(s.lower().replace("ё", "е").split())          # noqa: E731

# ---------- 1. данные ----------
files = {f[:-5] for f in os.listdir(os.path.dirname(MB.__file__)) if f.endswith(".json")}
ok(files <= {c for c, _ in MB.BOOKS}, f"у каждого файла книги — строка в BOOKS: {files}")
got = {b: sum(m["book"] == b for m in MB.MONSTERS) for b in {m["book"] for m in MB.MONSTERS}}
ok(got == COUNT, f"существ по книгам: {got}")
for field in ("id", "name", "en"):
    seen = {}
    for m in B.SRD:
        if m.get(field):
            seen.setdefault(norm(m[field]), []).append(m["id"])
    twice = {k: v for k, v in seen.items() if len(v) > 1}
    ok(not twice or field == "en" and not any(i in {m["id"] for m in MB.MONSTERS} for v in twice.values() for i in v), f"повтор «{field}»: {twice}")
ok(all(m["book"] for m in B.SRD) and all(m["book"] in MB.SHORT for m in B.SRD), "у каждого существа — книга, у книги — короткая подпись")

for m in MB.MONSTERS:
    who = f"{m['book']}: {m['name']} ({m['id']})"
    thing = m["type_key"] == "object"                    # осадное орудие: только КД, хиты и выстрел
    ok(KEYS - ({"ab"} if thing else set()) <= set(m) <= KEYS | {"xp_note", "summon", "hp_note", "unique"}, f"{who}: поля {KEYS ^ set(m)}")
    ok(m["source_url"].startswith("https://5e14.dnd.su/bestiary/") and "/homebrew/" not in m["source_url"], f"{who}: источник")
    ok(m["size"] in B.SIZES and m["type_key"] in dict(B.TYPE_FILTER) and m["type"] and set(m["env"]) <= ENV, f"{who}: размер, тип, местность {m['env']}")
    ok(re.fullmatch(ALIGN, m["align"]), f"{who}: мировоззрение {m['align']!r}")
    ok(m["ac"] > 0 and (m["hp"] or m.get("hp_note")) and ("ab" not in m or len(m["ab"]) == 6 and all(0 <= a <= 30 for a in m["ab"])), f"{who}: характеристики")
    if m["cr"] == "—":
        ok(m["xp"] == 0 and m["cr_n"] == 0, f"{who}: без опасности нет и опыта")
    elif m["id"] == "damaged-flesh-golem":               # пять хитов без костей — так в книге
        ok((m["hp"], m["hd"]) == (5, ""), f"{who}: хиты")
    elif not thing:
        hd = re.fullmatch(r"(\d+)к(\d+)(?:([+−-])(\d+))?", m["hd"])
        ok(hd, f"{who}: кости хитов {m['hd']!r}")
        avg = int(hd[1]) * (int(hd[2]) + 1) / 2 + (int(hd[4]) * (1 if hd[3] == "+" else -1) if hd[4] else 0)
        ok(abs(max(1, int(avg)) - m["hp"]) <= 1, f"{who}: хиты {m['hp']}, по костям {avg}")
        ok(m["cr"] in XP and m["cr_n"] == B.cr_value(m["cr"]) and (m["xp"] == XP[m["cr"]] or m["cr"] == "0" and m["xp"] == 0), f"{who}: опыт {m['xp']} при опасности {m['cr']}")
        ok(m["pb"] == max(2, 2 + (int(m["cr_n"]) - 1) // 4), f"{who}: бонус мастерства {m['pb']}")
    for part in MB.PARTS:
        for a in m[part]:
            t = a["d"]
            ok(a["n"] and a["l"] == t and re.search("[а-яё]", t) and "??" not in t and "  " not in t, f"{who}: «{a['n']}» — текст")
            ok(", ," not in t and "{" not in t and not (a["n"].startswith("Мультиатака") and re.search(r"[Оо]дну атаку\b(?! мечом)", t)), f"{who}: «{a['n']}» — {t[:90]}")
            if re.match(r"(Рукопашная|Дальнобойная)", t):
                p = CR.parse_monster_attack(t)
                ok(p and (p["dmg"] and p["dtype"] or re.search(r"Попадание: [а-яё]", t)), f"{who}: атака «{a['n']}» — {p}")
            elif part != "traits" and "спасбросок" in t and not MS.is_list(m[part], m[part].index(a)):
                p = CR.parse_monster_save(t)
                ok(p is None or p["ab"] and 5 <= p["dc"] <= 30 and (not p["dmg"] or p["dtype"] or "выбранного вида" in t or "на выбор" in t), f"{who}: спасбросок «{a['n']}» — {p}")
    if any(re.search("колдовство|использование заклинаний", a["n"].lower()) for a in m["traits"]) or any(MS.is_list(m[p], i) for p in ("actions", "bonus") for i in range(len(m[p]))):
        s = MS.parse(m)
        ok(s and s["spells"] and s["ability"] and not s["unknown"], f"{who}: заклинания {s}")
    sb = B.statblock(m)
    ok(sb["source_url"] and bool(sb["abilities"]) == ("ab" in m), f"{who}: статблок")

# ---------- 2. список: фильтр и подпись; игроку — закрыто ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
page = gm.get("/bestiary").get_data(as_text=True)
ok('<select name="book"' in page and "Monster Manual&nbsp;·&nbsp;4" in page and page.count('class="mon-row"') == len(B.SRD), "список: все существа и выбор книги")
def page_of(word):
    h = gm.get("/bestiary", query_string={"q": word}).get_data(as_text=True)
    return h.count('class="mon-row"') - len(re.findall(r'class="mon-row"[^>]*\shidden>', h))


for word in ("чёрный дракон", "черный дракон"):
    n = page_of(word)
    ok(n and n == page_of("ЧЁРНЫЙ ДРАКОН"), f"поиск: «{word}» — «е» и «ё» одна буква ({n})")
ok("data-bf-end" in page and "IntersectionObserver" in page, "список открывается порциями: полторы тысячи строк сразу тормозят телефон")
ok("Орудия и предметы" in page and ">None" not in page and " None" not in page, "у орудий свой тип; пустых чисел нет")
for book in COUNT:
    n = sum(m["book"] == book for m in B.SRD)
    page = gm.get("/bestiary", query_string={"book": book}).get_data(as_text=True)
    ok(len(re.findall(r'class="mon-row"[^>]*data-book="[^"]*"[^>]*>', page)) == len(B.SRD) and page.count('class="mon-row"') - len(re.findall(r'class="mon-row"[^>]*\shidden>', page)) == n,
       f"фильтр «{book}»: видно {n}")
with A.app.test_request_context():
    mine, srd = B.search(A.get_db(), q="гит", book="Monster Manual")
ok(not mine and {m["id"] for m in srd} >= {"githyanki-warrior", "githzerai-monk"}, "поиск внутри книги; свои враги при выбранной книге скрыты")
h = gm.get("/bestiary/m/srd:mind-flayer").get_data(as_text=True)
ok("Источник: " in h and "Monster Manual" in h and "5e14.dnd.su/bestiary/237-mind-flayer" in h, "в статблоке — книга и ссылка на источник")
h = gm.get("/bestiary/m/srd:trebuchet").get_data(as_text=True)
ok("8к10" in h and "Опасность" not in h and 'class="sb-abilities"' not in h and "Спас ТЕЛ" not in h and "Пасс. восп." not in h and "None" not in h, "требушет: КД, хиты и выстрел, без выдуманных характеристик")
h = gm.get("/bestiary/m/srd:avatar-of-death").get_data(as_text=True)
ok("половина максимума хитов того, кто вытянул карту" in h and "None" not in h, "Образ смерти: хиты словами")
ok(gm.get("/bestiary/new?from=srd:trebuchet").status_code == 200 and "None" not in gm.get("/bestiary/new?from=srd:avatar-of-death").get_data(as_text=True), "своё на основе орудия и Образа смерти")
ok(pl.get("/bestiary").status_code != 200 and pl.get("/bestiary/m/srd:beholder").status_code == 403, "игроку новые существа закрыты")
ok("Перенаправление" not in pl.get("/bestiary/m/srd:goblin-boss").get_data(as_text=True), "и на закрытой странице их способностей нет")

# ---------- 3. бой: добавить, атака и спасбросок в окне «Действие», бонусное действие ----------
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps(
    [{"enemy_pick": "Бехолдер", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гитъянки-рыцарь", "enemy_count": "2", "hp_mode": "std"}],
    ensure_ascii=False)})
rows = q("SELECT id, name, monster, hp_max FROM combatants WHERE monster != ''")
by = {}
for r in rows:
    by.setdefault(r["monster"], []).append(r)
ok(len(by.get("srd:beholder", [])) == 1 and len(by.get("srd:githyanki-knight", [])) == 2 and by["srd:beholder"][0]["hp_max"] == 180, f"в бою: {rows}")
with A.app.test_request_context():
    opt = A.actor_options(f"en:{by['srd:githyanki-knight'][0]['id']}", cid)
ok(any(a["name"] == "Серебряный двуручный меч" and a["econ"] == "action" for a in opt["monster_actions"]) and opt["mon_spells"]["dc"] == 13, "окно «Действие»: атака и заклинания рыцаря")
for add in ({"enemy_pick": "Баллиста", "hp_mode": "std"}, {"enemy_pick": "Образ смерти", "hp_mode": "custom", "enemy_hp": "22"}, {"enemy_pick": "Образ смерти", "hp_mode": "std"}):
    gm.post(f"/campaign/{cid}/combat", data=dict(add, csrf_token=gm.t, action="add_enemy", enemy_count="1"))
hp = [(r["monster"], r["hp"]) for r in q("SELECT monster, hp FROM combatants WHERE monster IN ('srd:ballista', 'srd:avatar-of-death') ORDER BY id")]
ok(hp == [("srd:ballista", 50), ("srd:avatar-of-death", 22), ("srd:avatar-of-death", None)], f"в бой: баллиста и Образ смерти со своими хитами — {hp}")
ok(gm.get(f"/campaign/{cid}/party").status_code == 200 and pl.get(f"/campaign/{cid}/party").status_code == 200, "«Отряд» с ними открывается у Мастера и у игрока")
with A.app.test_request_context():
    opt = A.actor_options("en:%d" % q("SELECT id FROM combatants WHERE monster = 'srd:ballista'")[0]["id"], cid)
ok(opt["monster_actions"][0]["name"] == "Болт", "баллиста стреляет в окне «Действие»")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "add_enemy", "enemy_pick": "Архидруид", "hp_mode": "std", "enemy_count": "1"})
aid = q("SELECT id FROM combatants WHERE monster = 'srd:archdruid'")[0]["id"]
with A.app.test_request_context():
    opt = A.actor_options(f"en:{aid}", cid)
names = {a["name"] for a in opt["monster_actions"]}
ok({"Посох", "Дикий огонь", "бонусное: Изменение облика (2/день)"} <= names and not any("заклинаний" in n or "день каждое" in n or n == "Неограниченно" for n in names),
   f"окно «Действие»: список заклинаний среди атак не стоит — {names}")
ok(opt["mon_spells"]["dc"] == 17 and {"entangle", "tree-stride", "mass-cure-wounds"} <= {s["id"] for s in opt["spells"]}, "колдовство-действие (сборники) — на вкладке «Заклинание»")
ok(gm.get(f"/campaign/{cid}/action?actor=en:{aid}").status_code == 200, "окно «Действие» архидруида открывается")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "add_enemy", "enemy_pick": "Весенний эладрин", "hp_mode": "std", "enemy_count": "1"})
eid = q("SELECT id FROM combatants WHERE monster = 'srd:spring-eladrin'")[0]["id"]
with A.app.test_request_context():
    opt = A.actor_options(f"en:{eid}", cid)
sword = [a["name"] for a in opt["monster_actions"]].index("Длинный меч") + 1
j = gm.get(f"/campaign/{cid}/attack/info?actor=en:{eid}&target=pc:{torin}&src=src-monster={sword}").get_json()
ok(j["ok"] and j["dmg"] == "Урон: 1к8+2 рубящий (или 1к10+2) + 5к8 психический", f"подсказка урона: второй вариант удара — вместо основного, а не вдобавок: {j}")
real = A.bestiary.get
A.bestiary.get = lambda ref, db: dict(real(ref, db), bonus=[{"n": "Рывок в сторону", "l": "Отход бонусным действием."}]) if ref else None
with A.app.test_request_context():
    opt = A.actor_options(f"en:{by['srd:beholder'][0]['id']}", cid)
A.bestiary.get = real
econ = {a["name"]: a["econ"] for a in opt["monster_actions"]}
ok(econ.get("бонусное: Рывок в сторону") == "bonus" and econ.get("легендарное: Луч из глаз") == "free" and econ.get("Укус") == "action", f"окно «Действие»: чем платят за действие — {econ}")
v = B.form_values(dict(B.SRD_BY_ID["goblin"], bonus=[{"n": "Рывок", "l": "Отход."}]))
ok("Рывок (бонусное действие): Отход." in v["actions"], "«Сделать своего на основе» не теряет бонусные действия")

# ---------- 4. облики друида, призыв, встречи ----------
beasts = {b["ref"][4:] for b in shapes.beasts(30)}
ok({"allosaurus", "ankylosaurus", "pteranodon", "cave-bear"} <= beasts and all(B.SRD_BY_ID[i]["type_key"] == "beast" for i in beasts), "новые звери — облики друида, и только звери")
ok("old-croaker" not in beasts and "giant-toad" in beasts, "именной зверь — не облик друида: игрок не узнает о нём заранее")
ok(shapes.glyph("srd:allosaurus") != "🐾" and shapes.glyph("srd:pteranodon") != "🐾", "у новых зверей свой знак")
ok("pixie" in companions.conjured("фея"), "пикси приходит на «Призыв лесных существ»")
with A.app.test_request_context():
    for key, words in G.TERRAIN_ENV.items():
        names = {m["name"] for m in B.SRD if m["book"] in G.ENV_BOOKS and words & set(m.get("env") or ())}
        page = gm.get(f"/campaign/{cid}/generators/encounter?terrain={key}&diff=deadly&heroes=6&level=20")
        ok(page.status_code == 200 and names, f"встреча «{key}»: {len(names)} существ книг")
ok("giant-fly" not in beasts, "муха из статуэтки без опасности — не облик друида")
ok(not any(m["type_key"] == "object" for k in G.TERRAIN_ENV for m in G.terrain_creatures(k)), "осадных орудий в случайных встречах нет")
print("ALL OK")
