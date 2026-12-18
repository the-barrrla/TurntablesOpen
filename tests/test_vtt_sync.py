"""Поле: синхронизация опросом — ревизия растёт при каждом изменении, пустой ответ 204, дельты и «gone», полное состояние
при старой ревизии, живые данные при смене версии кампании, указки и «смотрите сюда»."""
import time

from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)


def rev():
    return q("SELECT rev FROM campaign_maps WHERE id = ?", (mid,))[0]["rev"]


seen = [rev()]


def grew(what):
    seen.append(rev())
    ok(seen[-1] > seen[-2], f"ревизия растёт: {what}")


(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175); grew("фишка поставлена")
gob = add(gm, mid, [["mon", "srd:goblin", 3]], x=420, y=280); grew("существа поставлены")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([hero]), to=json.dumps({hero: [245, 175]})); grew("перемещение")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[0]]), side="neutral"); grew("правка фишки")
J(gm, f"/map/{mid}/edit", action="grid", px="70", ox="0", oy="0"); grew("правка сетки")
J(gm, f"/map/{mid}/token", action="del", ids=json.dumps([gob[2]])); grew("удаление")
J(gm, f"/map/{mid}/undo"); grew("отмена")
J(gm, f"/map/{mid}/redo"); grew("повтор")

# ---------- пустой опрос и дельты ----------
full = state(pl, mid).get_json()
ok(full["full"] and len(full["tokens"]) == 3 and full["rev"] == rev(), "первый запрос — полное состояние")
args = poll(full)
r = state(pl, mid, **args)
ok(r.status_code == 204 and r.data == b"", "ничего не изменилось — пустой ответ 204")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([gob[0]]), to=json.dumps({gob[0]: [35, 35]}))
d = state(pl, mid, **args).get_json()
ok("full" not in d and [t["id"] for t in d["tokens"]] == [gob[0]] and d["tokens"][0]["x"] == 35 and d["gone"] == [] and "live" not in d,
   "после перемещения — дельта только с этой фишкой, без живых данных")
ok(d["field"]["grid"]["px"] == 70 and d["rev"] > args["since"], "в дельте — новая ревизия и параметры поля")
args["since"] = d["rev"]
J(gm, f"/map/{mid}/token", action="del", ids=json.dumps([gob[1]]))
d = state(pl, mid, **args).get_json()
ok(d["tokens"] == [] and d["gone"] == [gob[1]], "удалённая фишка приходит в «gone»")
args["since"] = d["rev"]
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[0]]), hidden="1")
d = state(pl, mid, **args).get_json()
ok(d["tokens"] == [] and d["gone"] == [gob[0]], "спрятанная фишка у игрока исчезает (тоже «gone»)")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[0]]), hidden="0")
d = state(pl, mid, **poll(d)).get_json()
ok([t["id"] for t in d["tokens"]] == [gob[0]], "показанная — появляется снова")
args = poll(d)
ok(state(pl, mid, **args).status_code == 204, "после догона — снова 204")

# ---------- версия кампании: хиты и состояния ----------
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "damage", "n": "4"})
d = state(pl, mid, **args).get_json()
ok("full" not in d and d["tokens"] == [] and set(d["live"]) == {str(hero), str(gob[0])}, "изменились хиты — приходят живые данные всех видимых фишек")
ok(d["live"][str(hero)]["live"]["hp"] == d["live"][str(hero)]["live"]["max"] - 4 and "combat" in d, "хиты героя на фишке — те же, что в трекере")
args.update(lv=d["lv"])
ok(state(pl, mid, **args).status_code == 204, "и снова тихо")

# ---------- старая ревизия — полное состояние ----------
ok(state(pl, mid, **dict(args, since=10 ** 9)).get_json().get("full"), "ревизия из будущего (база восстановлена из копии) — полное состояние")
st = json.loads(q("SELECT settings FROM campaign_maps WHERE id = ?", (mid,))[0]["settings"])
st["ops_floor"] = args["since"]
x("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st), mid))
ok(state(pl, mid, **dict(args, since=args["since"] - 1)).get_json().get("full"), "ревизия старше сохранённых операций — полное состояние")
ok("full" not in (state(pl, mid, **dict(args, lv=0)).get_json()), "а с границы — ещё дельта")
x("UPDATE campaign_maps SET settings = '{}' WHERE id = ?", (mid,))
keep = A.vtt.DELTA_MAX
A.vtt.DELTA_MAX = 2
for i in range(3):
    J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([hero]), to=json.dumps({hero: [35 + 70 * i, 455]}))
ok(state(pl, mid, **args).get_json().get("full"), "слишком много пропущено — полное состояние")
A.vtt.DELTA_MAX = keep

# ---------- указка и «смотрите сюда» ----------
args = poll(state(pl, mid).get_json())
j = J(gm, f"/map/{mid}/ping", x="300", y="200")
d = state(pl, mid, **args).get_json()
ok(j["ok"] and [(p["x"], p["y"], p["kind"], p["who"]) for p in d["pings"]] == [(300, 200, "ping", "Мастер")] and d["tokens"] == [],
   "указка Мастера видна игроку следующим опросом")
ok(P(gm, f"/map/{mid}/ping", x="310", y="200").status_code == 429, "указка — не чаще раза в секунду")
j = J(pl, f"/map/{mid}/ping", x="100", y="100")
g = state(gm, mid, **poll(d)).get_json()
ok(j["ok"] and g["pings"][-1]["who"] == "Торин", "указка игрока подписана именем его героя")
A.vtt._last_ping.clear()
ok(P(pl, f"/map/{mid}/ping", x="100", y="100", kind="look").status_code == 403, "«Смотрите сюда» — только Мастер")
ok(P(gm, f"/map/{mid}/ping", x="-5", y="100").status_code == 400, "указка за краем поля не ставится")
A.vtt._last_ping.clear()
P(gm, f"/map/{mid}/tv", action="show")
J(gm, f"/map/{mid}/ping", x="420", y="210", kind="look")
t = state(pl, mid).get_json()["tv"]
ok(t["on"] and (t["view"]["cx"], t["view"]["cy"]) == (420, 210), "«Смотрите сюда» переводит камеру ТВ к точке")
x("UPDATE vtt_pings SET created_at = ?", (time.time() - 30,))
ok(state(pl, mid, since=0, lv=0, pg=0).get_json()["pings"] == [], "старые указки не показываются")
print("ALL OK")
