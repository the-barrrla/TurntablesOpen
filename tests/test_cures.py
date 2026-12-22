"""Лечащая магия и скрытые болезни (turntables/cures.py): ответ игрокам одинаков, болен герой или здоров."""
import json

from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
F = {"X-Requested-With": "fetch"}
uid = q("SELECT id FROM users WHERE username='pl2'")[0]["id"]
mirra = seed.char("Мирра", uid, {"class": "cleric", "race": "human", "level": 17, "abilities_base": {"str": 10, "dex": 12, "con": 14, "int": 10, "wis": 17, "cha": 13},
                                 "spell_ids": ["lesser-restoration", "protection-from-poison", "detect-poison-and-disease", "heal", "mass-heal", "heroes-feast"]})
bron = seed.char("Брон", uid, {"class": "paladin", "race": "human", "level": 5, "abilities_base": {"str": 16, "dex": 10, "con": 14, "int": 8, "wis": 12, "cha": 15}})
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * 1440 + 19 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})


def post(c, url, **kw):
    return c.post(url, data=dict(kw, csrf_token=c.t), headers=F)


def cast(spell, *to, by=None, who=pl2, **kw):
    """Заклинание героя; возвращает строки лога, которые добавились: (общие, Мастеру)."""
    n = (q("SELECT MAX(id) m FROM log_entries")[0]["m"]) or 0
    d = {"csrf_token": who.t, "actor": f"pc:{by or mirra}", "type": "spell", "desc": spell, "src_sel": f"src-spell={spell}", "src_spell": spell, "econ": "", "slot": "",
         "effect": "none", "target": [f"pc:{t}" for t in to], "targets": [f"pc:{t}" for t in to]}
    r = who.post(f"/campaign/{cid}/action", data=dict(d, **kw))
    assert r.status_code in (200, 302), r.status_code
    rows = q("SELECT text, gm_only FROM log_entries WHERE id > ? ORDER BY id", (n,))
    return "\n".join(r["text"] for r in rows if not r["gm_only"]), "\n".join(r["text"] for r in rows if r["gm_only"])


def sick(ch, ill="sewer-plague", **show):
    post(gm, f"/campaign/{cid}/afflictions/infect", ill=ill, how="now", hero=ch, n="3")
    aid = q("SELECT id FROM afflictions ORDER BY id DESC")[0]["id"]
    if show:
        post(gm, f"/affliction/{aid}/symptoms", fx=["exh"], **show)
    return aid


stage = lambda aid: q("SELECT stage FROM afflictions WHERE id = ?", (aid,))[0]["stage"]
hints = lambda k: [dict(json.loads(r["data"]), id=r["id"]) for r in q("SELECT * FROM gm_hints WHERE kind = ? AND status = 'open' ORDER BY id", (k,))]
party = lambda c=gm: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
notes = lambda c: [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "affnote"]
strip_name = lambda s: s.replace("Торин", "*").replace("Элара", "*")

# ---------- здоровый и больной: слово в слово ----------
well, _ = cast("lesser-restoration", torin, restore="disease")
ok("Торин: если болезнь была, она прошла" in well, f"здоров: {well}")
aid = sick(torin)
ill, secret = cast("lesser-restoration", torin, restore="disease")
ok(ill == well, f"скрытая болезнь: тот же ответ\n{ill}\n{well}")
ok(stage(aid) == "cured" and "Сточная чума" in secret and "никто не знал" in secret, f"а на деле она снята, Мастер видит: {secret}")
ok(not notes(pl), "игрок карточки не получает")
h = hints("cured")
ok(len(h) == 1 and "Торин: тайная болезнь прошла" in party() and "Сказать: Мирра" in party(), "Мастеру — полоса с выбором, кому сказать")
ok("тайная болезнь" not in party(pl) + party(pl2), "игрокам — нет")
gm.post(f"/hint/{h[0]['id']}/told", data={"csrf_token": gm.t, "to": "by"})
c = notes(pl2)
ok(c and c[0]["title"] == "Болезнь была и прошла" and "Сточная" not in json.dumps(c, ensure_ascii=False) and not notes(pl), f"узнаёт заклинатель, без названия: {c}")
for p in c:
    post(pl2, p["url"])
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})

# ---------- «что найдётся» ----------
x("UPDATE afflictions SET stage = 'past'")
aid = sick(torin)
free, _ = cast("lesser-restoration", torin)
ok(free == well and stage(aid) == "cured", "без выбора — тоже лечит болезнь и тоже молчит")
x("UPDATE gm_hints SET status = 'closed'")
aid = sick(torin)
other, _ = cast("lesser-restoration", torin, restore="blinded")
ok("снимать нечего" in other and "болезн" not in other and stage(aid) == "hidden", f"выбрали слепоту: про болезнь ни слова {other}")

# ---------- о болезни знают все ----------
post(gm, f"/affliction/{aid}/symptoms", fx=["exh"], vis="all")
for p in notes(pl):
    post(pl, p["url"])
said, _ = cast("lesser-restoration", torin, restore="disease")
ok("Торин: болезнь прошла" in said and "если" not in said and stage(aid) == "cured", f"открытая болезнь проходит открыто: {said}")
ok([p["title"] for p in notes(pl)] == ["Болезнь прошла"] and not hints("cured"), "карточка хозяину, полосы нет")
for p in notes(pl):
    post(pl, p["url"])
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(stage(aid) == "shown" and not notes(pl), "«Отменить» возвращает болезнь и убирает карточку")

# ---------- видит только игрок героя ----------
x("UPDATE afflictions SET stage = 'past'")
aid = sick(elara, vis="hero")
alone, _ = cast("lesser-restoration", elara, by=bron, who=gm, restore="disease")
ok(strip_name(alone.split(":", 1)[-1]).count("если болезнь была") == 1 and "болезнь прошла" not in alone, f"болезнь видел один игрок: стол слышит обычный ответ {alone}")
ok(stage(aid) == "cured" and any(p["title"] == "Болезнь прошла" for p in notes(pl2)), "хозяину карточка")
for p in notes(pl2):
    post(pl2, p["url"])

# ---------- слизь аболета: до симптомов поддаётся, потом нужен 6 круг ----------
aid = sick(torin, "aboleth-slime")
cast("lesser-restoration", torin, restore="disease")
ok(stage(aid) == "cured", "в первую минуту лечит и малое")
aid = sick(torin, "aboleth-slime")
post(gm, f"/affliction/{aid}/symptoms", fx=["water", "nohp"], vis="all")
hard, _ = cast("lesser-restoration", torin, restore="disease")
ok(stage(aid) == "shown" and "не поддаётся" in hard, f"после — мало: {hard}")
cast("heal", torin, effect="heal", amount="70")
ok(stage(aid) == "cured", "«Полное исцеление» справляется")

# ---------- снимают все болезни сразу и молча ----------
x("UPDATE gm_hints SET status = 'closed'")
two = [sick(torin), sick(torin, "cackle-fever")]
pub, _ = cast("heal", torin, effect="heal", amount="70")
ok([stage(i) for i in two] == ["cured"] * 2 and "болезн" not in pub.lower() and len(hints("cured")) == 2, f"обе сняты, в логе ни слова: {pub}")

# ---------- «Наложение рук» ----------
x("UPDATE gm_hints SET status = 'closed'")
pl2.post(f"/character/{bron}/track", data={"csrf_token": pl2.t, "op": "res_presets"}, headers=F)
page = gm.get(f"/campaign/{cid}/action?actor=pc:{bron}").get_data(as_text=True)
ok('data-key="lay_on_hands"' in page and "снять болезнь, 5 хитов" in page, "в окне действия есть «На что»")
res = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (bron,))[0]["data"])["resources"]
i = next(k for k, r in enumerate(res) if r["key"] == "lay_on_hands")
left = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (bron,))[0]["data"])["resources"][i]["cur"]


def lay(what, n, to=torin):
    m = q("SELECT MAX(id) m FROM log_entries")[0]["m"]
    pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{bron}", "type": "feature", "desc": "Наложение рук", "src_sel": "src-feature=Наложение рук", "econ": "", "effect": "none",
                                              "res_idx": str(i), "res_n": str(n), "lay": what, "target": f"pc:{to}", "targets": f"pc:{to}"})
    return "\n".join(r["text"] for r in q("SELECT text FROM log_entries WHERE id > ? AND gm_only = 0", (m,)))


was = left()
aid = sick(torin)
lay("disease", 3)
ok(left() == was and stage(aid) == "hidden", "меньше 5 хитов — не записано")
t = lay("disease", 5)
ok(left() == was - 5 and stage(aid) == "cured" and "если болезнь была, она прошла" in t, f"5 хитов снимают болезнь: {t}")
ok(t == lay("disease", 5), "и здоровому тот же ответ")
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"])
st["conditions"] = [{"key": "poisoned"}]
x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps(st, ensure_ascii=False), torin))
t = lay("poison", 5)
ok("отравление снято" in t and not json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"])["conditions"], f"яд: {t}")

# ---------- «Обнаружение болезней и яда» ----------
aid = sick(torin)
pub, _ = cast("detect-poison-and-disease")
html = party()
ok("Мирра: «Обнаружение болезней и яда»" in html and "Торин — Сточная чума" in html and f"reveal:{aid}|{mirra}" in html, "Мастер видит, что нашлось, и может раскрыть заклинателю")
ok("чума" not in pub.lower() and "Сточная чума" not in party(pl2) + party(pl), "игроку сайт ничего не ответил")
w = gm.get(f"/campaign/{cid}/afflictions?view=reveal:{aid}|{mirra}").get_data(as_text=True)
ok(w.count(" checked") >= 1 and f'name="who" value="{mirra}" checked' in w and f'name="who" value="{torin}" checked' not in w, "в «Раскрыть» отмечен только заклинатель")

# ---------- «Восстановление» в простое ----------
x("UPDATE afflictions SET stage = 'past'")
x("UPDATE gm_hints SET status = 'closed'")
x("UPDATE character_state SET data = json_set(data, '$.exhaustion', 0, '$.marks', json('[]'), '$.conditions', json('[]'), '$.coins', json('{\"gp\": 500}'))")
PAGE = f"/campaign/{cid}/downtime"
exh = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"])["exhaustion"]


def week(what=None, days="7"):
    """Простой Торина: лечение (what — ключ недуга) или просто жизнь. Возвращает страницу игрока до выбора."""
    assert post(gm, PAGE, action="start", days=days, place="Морвен", pc=[str(torin)]).status_code == 200
    did = q("SELECT MAX(id) m FROM downtimes")[0]["m"]
    h = lambda op, **kw: post(pl, f"/downtime/{did}/hero/{torin}", op=op, **kw)
    text = pl.get(PAGE).get_data(as_text=True)
    if what is not None:
        r = h("add", act="recover", mode="week", sent="1", p_what=what)
        assert r.status_code == 200, r.get_data(as_text=True)[:200]
        r = h("ready")
        assert r.status_code == 200, r.get_data(as_text=True)[:200]
    else:
        post(gm, f"/downtime/{did}/hero/{torin}", op="simple")
    for act in ("rolls", "finish"):
        r = post(gm, PAGE, action=act)
        assert r.status_code == 200, r.get_data(as_text=True)[:200]
    return text


aid = sick(torin)
page = week("")
ok("чума" not in page.lower() and "Болезнь" not in page.split("Восстановление", 1)[-1][:900], "о тайной болезни страница простоя молчит")
ok(stage(aid) == "cured" and len(hints("cured")) == 1, "неделя лечения сняла её, Мастеру — полоса")
ok(not any("чума" in r["text"].lower() for r in q("SELECT text FROM log_entries WHERE gm_only = 0 AND private_to IS NULL ORDER BY id DESC LIMIT 5")), "в общем логе её нет")

aid = sick(torin)
post(gm, f"/affliction/{aid}/symptoms", fx=["exh", "nohp"], vis="all")
ok(exh() == 1, "симптомы: истощение 1")
week()
ok(exh() == 1 and stage(aid) == "shown", "простая жизнь болезнь не лечит, и истощение от неё не проходит")
ok(json.loads(q("SELECT data FROM afflictions WHERE id = ?", (aid,))[0]["data"]).get("pend"), "после простоя ждёт утренний спасбросок")
week(f"aff:{aid}")
ok(stage(aid) == "cured", "выбрал болезнь — она снята")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(stage(aid) == "shown", "отмена простоя её вернула")
print("ALL OK")
