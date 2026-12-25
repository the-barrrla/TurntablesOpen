"""Фракции (turntables/factions.py): отношение и история, отмена, подсказки, тайное (страницы, поиск, вики, данные страниц, телевизор, картинки),
ложное лицо, члены и звания, слова из карточек НПС, плашка."""
import json
import re
from common import *  # noqa: F401,F403
import seed
from vtt_util import png, tv_client
from turntables import crests
from turntables.factions_data import PRESETS, TIERS, tier

gm, cid = seed.gm, seed.cid
pl, pl2, tv = client("pl", create=False), client("pl2", create=False), tv_client(gm)
hid = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
FETCH = {"X-Requested-With": "fetch"}


def send(url, good=True, c=None, **data):
    r = (c or gm).post(url, data={"csrf_token": (c or gm).t, **data}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(bool(j.get("ok")) is good, f"{data.get('action')}: {r.status_code} {j.get('error') or j.get('text')}")
    return j


def all_(good=True, **data):
    return send(f"/campaign/{cid}/factions/edit", good, **data)


def ed(fid, good=True, **data):
    return send(f"/faction/{fid}/edit", good, **data)


def new(name, preset=""):
    return int(all_(action="new", name=name, preset=preset)["url"].rsplit("/", 1)[1])


def npc(name, faction="", revealed=("name",), listed=1):
    return x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
             (cid, name, json.dumps({"faction": faction}, ensure_ascii=False), json.dumps(list(revealed)), listed, A.now(), A.now()))


def text(r):
    raw = r.get_data(as_text=True)
    return json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else raw


def seen(c, word):
    """Где игрок может наткнуться на слово: страницы, поиск, подсказки поиска, данные обновления."""
    urls = [f"/campaign/{cid}/factions", f"/campaign/{cid}/party", f"/campaign/{cid}/npcs", f"/search?q={word}", f"/search/suggest?q={word}", "/live", "/", f"/campaign/{cid}/log"]
    urls += [f"/npc/{r['id']}" for r in q("SELECT id FROM npcs")] + [f"/character/{hid['Торин']}", f"/character/{hid['Элара']}"] + [f"/faction/{r['id']}" for r in q("SELECT id FROM factions")]
    out = []
    for u in urls:
        page = text(c.get(u))
        if u.startswith("/search?"):           # сам запрос страница поиска повторяет в поле и в заголовке
            page = "".join(re.findall(r'<ul class="results">.*?</ul>', page, re.S))
        if word in page:
            out.append(u)
    return out


def board():
    return tv.get("/tv/state").get_json()["factions"]


def last(fid):
    return q("SELECT * FROM faction_events WHERE faction_id = ? ORDER BY id DESC LIMIT 1", (fid,))[0]


# ---- данные
ok([tier(n) for n in (-10, -8, -7, -5, -4, -2, -1, 0, 1, 2, 4, 5, 7, 8, 10)] == [-3, -3, -2, -2, -1, -1, 0, 0, 0, 1, 1, 2, 2, 3, 3], "ступени шкалы")
ok(all(crests.clean(p[1]) == p[1] for p in PRESETS.values()), "гербы заготовок рисуются")
r = gm.get(f"/crest/{PRESETS['guard'][1]}.svg")
ok(r.status_code == 200 and r.mimetype == "image/svg+xml" and b"<script" not in r.data, "герб отдаётся картинкой")
ok(gm.get("/crest/%3Cscript%3E.svg").status_code == 404 and gm.get("/crest/heater.plain.red.red.nope.red.svg").status_code == 404, "чужая строка герба: 404")

# ---- создать, доступ
g1 = new("Стража", "guard")
row = q("SELECT * FROM factions WHERE id = ?", (g1,))[0]
ok(row["motto"] and json.loads(row["perks"]) and json.loads(row["ranks"]), "заготовка заполнила девиз, звания, ступени")
all_(False, action="new", name="стража")
all_(False, action="new", name="  ")
ok(pl.post(f"/faction/{g1}/edit", data={"csrf_token": pl.t, "action": "known", "v": "1"}, headers=FETCH).status_code in (302, 403, 404), "игрок не правит")
ok(not q("SELECT 1 FROM faction_events"), "и ничего не записалось")
ok(gm.get(f"/faction/{g1}").status_code == 200 and gm.get(f"/campaign/{cid}/factions").status_code == 200, "страницы Мастера")

# ---- тайная фракция: нигде
ed(g1, action="set", name="Багряный Коготь", motto="Кровью и сталью", goal="Захватить трон", notes="Предатель Осмунд", ranks="Коготок; Клык", open_motto="1")
n1 = npc("Рейн", "Багряный Коготь, Портовые")
ed(g1, action="member", who=f"npc:{n1}", rank="Клык", shown="1")
ed(g1, action="change", delta="3", why="Спасли гонца")
ok(q("SELECT shown_at FROM faction_events")[0]["shown_at"] == "", "незнакомая фракция: изменение отряду не показано")
for w in ("Багряный Коготь", "Кровью и сталью", "Спасли гонца", "Клык"):
    ok(seen(pl, w) == [], f"игрок не находит «{w}»: {seen(pl, w)}")
ok(pl.get(f"/faction/{g1}").status_code == 404 and gm.get(f"/faction/{g1}?as=player").status_code == 404, "страница скрытой фракции: 404, и «Глазами игрока» тоже")
ok("Багряный" not in text(tv.get("/tv/state")) and board()["rows"] == [], "телевизор молчит")
ok("Фракции" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "без знакомых фракций раздела у игрока нет")

# ---- знакомство
ed(g1, action="known", v="1")
page = pl.get(f"/faction/{g1}").get_data(as_text=True)
ok("Багряный Коготь" in page and "Кровью и сталью" in page and TIERS[1] in page and "Клык" in page, "знакомая: имя, открытый девиз, ступень, открытый член")
ok("Захватить трон" not in page and "Предатель" not in page and "Спасли гонца" not in page and "+3" not in page, "закрытая цель, заметки, прошлая причина и число не видны")
ok(seen(pl, "Захватить трон") == [] and seen(pl, "Предатель Осмунд") == [], "и нигде больше")
ok(f"/search?q=Багряный" in seen(pl, "Багряный") and "/search/suggest?q=Багряный" in seen(pl, "Багряный"), "поиск знакомую находит")
ok('id="factions"' in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "полоса гербов на «Отряде»")
rows = board()["rows"]
ok([(e["kind"], e["name"], e["word"]) for e in rows] == [("known", "Багряный Коготь", TIERS[1])], "плашка знакомства")
ok(pl.get("/live").get_json()["factions"]["rows"] == rows and gm.get("/live").get_json()["factions"] is None, "она же у игрока, Мастеру нет")

# ---- изменения и что видят
ed(g1, action="change", delta="-2", why="Обокрали склад", show="rel")
e = last(g1)
ok("Обокрали склад" not in "".join(text(pl.get(u)) for u in (f"/faction/{g1}", f"/campaign/{cid}/party", f"/campaign/{cid}/log", "/live")), "«Без причины»: причина игроку не уходит")
row = board()["rows"][-1]
ok((row["dir"], row["was"], row["t"]) == (-1, 1, 0) and not {"delta", "score", "why"} & set(row), "плашка: направление и ступени, без чисел и причин")
ed(g1, action="change", delta="-5", why="Тайный донос", show="none")
ok(seen(pl, "Тайный донос") == [] and len(board()["rows"]) == 2, "«Ничего»: ни записи, ни плашки")
ok(TIERS[0] in pl.get(f"/faction/{g1}").get_data(as_text=True) and "−4" in gm.get(f"/faction/{g1}").get_data(as_text=True), "у игрока ступень прежняя, у Мастера настоящая")
hidden = last(g1)["id"]
ed(g1, action="show", event=hidden, show="all")
ok("Тайный донос" in pl.get(f"/faction/{g1}").get_data(as_text=True) and board()["rows"][-1]["t"] == -1, "открыли позже: видно, и плашка пришла")
ed(g1, action="change", delta="0", good=False)
ed(g1, action="change", to="-10")
ed(g1, action="change", delta="-1", good=False)
ed(g1, action="void", event=last(g1)["id"])
ok("−4" in gm.get(f"/faction/{g1}").get_data(as_text=True), "отмена в истории вернула −4")
ed(g1, action="void", event=e["id"])
ok("−2, " in gm.get(f"/faction/{g1}").get_data(as_text=True), "отменить можно и старую строку")
ed(g1, action="void", event=e["id"])
n = len(board()["rows"])
ed(g1, action="change", delta="1", why="Помирились")
log = last(g1)["log_id"]
r = gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(r.status_code in (200, 302) and not q("SELECT 1 FROM faction_events WHERE log_id = ?", (log,)), "общая кнопка «Отменить» убирает запись")
ok(len(board()["rows"]) == n, "отменённое до показа на телевизор не попадёт")

# ---- бой: плашка ждёт
x("INSERT INTO combats (campaign_id, started_at, updated_at) VALUES (?, ?, ?)", (cid, A.now(), A.now()))
ok(board()["hold"] is True and pl.get("/live").get_json()["factions"]["hold"] is True, "в бою плашка ждёт")
x("DELETE FROM combats")
ok(board()["hold"] is False, "после боя выходит")

# ---- один герой
ed(g1, action="change", delta="4", who=hid["Торин"], why="Торин вернул печать", show="all")
a_, b_ = pl.get(f"/faction/{g1}").get_data(as_text=True), pl2.get(f"/faction/{g1}").get_data(as_text=True)
ok("Торин вернул печать" in a_ and "Торин вернул печать" not in b_, "личное отношение видит хозяин героя, второй игрок нет")
ok(any(r["who"] == "Торин" for r in pl.get("/live").get_json()["factions"]["rows"]) and not any(r["who"] for r in board()["rows"] + pl2.get("/live").get_json()["factions"]["rows"]),
   "плашка про героя только у его игрока")

gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(f"/campaign/{cid}/log" not in seen(pl2, "Торин вернул печать"), "личное, отменённое Мастером, в общий лог не выходит")
gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})
ok(f"/campaign/{cid}/log" not in seen(pl2, "Торин вернул печать") and "Торин вернул печать" in pl.get(f"/faction/{g1}").get_data(as_text=True), "и возвращённое тоже, а у хозяина оно снова есть")

# ---- связи и подсказки
g2, g3, g4 = new("Воры"), new("Купцы"), new("Храм")
all_(action="link", a=g1, b=g2, kind="war", note="Старая кровь", shown="")
all_(action="link", a=g1, b=g3, kind="ally", shown="1")
all_(action="link", a=g4, b=g1, kind="rival")
all_(False, action="link", a=g1, b=g1, kind="ally")
ed(g1, action="change", delta="3", why="Отстояли ворота")
e = last(g1)
ok({h["f"]: h["d"] for h in json.loads(e["hints"])} == {g2: -2, g3: 2, g4: -1}, "враг минус половина, союзник плюс половина, соперник минус 1")
ok(not q("SELECT 1 FROM faction_events WHERE faction_id IN (?, ?, ?)", (g2, g3, g4)), "само ничего не изменилось")
ed(g1, action="hint", event=e["id"], to=g2, v="yes")
ed(g1, False, action="hint", event=e["id"], to=g2, v="yes")
ed(g1, action="hint", event=e["id"], to=g3, v="no")
ed(g1, False, action="hint", event=e["id"], to=g3, v="yes")
ok(last(g2)["delta"] == -2 and json.loads(last(g2)["hints"]) == [], "принятая подсказка записана, цепочки нет")
ok(seen(pl, "Старая кровь") == [] and seen(pl, "Купцы") == [], "скрытая связь и незнакомый союзник игроку не видны")
ed(g2, action="known", v="1")
ok("Старая кровь" not in pl.get(f"/faction/{g1}").get_data(as_text=True) and seen(pl, "Старая кровь") == [], "обе известны, связь всё ещё тайная")
all_(action="link", a=g2, b=g1, kind="war", note="Старая кровь", shown="1")
ok("Старая кровь" in pl.get(f"/faction/{g1}").get_data(as_text=True) and len(q("SELECT 1 FROM faction_links WHERE a = ? AND b = ?", (g1, g2))) == 1, "открыли связь: видна, строка одна")

# ---- ложное лицо
g5 = new("Чёрное Око", "cult")
ed(g5, action="set", name="Чёрное Око", mask_name="Любители звёзд")
ed(g5, action="known", v="1")
ed(g5, action="member", who=f"npc:{n1}", rank="Глашатай")
ed(g5, action="change", delta="2", why="Пожертвование")
ok(seen(pl, "Чёрное Око") == [] and seen(pl, "Глашатай") == [] and seen(pl2, "Чёрное Око") == [], "настоящего имени и тайного членства игрок не находит")
ok("Чёрное" not in text(tv.get("/tv/state")) and "Любители звёзд" in seen(pl, "Любители звёзд") or f"/faction/{g5}" in seen(pl, "Любители звёзд"), "видна под ложным")
ok(PRESETS["cult"][1] not in "".join(text(pl.get(u)) for u in (f"/faction/{g5}", f"/campaign/{cid}/factions", "/live")), "настоящего герба в данных страницы нет")
ed(g5, action="crest", side="mask", spec="round.plain.blue.sky.star.gold")
ok("round.plain.blue.sky.star.gold" in pl.get(f"/faction/{g5}").get_data(as_text=True), "ложный герб показан")
ed(g5, action="mask", v="0")
u = [r for r in board()["rows"] if r["kind"] == "unmask"]
ok(len(u) == 1 and u[0]["name"] == "Чёрное Око" and u[0]["old"] == "Любители звёзд" and "Чёрное Око" in pl.get(f"/faction/{g5}").get_data(as_text=True), "раскрыто: плашка и имя")
ed(g1, action="set", name="Багряный Коготь", mask_name="Дозор", motto="Кровью и сталью", open_motto="1")
ok("Багряный Коготь" in pl.get(f"/faction/{g1}").get_data(as_text=True), "ложное имя, вписанное позже, известное не подменяет")

# ---- своя картинка герба
def pic(side, color):
    r = gm.post(f"/faction/{g5}/edit", data={"csrf_token": gm.t, "action": "crest", "side": side, "file": (png(color=color), "x.png")}, headers=FETCH, content_type="multipart/form-data")
    ok(r.get_json()["ok"], "картинка загружена")
    return q("SELECT crest, mask_crest FROM factions WHERE id = ?", (g5,))[0]["crest" if side == "crest" else "mask_crest"]


real, mask = pic("crest", (200, 0, 0)), pic("mask", (0, 0, 200))


def code(c, name):
    r = c.get(f"/faction-pic/{name}.s.webp")
    r.close()
    return r.status_code


ok((code(pl, real), code(pl, mask), code(tv, real)) == (200, 404, 200), "показана настоящая, ложную игрок не достанет")
ed(g5, action="mask", v="1")
ok((code(pl, real), code(pl, mask), code(gm, real), code(tv, real)) == (404, 200, 200, 404), "под ложным лицом настоящую картинку не достать даже по адресу")
ed(g5, action="known", v="0")
ok(code(pl, mask) == 404 and pl.get(f"/faction/{g5}").status_code == 404, "скрыли фракцию: и картинки нет")

# ---- герой в тайной фракции
ed(g5, action="member", who=f"pc:{hid['Торин']}", rank="Внимающий")
ok(pl.get(f"/faction/{g5}").status_code == 200 and pl2.get(f"/faction/{g5}").status_code == 404, "свою фракцию игрок видит, второй нет")
ok("Внимающий" in pl.get(f"/character/{hid['Торин']}").get_data(as_text=True) and seen(pl2, "Внимающий") == [], "звание на листе хозяина, у второго игрока нигде")
ok("Чёрное Око" not in pl.get(f"/character/{hid['Торин']}").get_data(as_text=True), "и под ложным именем")
ok("Внимающий" not in text(tv.get("/tv/state")), "телевизор о членстве молчит")
ok("Чёрное Око" not in gm.get(f"/character/{hid['Торин']}/print").get_data(as_text=True), "на печатный лист тайное членство не попадает")
ed(g1, action="member", who=f"pc:{hid['Торин']}", rank="Клык", shown="1")
ok("Багряный Коготь" in gm.get(f"/character/{hid['Торин']}/print").get_data(as_text=True), "открытое членство печатается")

# ---- НПС: тайное членство, скрытый НПС, маска имени
page = pl.get(f"/npc/{n1}").get_data(as_text=True)
ok("Багряный Коготь" in page and "Любители звёзд" not in page and "Чёрное" not in page, "на карточке НПС только открытое членство")
n2 = npc("Тень", listed=0)
ed(g1, action="member", who=f"npc:{n2}", rank="Шпион", shown="1")
ok("Шпион" not in pl.get(f"/faction/{g1}").get_data(as_text=True), "НПС не из общего списка в членах не виден")
n3 = npc("Граф Орлок", revealed=())
ed(g1, action="member", who=f"npc:{n3}", rank="Покровитель", shown="1")
ok("Орлок" not in pl.get(f"/faction/{g1}").get_data(as_text=True), "имя нераскрытого НПС не утекает")
g_page = gm.get(f"/npc/{n1}")
ok(g_page.status_code == 200 and 'id="npc-factions"' in g_page.get_data(as_text=True), "у Мастера карточка с привязкой")
r = gm.post(f"/faction/{g3}/edit", data={"csrf_token": gm.t, "action": "member", "who": f"npc:{n1}", "rank": "", "shown": "", "next": f"/npc/{n1}"})
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/npc/{n1}"), "привязка с карточки возвращает на неё")

# ---- старое поле НПС
a1, a2 = npc("Боб", "Портовые", ("name", "faction")), npc("Ганс", "портовые; Купцы")
page = gm.get(f"/campaign/{cid}/factions").get_data(as_text=True)
ok("Портовые" in page, "слово из карточек предложено")
key = A.key_of("Портовые")
before = q("SELECT id, data FROM npcs ORDER BY id")
all_(action="words", key=key, to="new")
f = q("SELECT id FROM factions WHERE name = 'Портовые'")[0]["id"]
ok({(r["ref_id"], r["shown"]) for r in q("SELECT * FROM faction_members WHERE faction_id = ?", (f,))} == {(n1, 0), (a1, 1), (a2, 0)}, "связаны все трое, открыт только тот, у кого поле было открыто")
ok([tuple(r) for r in q("SELECT id, data FROM npcs ORDER BY id")] == [tuple(r) for r in before], "карточки НПС не изменились")
all_(False, action="words", key=key, to="new")
npc("Ян", "Рыбаки")
all_(action="words", key=A.key_of("Рыбаки"), to="skip")
ok("Рыбаки" not in gm.get(f"/campaign/{cid}/factions").get_data(as_text=True), "«Не фракция» больше не предлагается")

# ---- звание, удаление, восстановление
m = q("SELECT id FROM faction_members WHERE faction_id = ? AND kind = 'pc'", (g1,))[0]["id"]
ed(g1, action="member_set", member=m, rank="Вожак")
ed(g2, False, action="member_set", member=m, rank="Чужой")
ok(q("SELECT rank FROM faction_members WHERE id = ?", (m,))[0]["rank"] == "Вожак", "звание правится только у своей фракции")
ed(g1, action="gone")
ok(pl.get(f"/faction/{g1}").status_code == 404 and seen(pl, "Багряный Коготь") in ([], [f"/campaign/{cid}/log"]), "удалённой нигде нет, кроме прошлых строк лога")
all_(action="back", faction=g1)
ok("Вожак" in pl.get(f"/faction/{g1}").get_data(as_text=True), "вернули вместе с членами и историей")

# ---- телевизору страницы закрыты
ok(tv.get(f"/campaign/{cid}/factions").status_code in (302, 403, 404) and tv.get(f"/faction/{g1}").status_code in (302, 403, 404), "телевизору страницы закрыты")
print("ALL OK")
