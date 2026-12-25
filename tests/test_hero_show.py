"""«Показать столу» (turntables/hero_cards.py, static/hero-reveal.js).
Мастер раскрывает тайного героя когда угодно — кнопкой во вкладке «Отряд» или на пульте ТВ. У игроков в ту же секунду
открывается карточка: портрет, имя, раса, класс, описание внешности — и больше ничего. Бой раскрывает своих
участников короткой строкой. Кнопки нет ни у кого, кроме Мастера; о нераскрытых героях планшеты не узнают ничего."""
import json
import os
import time

from common import *
import seed  # noqa: F401
from turntables import hero_cards as HC
from turntables import zero_flow as Z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
NAMES = ("Ярослава", "Доброгнев", "Светозар")
PICK = {"Ярослава": ("wizard", "elf", "wood"), "Доброгнев": ("fighter", "dwarf", "hill"), "Светозар": ("rogue", "halfling", "lightfoot")}
HERO = {"Ярослава": "Велимудра Затаённая", "Доброгнев": "Громобой", "Светозар": "Тихомир"}
P = {n: client(n) for n in NAMES}
ID = {n: q("SELECT id FROM users WHERE username = ?", (n,))[0]["id"] for n in P}
URL = f"/campaign/{cid}/zero"
PARTY = f"/campaign/{cid}/party"
LOOK = "Седой дварф со шрамом через бровь.\n\nНосит <b>медный</b> обруч."
Z.SHUFFLE_MS = Z.REVEAL_STEP_MS = Z.LOT_MS = Z.ROOM_OUT_MS = 0
HC.ROOM_FADE_MS = HC.CARD_MS = HC.DECK_TAIL_MS = 0
A.problems_of = lambda ch: []


def act(action, **data):
    r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action=action, **data))
    assert r.status_code == 200, (action, r.status_code, r.get_data(as_text=True)[:200])


def post(who, path, **data):
    return P[who].post(path, data=dict(csrf_token=P[who].t, **data))


def hero(name):
    cls, race, sub = PICK[name]
    r = post(name, "/character/new", name=HERO[name], campaign_id=cid, data=json.dumps({"level": 1, "class": cls, "race": race, "subrace": sub}))
    assert r.status_code == 302, (name, r.status_code)
    hid = q("SELECT id FROM characters WHERE owner_id = ? ORDER BY id DESC", (ID[name],))[0]["id"]
    for c, action in ((P[name], "submit"), (gm, "approve")):
        assert c.post(f"/character/{hid}/approval", data=dict(csrf_token=c.t, action=action)).status_code == 302
    return hid


def fresh(mystery):
    """Кампания заново: нулевая сессия пройдена до конца, три героя согласованы."""
    x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
    x("DELETE FROM hero_show WHERE campaign_id = ?", (cid,))
    x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))
    for table in ("zero_slip", "zero_stage", "zero_run"):
        x(f"DELETE FROM {table} WHERE cid = ?", (cid,))
    x("UPDATE campaigns SET zero = ? WHERE id = ?",
      (json.dumps({"prologue": True, "class_repeat": False, "race_repeat": False, "mystery": mystery, "room": "masks"}), cid))
    for n in NAMES:
        x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID[n]))
    act("start")
    for n in NAMES:
        post(n, URL + "/slip", value=PICK[n][0])
    act("shuffle"); act("accept_all"); act("next")
    for n in NAMES:
        post(n, URL + "/slip", value=PICK[n][1], sub=PICK[n][2])
    act("shuffle"); act("accept_all"); act("next")
    return {n: hero(n) for n in NAMES}


def live(who):
    """Что планшет получил в опросе: карточки раскрытых и весь ответ текстом."""
    j = (gm if who == "gm" else P[who]).get("/live").get_json()
    return j.get("hero_cards"), json.dumps(j, ensure_ascii=False)


def show(c, hid, **headers):
    return c.post(f"/character/{hid}/show", data=dict(csrf_token=c.t), headers=headers)


def veiled(hid):
    return q("SELECT veiled FROM characters WHERE id = ?", (hid,))[0]["veiled"]


def page(c, path):
    r = c.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


print("== Загадка: у Мастера кнопки, у игроков — ничего ==")
H = fresh(True)
a_, b_, c_ = (H[n] for n in NAMES)
x("UPDATE characters SET data = json_set(data, '$.appearance', json(?)) WHERE id = ?", (json.dumps({"description": LOOK}), b_))
ok(all(veiled(h) for h in H.values()), "все три героя согласованы и остаются тайной")
html = page(gm, PARTY)
ok(all(f'action="/character/{h}/show"' in html for h in H.values()), "у Мастера во вкладке «Отряд» кнопка «Показать столу» у каждого тайного героя")
ok(html.count("Показать столу") >= 3 and "Тайна: стол видит" in html and "· тайна" in html, "у Мастера видно, кто ещё тайна: подпись на плитке и в окне героя")
remote = page(gm, "/tv/remote")
ok("Показать героя столу" in remote and all(f'action="/character/{h}/show"' in remote for h in H.values()), "на пульте ТВ — список тайных героев с кнопкой")
ok(all(HERO[n] in remote and n in remote for n in NAMES), "на пульте рядом с героем — кто им играет: это видит только Мастер")
ok(remote.count("Спрятать героя обратно не получится") == 3 and html.count("Спрятать героя обратно не получится") == 3,
   "раскрытие необратимо — кнопка переспрашивает, и в «Отряде», и на пульте")
for n in NAMES:
    html = page(P[n], PARTY)
    ok("/show" not in html and "Показать столу" not in html, f"{n}: кнопки «Показать столу» нет")
    ok("Ваш герой — тайна для остальных" in html, f"{n}: у своего героя сказано, что остальные его не видят")
    ok(not any(HERO[m] in html for m in NAMES if m != n), f"{n}: чужих тайных героев на странице нет")
    cards, text = live(n)
    ok(not cards and not any(HERO[m] in text for m in NAMES if m != n), f"{n}: планшет о чужих героях молчит")
ok(P["Ярослава"].get("/tv/remote").status_code == 403, "пульт — только Мастеру")

print("== Игрок не может раскрыть ни чужого героя, ни своего ==")
ok(show(P["Ярослава"], b_).status_code == 403 and veiled(b_), "чужого — отказ, герой остался тайной")
ok(show(P["Ярослава"], a_).status_code == 403 and veiled(a_), "своего — тоже отказ: раскрывает Мастер")
ok(not q("SELECT 1 FROM hero_show WHERE campaign_id = ? AND kind = 'reveal'", (cid,)), "событий раскрытия нет")
ok(gm.post(f"/character/{b_}/show", data={}).status_code in (400, 403) and veiled(b_), "без знака защиты формы раскрытие не проходит")
ok(show(gm, 999999).status_code == 404, "несуществующего героя нет")

print("== Мастер показывает героя столу ==")
r = show(gm, b_)
ok(r.status_code == 302 and r.headers["Location"].endswith(PARTY), "Мастер нажал «Показать столу» — возвращается во вкладку «Отряд»")
ok(not veiled(b_) and len(q("SELECT 1 FROM hero_show WHERE character_id = ? AND kind = 'reveal'", (b_,))) == 1, "герой раскрыт, событие одно")
ok("показан столу" in page(gm, PARTY), "Мастеру сказано, что карточка ушла на экран и игрокам")
cards, text = live("Ярослава")
ok(cards and len(cards) == 1 and cards[0]["kind"] == "reveal" and cards[0]["hero"]["name"] == HERO["Доброгнев"], "у другого игрока — карточка раскрытого героя")
h = cards[0]["hero"]
ok(h["race"] and "Дварф" in h["race"] and h["cls"] == "Воин" and h["text"] == LOOK, "на карточке раса с подрасой, класс и описание внешности")
ok(set(cards[0]) == {"key", "kind", "hero", "sign", "back", "mine"} and set(h) == {"name", "race", "cls", "letter", "img", "text"},
   "на карточке нет ничего сверх портрета, имени, расы, класса и описания")
ok("<svg" in cards[0]["sign"] and cards[0]["mine"] is False, "рубашка со знаком кампании; чужой герой — не «ваш»")
ok(HERO["Светозар"] not in text and "Доброгнев" not in json.dumps(cards, ensure_ascii=False), "о нераскрытом герое и об игроке планшет не сообщает")
mine, _ = live("Доброгнев")
ok(mine and mine[0]["mine"] is True and mine[0]["key"] == cards[0]["key"], "хозяину героя — та же карточка с пометкой «ваш герой»")
ok(live("gm")[0] is None, "Мастеру карточка не открывается: он сам её показал")
ok(live("Ярослава")[0][0]["key"] == cards[0]["key"], "ключ карточки постоянный: устройство покажет её один раз")
html = page(P["Ярослава"], PARTY)
ok(HERO["Доброгнев"] in html and HERO["Светозар"] not in html, "раскрытый герой появился в «Отряде» у игроков, остальные — нет")
ok("Ваш герой — тайна" not in page(P["Доброгнев"], PARTY), "у раскрытого героя подпись о тайне пропала")
html = page(gm, PARTY)
ok(f'action="/character/{b_}/show"' not in html and f'action="/character/{c_}/show"' in html, "у Мастера кнопка осталась только у нераскрытых")
remote = page(gm, "/tv/remote")
ok(f'action="/character/{b_}/show"' not in remote and f'action="/character/{c_}/show"' in remote, "на пульте — тоже")

print("== Повторное нажатие ничего не ломает ==")
r = show(gm, b_)
ok(r.status_code == 302 and len(q("SELECT 1 FROM hero_show WHERE character_id = ?  AND kind = 'reveal'", (b_,))) == 1, "второй раз событие не пишется")
ok("уже известен столу" in page(gm, PARTY), "Мастеру сказано, что герой уже известен")
r = show(gm, c_, **{"X-Requested-With": "fetch"})
ok(r.get_json() == {"ok": True} and not veiled(c_), "тихий запрос отвечает коротко и раскрывает героя")
ok(show(gm, c_, **{"X-Requested-With": "fetch"}).get_json() == {"ok": False}, "повторный тихий запрос — «уже раскрыт»")
r = gm.post(f"/character/{a_}/show", data=dict(csrf_token=gm.t, next="//evil.example/x"))
ok(r.status_code == 302 and "evil" not in r.headers["Location"] and not veiled(a_), "чужой адрес возврата не принимается")
ok(len(live("Светозар")[0]) == 3, "раскрыты все трое — у игрока три карточки по порядку")
ok("Показать героя столу" not in page(gm, "/tv/remote"), "раскрывать больше некого — раздел на пульте пропал")

print("== Карточка не вечная ==")
x("UPDATE hero_show SET at = ? WHERE campaign_id = ? AND kind = 'reveal'", (time.time() - HC.REVEAL_TTL - 5, cid))
ok(live("Светозар")[0] is None, "через десять минут планшет карточку уже не открывает: герой и так в «Отряде»")

print("== Бой раскрывает своих участников короткой строкой ==")
H = fresh(True)
a_, b_, c_ = (H[n] for n in NAMES)
r = gm.post(f"/campaign/{cid}/combat", data=dict(csrf_token=gm.t, action="start", pc=str(b_)))
ok(r.status_code in (200, 302) and not veiled(b_) and veiled(a_) and veiled(c_), "бой начат с одним героем — раскрыт только он")
cards, text = live("Ярослава")
ok(cards and [c["kind"] for c in cards] == ["fight"] and cards[0]["hero"]["name"] == HERO["Доброгнев"], "у игроков — строка «В бою раскрыт» про участника")
ok(HERO["Светозар"] not in text, "кто не в бою — остаётся тайной и на планшетах")
x("UPDATE hero_show SET at = ? WHERE campaign_id = ? AND kind = 'fight'", (time.time() - HC.TTL - 5, cid))
ok(live("Ярослава")[0], "строка про бой дождётся, пока игрок бросит инициативу: заставка боя её закрывает")
x("UPDATE hero_show SET at = ? WHERE campaign_id = ? AND kind = 'fight'", (time.time() - HC.REVEAL_TTL - 5, cid))
ok(live("Ярослава")[0] is None, "через десять минут строки про бой уже нет")
gm.post(f"/campaign/{cid}/combat", data=dict(csrf_token=gm.t, action="end"))

print("== Герои открыты: раскрывать нечего ==")
H = fresh(False)
ok(not any(veiled(h) for h in H.values()), "без загадки герои известны сразу")
html = page(gm, PARTY)
ok("/show" not in html and "· тайна" not in html and "Показать героя столу" not in page(gm, "/tv/remote"), "кнопок «Показать столу» нет ни в «Отряде», ни на пульте")
ok("Ваш герой — тайна" not in page(P["Ярослава"], PARTY) and live("Ярослава")[0] is None, "игрокам ни подписи, ни карточек")
r = show(gm, H["Ярослава"])
ok(r.status_code == 302 and not q("SELECT 1 FROM hero_show WHERE campaign_id = ? AND kind = 'reveal'", (cid,)), "нажатие по прямому адресу ничего не делает")

print("== Страница игрока: карточка, слой, оформление ==")
base, js, css, layers = read("templates/base.html"), read("static/hero-reveal.js"), read("static/hero-reveal.css"), read("static/layers.js")
ok(base.index("asset('live.js')") < base.index("asset('hero-cards.js')") < base.index("asset('hero-reveal.js')"), "стороны карточки подключены раньше окна раскрытия")
ok(base.count("asset('hero-reveal.css')") == 1 and base.count("asset('hero-cards.css')") == 1, "стили карточки подключены на страницах сайта")
html = page(P["Ярослава"], PARTY)
ok("hero-reveal.js" in html and "hero-cards.css" in html and "hero-reveal.js" not in page(gm, PARTY), "окно раскрытия грузится игрокам, Мастеру оно не нужно")
ok("setTimeout(close" not in js and "Escape" in js and "hr-close" in js, "карточка сама не закрывается: только кнопкой или клавишей")
ok("esc(h.text)" in js and "esc(it.hero.name)" in js and "esc(head)" in js, "текст героя вставляется безопасно")
ok("'seen:hero:'" in js and "LY.show('hero'" in js and "LY.may('hero')" in js, "карточка показывается один раз и стоит в общей очереди окон")
ok("it.kind === 'fight'" in js and "В бою раскрыт" in js and "Открыть карточку" in js, "бой — строкой, карточку можно открыть из неё")
ok("covered()" in js and "LY.PRIO.intro" in js, "строка про бой ждёт, пока уйдёт заставка на весь экран")
prio = dict((k.strip(), int(v)) for k, v in (p.split(":") for p in layers.split("var PRIO = {")[1].split("}")[0].split(",")))
ok(prio["message"] > prio["hero"] > prio["handout"], "раскрытый герой важнее материала Мастера, но уступает тайному посланию и заставкам")
ok("prefers-reduced-motion" in css and "prefers-reduced-motion" in js, "без движения карточка открывается сразу лицом")
ok("hero_hidden" in read("templates/party.html") and "hero_hidden" in read("templates/tv_remote.html"), "список тайных героев берётся из одного места")
print("ALL OK")
