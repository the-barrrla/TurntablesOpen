"""Настройки кампании, раздел «Недуги» (turntables/turn_panel.py, ключи af_…): ответы Мастера по умолчанию и каждый другой вариант."""
import json
import re

from common import *
import seed

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
c0 = q("SELECT * FROM campaigns WHERE id = ?", (cid,))[0]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # дварф: преимущество против яда
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # герой игрока pl2
uid2 = q("SELECT id FROM users WHERE username='pl2'")[0]["id"]
mirra = seed.char("Мирра", uid2, {"class": "cleric", "race": "human", "level": 11, "abilities_base": {"str": 10, "dex": 10, "con": 14, "int": 10, "wis": 16, "cha": 12},
                                 "spell_ids": ["lesser-restoration"]})
F = {"X-Requested-With": "fetch"}
NOON = 100 * 1440 + 12 * 60
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (NOON, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
KEEP = {"af_due": "ask", "af_adv": "die", "af_cure": "same", "af_ammo": "1", "af_blade": "own", "af_tell": "feel", "af_list": "known",
        "af_sev": "ask", "af_saw": "mark", "af_term": "short", "af_quirk": "own", "af_remind": True, "af_no": True}


def setting(sub=True, **kw):
    """Записать настройки кампании формой: остальное — как по умолчанию."""
    data = {"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current", "combat_rules_form": "1"}
    if sub:
        data["cb_af_sub"] = "1"
        data.update({"cb_" + k: "1" if v is True else v for k, v in {**KEEP, **kw}.items() if v is not False})
    r = gm.post(f"/campaign/{cid}/edit", data=data)
    ok(r.status_code == 302, f"настройки записаны: {kw}")
    with A.app.test_request_context():
        got = A.campaign_rules(cid)["combat"]
    return {k: got[k] for k in KEEP}


def post(c, url, **kw):
    r = c.post(url, data=dict(kw, csrf_token=c.t), headers=F)
    assert r.status_code == 200, (url, r.status_code, r.get_data(as_text=True)[:300])
    return r.get_json()


plain = lambda s: re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), s)
win = lambda view="now": plain(gm.get(f"/campaign/{cid}/afflictions", query_string={"view": view}).get_data(as_text=True))
prompts = lambda c, kind="affnote": [p for p in c.get("/live").get_json()["prompts"] if p["type"] == kind]
said = lambda c: json.dumps(prompts(c), ensure_ascii=False)
sheet = lambda c, ch: c.get(f"/character/{ch}").get_data(as_text=True)
party = lambda c=gm: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
state = lambda ch: json.loads((q("SELECT data FROM character_state WHERE character_id = ?", (ch,)) or [{"data": "{}"}])[0]["data"])
last = lambda: (lambda r: dict(r, d=json.loads(r["data"])))(q("SELECT * FROM afflictions ORDER BY id DESC LIMIT 1")[0])
rid = lambda: q("SELECT MAX(id) m FROM roll_requests")[0]["m"]
hints = lambda k: q("SELECT id FROM gm_hints WHERE kind = ? AND status = 'open'", (k,))


def log(since, gm_only=0):
    return "\n".join(r["text"] for r in q("SELECT text FROM log_entries WHERE id > ? AND gm_only = ? AND private_to IS NULL ORDER BY id", (since, gm_only)))


mark = lambda: q("SELECT COALESCE(MAX(id), 0) m FROM log_entries")[0]["m"]


def fresh():
    """Чистый стол: ни недугов, ни карточек, ни просьб, полдень."""
    for sql in ("DELETE FROM afflictions", "DELETE FROM hero_notices", "DELETE FROM gm_hints", "DELETE FROM roll_requests", "DELETE FROM roll_request_to",
                "UPDATE character_state SET data = json_remove(data, '$.marks', '$.conditions', '$.damage', '$.exhaustion')"):
        x(sql)
    x("UPDATE campaigns SET world_time = ? WHERE id = ?", (NOON, cid))


# ---------- что записано ----------
with A.app.test_request_context():
    ok({k: A.campaign_rules(cid)["combat"][k] for k in KEEP} == KEEP, "по умолчанию — ответы Мастера")
ok(setting(sub=False) == KEEP, "форма без раздела «Недуги» умолчаний не сбивает")
other = {"af_due": "self", "af_adv": "plus", "af_cure": "true", "af_ammo": "3", "af_blade": "all", "af_tell": "name", "af_list": "all",
         "af_sev": "five", "af_saw": "all", "af_term": "all", "af_quirk": "all", "af_remind": False, "af_no": False}
ok(setting(**other) == other, "другие варианты записались")
ok(setting(af_tell="вздор", af_saw="") == KEEP, "чужое значение — умолчание")
h = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
card = h.split('id="aff-rules"')[1].split("</section>")[0]
ok(all(f'name="cb_{k}"' in card for k in KEEP) and card.count(" checked") == len(KEEP), "в карточке «Недуги» все настройки, выбрано по одному варианту")
ok('href="#aff-rules"' in h, "и ссылка в оглавлении")

# ---------- болезни: симптомы сами ----------
infect = lambda ch, ill="sewer-plague", n="3", **kw: post(gm, f"/campaign/{cid}/afflictions/infect", ill=ill, how=kw.pop("how", "now"), hero=ch, n=n, **kw)
clock = lambda mins: gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(mins)})
infect(torin)
days = last()["due"] - NOON
clock(days)
ok(last()["stage"] == "hidden" and not prompts(pl) and "пора симптомам" in party(), "по умолчанию срок вышел — полоса у Мастера")
fresh(), setting(af_due="self")
infect(torin)
clock(days - 1)
ok(last()["stage"] == "hidden", "до срока болезнь молчит")
n = mark()
clock(1)
a = last()
ok(a["stage"] == "shown" and state(torin)["exhaustion"] == 1 and "пора симптомам" not in party(), "«Начнутся сами»: в срок симптомы пошли, полосы нет")
ok("нездоровится" in said(pl) and "чума" not in said(pl).lower() and "чума" not in log(n).lower(), "игроку — самочувствие без названия")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(last()["stage"] == "hidden" and not state(torin).get("exhaustion"), "отмена сдвига часов вернула и болезнь")
fresh()
infect(torin, n="0")
ok(last()["stage"] == "shown", "срок «0» — сразу")

# ---------- тайный спасбросок: вторая кость, +5, не учитывать ----------
def dose(ch=torin, psn="midnight-tears"):
    """Отравить сейчас → (окно у игрока, строка просьбы)."""
    post(gm, f"/campaign/{cid}/afflictions/poison", psn=psn, at="now", hero=ch, way="ingested")
    return pl.get("/live").get_json()["rolls"][0], q("SELECT * FROM roll_request_to WHERE request_id = ?", (rid(),))[0]


got = {}
for how in ("die", "plus", "none"):
    fresh(), setting(af_adv=how)
    r, to = dose()
    meta = json.loads(q("SELECT meta FROM roll_requests WHERE id = ?", (rid(),))[0]["meta"])
    got[how] = (to["bonus"], bool(meta["modes"]), win(f"save:{rid()}"))
ok(got["die"][1] and not got["plus"][1] and not got["none"][1], f"вторая кость — только по умолчанию: {[g[1] for g in got.values()]}")
ok(got["plus"][0] == got["die"][0] + 5 and got["none"][0] == got["die"][0], f"«Молча +5» — в бонусе: {[g[0] for g in got.values()]}")
ok("преимущество +5" in got["plus"][2] and "преимущество" not in got["none"][2], "Мастер видит, что учтено")
fresh(), setting(af_adv="none")
x("UPDATE character_state SET data = json_set(data, '$.conditions', json('[]')) WHERE character_id = ?", (elara,))
post(gm, f"/campaign/{cid}/horror", hero=[torin], dc="13", note="", fail="")
ok(not pl.get("/live").get_json()["rolls"][0].get("hidden"), "открытый бросок ужаса настройка не трогает")

# ---------- лечение ----------
def heal(ch, what="disease"):
    n = mark()
    pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{mirra}", "type": "spell", "desc": "lesser-restoration", "src_sel": "src-spell=lesser-restoration",
                                              "src_spell": "lesser-restoration", "econ": "", "slot": "", "effect": "none", "target": [f"pc:{ch}"], "targets": [f"pc:{ch}"], "restore": what})
    return log(n)


fresh(), setting(af_cure="true")
ok("Торин: болезни нет." in heal(torin), "«Сказать правду»: здоровому — болезни нет")
infect(torin)
t = heal(torin)
ok("Торин: болезнь прошла" in t and "болезни нет" not in t and "чума" not in t.lower() and last()["stage"] == "cured", f"скрытая болезнь: прошла, но без названия: {t}")
ok("Болезнь прошла" in said(pl) and not hints("cured"), "карточка сразу у игрока, Мастера не спрашиваем")
fresh(), setting()
ok("если болезнь была, она прошла" in heal(torin), "по умолчанию ответ один на всех")

# ---------- яд на оружии ----------
def item(name, kind, data, qty=1):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 1, ?, 0, ?)",
             (torin, name, kind, qty, json.dumps(data, ensure_ascii=False), A.now()))


rapier = item("Рапира", "weapon", {"equipped": True, "srd": "rapier", "damage": "1к8", "dtype": "колющий", "props": ["finesse"]})
arrows, venom = item("Стрелы", "ammo", {}, 20), item("Змеиный яд", "consumable", {"psn": "serpent-venom"}, 5)
names = lambda: [t["name"] for t in pl.get(f"/item/{venom}/poison").get_json()["targets"]]
ok("Одна стрела" in names(), "книжный яд — на одну стрелу")
n = mark()
post(pl, f"/item/{venom}/poison", target=rapier)
ok("яд" not in log(n), "про отравленный клинок отряд не знает")
setting(af_ammo="3", af_blade="all")
ok("Три стрелы" in names(), "«Три стрелы» — на любой яд")
post(pl, f"/item/{venom}/poison", target=arrows)
ok(json.loads(q("SELECT data FROM items WHERE id = ?", (arrows,))[0]["data"])["poison"]["n"] == 3, "и на стрелах он на трёх")
n = mark()
post(pl, f"/item/{venom}/poison", target=rapier)
ok("яд на оружии" in log(n), "«Весь отряд»: запись в общем журнале")

# ---------- что узнаёт отравленный ----------
def poisoned(**kw):
    """Простое отравление «Кровью ассасина»: провал, 9 урона → (карточка, общий журнал, форма итогов)."""
    fresh(), setting(**kw)
    r, _ = dose(psn="assassins-blood")
    post(pl, r["url"], die1="1", die2="1")
    page, n = win(f"save:{rid()}"), mark()
    post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", **{f"a{torin}": "9"}, **({"feel": "Во рту привкус меди."} if 'name="feel"' in page else {}))
    return prompts(pl)[-1], log(n), page


c, pub, page = poisoned()
ok(c["title"] == "Вам плохо" and "привкус меди" in c["text"] and "Кровь" not in json.dumps(c, ensure_ascii=False), f"по умолчанию — урон и самочувствие: {c}")
c, pub, page = poisoned(af_tell="name")
ok(c["title"] == "Кровь ассасина" and last()["stage"] == "known", f"«Сразу название»: {c}")
ok("Кровь ассасина" in sheet(pl, torin) and "Кровь ассасина" not in pub + party(pl2) + sheet(pl2, elara), "знает только сам отравленный")
c, pub, page = poisoned(af_tell="loss")
raw = json.dumps(c, ensure_ascii=False)
ok(c["title"] == "Вы теряете хиты" and c["icon"] == "hurt" and "яд" not in raw.lower() and "меди" not in raw and 'name="feel"' not in page, f"«Только потерю хитов»: {raw}")
ok("яд" not in pub.lower() and "poison" not in json.dumps(state(torin).get("hit") or {}), f"и в журнале с анимацией яда нет: {pub}")

# ---------- «Известные яды и болезни» ----------
fresh(), setting()
ok("Яд виверны" not in sheet(pl, torin), "неузнанного в листе нет")
setting(af_list="all")
h = sheet(pl, torin)
ok("aff-lore" in h and "Яд виверны" in h and "Полуночные слёзы" in h, "«Все яды книги»")
setting(af_list="none")
post(gm, f"/campaign/{cid}/afflictions/infect", ill="sewer-plague", how="now", hero=torin, n="3")
post(gm, f"/affliction/{last()['id']}/symptoms", fx=["exh"], vis="all")
post(gm, f"/affliction/{last()['id']}/reveal", who=[torin], tell_name="1")
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{last()['id']}")
ok("aff-lore" not in sheet(pl, torin) and "aff-lore" in sheet(gm, torin), "«Без списка» — у игрока раздела нет, у Мастера есть")

# ---------- безумие: что видят остальные и срок ----------
def mad(kind="short", row="61", n="4", ch=torin, **kw):
    fresh(), setting(**kw)
    since = mark()
    post(gm, f"/campaign/{cid}/afflictions/madness", kind=kind, hero=ch, **{f"row_{kind}": row, f"words_{kind}": "Стены дышат."}, **({f"dur_{kind}": n} if n else {}))
    return log(since)


pub = mad()
ok("не в себе" in pub and "Видения" not in pub + party(pl2) and "Не в себе" in party(pl2), "по умолчанию остальные видят «Не в себе»")
pub = mad(af_saw="all")
ok("«Видения»" in pub and "Видения" in party(pl2) and "увидят то же" in win("mad"), f"«Всё»: название видно отряду: {pub}")
pub = mad(af_saw="none")
ok(not pub and "Не в себе" not in party(pl2) and "Видения" not in party(pl2) and "Видения" in sheet(pl, torin), f"«Ничего»: отряд не знает, игрок знает: {pub}")
ok("остальные не знают" in sheet(pl, torin) and "ничего не узнают" in win("mad"), "и об этом сказано игроку и Мастеру")
n = mark()
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{last()['id']}")
ok("легче" not in log(n), "и когда прошло, общий журнал молчит")
mad(af_saw="none")
t = heal(torin, "madness")
ok(last()["stage"] == "cured" and "если безумие было, оно прошло" in t and "Видения" not in t, f"заклинание лечит и такое, но тайну не выдаёт: {t}")
mad("long", "11", "3")
ok("не скоро" in said(pl), "срок долгого игрок не знает")
mad("long", "11", "3", af_term="all")
ok("не скоро" not in said(pl) and "Пройдёт через" in said(pl), "«Любого»: срок на карточке")

# ---------- причуда ----------
pub = mad("forever", "71", None)
ok(not pub and "Стены дышат" not in sheet(pl2, elara) + party(pl2) and "Стены дышат" in sheet(pl, torin) and "не видят" in said(pl), "по умолчанию причуду знают игрок и Мастер")
pub = mad("forever", "71", None, af_quirk="all")
ok("новая слабость" in pub and "Стены дышат" in pub and "её видят" in said(pl), f"«Весь отряд»: запись в общем журнале: {pub}")
begin = lambda: gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "2"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
begin()
ok(len(hints("quirks")) == 1, "в начале сессии — напоминание")
setting(af_remind=False)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
begin()
ok(not hints("quirks"), "выключили — не напоминаем")

# ---------- «Не хочу это играть» ----------
mad()
ok(prompts(pl)[-1].get("no") and "/refuse" in sheet(pl, torin), "кнопка есть")
mad(af_no=False)
ok(not prompts(pl)[-1].get("no") and "/refuse" not in sheet(pl, torin), "выключили — кнопки нет ни на карточке, ни в листе")
pl.post(f"/affliction/{last()['id']}/refuse", data={"csrf_token": pl.t}, headers=F)
ok(not last()["d"].get("no") and "Не в себе" in party(pl2), "и старой ссылкой от строки не отказаться")

# ---------- ужас ----------
def horror(die, **kw):
    fresh(), setting(**kw)
    post(gm, f"/campaign/{cid}/horror", hero=[torin], dc="15", note="", fail="")
    post(pl, pl.get("/live").get_json()["rolls"][0]["url"], die1=str(die), die2=str(die))
    return re.findall(r'name="do_\d+" value="(\w+)" checked', win(f"save:{rid()}"))


bonus = (horror(1), q("SELECT bonus FROM roll_request_to WHERE request_id = ?", (rid(),))[0]["bonus"])[1]
ok(horror(1) == ["short"], "по умолчанию отмечено короткое")
ok(horror(1, af_sev="five") == ["long"] and horror(15 - bonus - 1, af_sev="five") == ["short"], "«По разнице»: провал на 5 и больше — долгое")
soon = lambda: re.search(r'name="fail" value="(\w*)" checked', gm.get(f"/campaign/{cid}/rolls").get_data(as_text=True).split('data-ask-for="horror"')[1]).group(1)
ok(soon() == "", "в окне «Ужас» — «Решу по итогам»")
setting(af_sev="short")
ok(soon() == "short", "«Сразу короткое» выбрано заранее")
print("ALL OK")
