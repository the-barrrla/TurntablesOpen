"""Поле: общее для нескольких выбранных фишек. Урон — с сопротивлениями каждого и половиной для спасшихся, лечение, состояния;
одно нажатие — один шаг «Отменить»; выбранные вступают в идущий бой; всё это только у Мастера."""
from vtt_util import *
import seed

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
AB = {"str": 10, "dex": 14, "con": 14, "int": 10, "wis": 14, "cha": 10}
hero = seed.char("Аэль", uid["pl"], {"class": "rogue", "level": 5, "race": "human", "abilities_base": AB})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Ущелье", w=1400, h=980, name="Ущелье 20x14.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(h,) = add(gm, mid, [["pc", hero]], *C(2, 2))
g1, g2 = add(gm, mid, [["mon", "srd:goblin", 2]], *C(8, 2))
(sk,) = add(gm, mid, [["mon", "srd:skeleton"]], *C(8, 8))             # уязвим к дробящему, иммунитет к яду
(late,) = add(gm, mid, [["mon", "srd:goblin"]], *C(14, 10))
TOK, FIGHT = f"/map/{mid}/token", f"/map/{mid}/combat"


def check(what, cond, more=""):
    assert cond, (what, more)
    print("ok", what)


def T(tid, c=None):
    return tokens(c or gm, mid)[tid]


def hp(*ids):
    tk = tokens(gm, mid)
    return [tk[i]["live"]["hp"] for i in ids]


def harm(ids, n, c=None, half=(), **kw):
    return P(c or gm, TOK, action="harm", ids=json.dumps(list(ids)), n=str(n), half=json.dumps(list(half)), **kw)


def cond(ids, key, on=1, c=None):
    return P(c or gm, TOK, action="cond", ids=json.dumps(list(ids)), key=key, on=str(on))


def conds(tid):
    return [c["k"] for c in T(tid)["live"].get("conds") or []]


def step(way="undo"):
    return J(gm, f"/map/{mid}/{way}")


# ---------------- вне боя: хиты на самой фишке ----------------
x("UPDATE vtt_tokens SET hp = 40, hp_max = 40 WHERE map_id = ? AND actor LIKE 'mon:%'", (mid,))
x("UPDATE campaigns SET live_version = live_version + 1")
j = harm([g1, sk], 9, dt="bludg").get_json()
check("вне боя: урон с уязвимостью скелета", j["ok"] and hp(g1, sk) == [31, 22], (j.get("error"), hp(g1, sk)))
check("в ответе — кому сколько", "−9" in j["many"]["text"] and "−18 (уязв.)" in j["many"]["text"], j["many"])
r = step()
check("отмена возвращает хиты обоим", r["ok"] and not r["warn"] and hp(g1, sk) == [40, 40], (r, hp(g1, sk)))
check("повтор снова снимает", step("redo")["ok"] and hp(g1, sk) == [31, 22], hp(g1, sk))
harm([g1, sk], 99, heal="1")
check("лечение — не выше максимума", hp(g1, sk) == [40, 40], hp(g1, sk))
r = cond([g1, sk], "prone")
check("вне боя состояний нет — сказано словами", r.status_code == 409 and "бой" in r.get_json()["error"], r.get_json())
check("пустое число и ноль не проходят", harm([g1], "").status_code == 400 and harm([g1], 0).status_code == 400)
check("чужое состояние не проходит", cond([h], "zzz").status_code == 400)

# ---------------- бой ----------------
assert J(gm, FIGHT, action="start", ids=json.dumps([h, g1, g2, sk]))["ok"]
top = T(h)["live"]["hp"]
n_log = q("SELECT COUNT(*) n FROM log_entries WHERE campaign_id = ? AND undo IS NOT NULL", (cid,))[0]["n"]
j = harm([h, g1, sk], 15, dt="fire", half=[g1]).get_json()
check("бой: всем огонь, спасшемуся половина", hp(h, g1, sk) == [top - 15, 33, 25], hp(h, g1, sk))
check("половина отмечена", "−7 (½)" in j["many"]["text"], j["many"])
check("запись с отменой одна на всех", q("SELECT COUNT(*) n FROM log_entries WHERE campaign_id = ? AND undo IS NOT NULL", (cid,))[0]["n"] == n_log + 1)
check("хиты врагов в журнал игроков не попали", "33" not in "".join(e["text"] for e in q("SELECT text FROM log_entries WHERE campaign_id = ? AND gm_only = 0", (cid,))[-3:]))
harm([g1, sk], 10, dt="poison")
check("иммунитет к яду: скелет цел", hp(g1, sk) == [23, 25], hp(g1, sk))
harm([g2], 10, dt="slash")
check("отмена идёт по шагам", step()["ok"] and hp(g2) == [40] and step()["ok"] and hp(g1, sk) == [33, 25], hp(g1, g2, sk))
r = step()
check("третья отмена возвращает и героя", r["ok"] and not r["warn"] and hp(h, g1, sk) == [top, 40, 40], (r, hp(h, g1, sk)))
r = step("redo")
check("повтор снова снимает всем", r["ok"] and not r["warn"] and hp(h, g1, sk) == [top - 15, 33, 25], (r, hp(h, g1, sk)))
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
check("отмена в журнале тоже возвращает всех", hp(h, g1, sk) == [top, 40, 40], hp(h, g1, sk))

# ---------------- после шага в журнале есть новое ----------------
harm([h, g1], 5)
P(gm, f"/pc/{hero}/track", op="damage", n="1")
if T(h)["live"]["hp"] != top - 6:                    # адрес трекера — из ссылок фишки
    P(gm, T(h)["links"]["track"], op="damage", n="1")
was = hp(h, g1)
r = step()
check("после новой записи хиты не трогаем и говорим почему", r["ok"] and "журнал" in r["warn"] and hp(h, g1) == was, (r["warn"], hp(h, g1), was))

# ---------------- состояния ----------------
j = cond([h, g1, g2], "prone").get_json()
check("ничком — всем сразу", j["ok"] and all("prone" in conds(i) for i in (h, g1, g2)), [conds(i) for i in (h, g1, g2)])
cond([g1], "poisoned")
cond([g1, g2], "poisoned")
check("у кого было — не задвоилось", conds(g1).count("poisoned") == 1 and "poisoned" in conds(g2))
cond([h, g1, g2], "prone", 0)
check("сняли у всех, прочее осталось", not any("prone" in conds(i) for i in (h, g1, g2)) and "poisoned" in conds(g1))
check("отмена снятия", step()["ok"] and all("prone" in conds(i) for i in (h, g1, g2)))
j = cond([g1, late], "blinded").get_json()
check("кто вне боя — пропущен, об этом сказано", j["ok"] and "blinded" in conds(g1) and "1" in j["many"]["text"], j["many"])

# ---------------- вступить в идущий бой ----------------
check("бой уже идёт — второй не начать", P(gm, FIGHT, action="start", ids=json.dumps([late])).status_code == 409)
j = J(gm, FIGHT, action="join", ids=json.dumps([g1, late]))
order = state(gm, mid).get_json()["combat"]["order"]
check("новый — в бою, прежний не задвоен", j["ok"] and j["joined"] == 1 and len(order) == 5 and T(late)["key"].startswith("en:"), (j.get("joined"), len(order)))
check("игроки узнали", "вступают" in q("SELECT text FROM log_entries WHERE campaign_id = ? AND kind = 'combat' AND gm_only = 0 ORDER BY id DESC LIMIT 1", (cid,))[0]["text"])
check("все уже в бою — отказ", P(gm, FIGHT, action="join", ids=json.dumps([g1, late])).status_code == 409)
(hid,) = add(gm, mid, [["mon", "srd:ogre"]], *C(16, 4))
P(gm, TOK, action="edit", ids=json.dumps([hid]), hidden="1")
n = q("SELECT COUNT(*) n FROM log_entries WHERE campaign_id = ? AND gm_only = 0", (cid,))[0]["n"]
J(gm, FIGHT, action="join", ids=json.dumps([hid]))
check("спрятанный вступает молча", q("SELECT COUNT(*) n FROM log_entries WHERE campaign_id = ? AND gm_only = 0", (cid,))[0]["n"] == n and "Огр" not in text_of(state(pl, mid)))

# ---------------- права ----------------
b4 = hp(h, g1)
check("игроку нельзя", harm([h, g1], 5, pl).status_code == 403 and cond([h], "prone", 0, pl).status_code == 403 and P(pl, FIGHT, action="join", ids="[]").status_code in (302, 403) and hp(h, g1) == b4)
page = gm.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True)
check("блок подключён только у Мастера", "vtt-many.js" in page and "vtt-many.js" not in pl.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True))
print("ALL OK")
