"""«Фазы босса» (turntables/boss_phases.py): пороги от любого урона, сцена, отмена, настоящая смерть; игроки о фазах не знают."""
from vtt_util import *
import seed

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
FETCH = {"X-Requested-With": "fetch"}
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
PARTY, SECRET = f"/campaign/{cid}/party", ("Зверь", "Пепел", "зверем", "boss", "phase", "порог", "фаз")


def post(url, c=gm, **d):
    r = c.post(url, data=dict(d, csrf_token=c.t), headers=FETCH)
    return r.status_code, (r.get_json(silent=True) or {})


def ph(at, name="", when="pct", **kw):
    return dict({"when": when, "at": at, "name": name, "hp": "keep"}, **kw)


def plan(title, phases, ref="", pid=None, **kw):
    s, j = post(f"/campaign/{cid}/boss/plan" + (f"/{pid}" if pid else ""), boss=json.dumps(dict({"title": title, "monster": ref, "phases": phases}, **kw)))
    return j if s != 200 else q("SELECT id FROM boss_plans ORDER BY updated_at DESC, id DESC LIMIT 1")[0]["id"] if pid else q("SELECT MAX(id) i FROM boss_plans")[0]["i"]


def fight(*enemies):
    if q("SELECT 1 FROM combats"):
        post(f"/campaign/{cid}/combat", action="end")
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps(list(enemies))})
    return [r["id"] for r in q("SELECT id FROM combatants WHERE kind = 'enemy' ORDER BY id")]


def foe(name="Барон", hp=100, **kw):
    return dict({"enemy_pick": name, "enemy_count": "1", "hp_mode": "custom", "enemy_hp": str(hp)}, **kw)


row = lambda i: q("SELECT * FROM combatants WHERE id = ?", (i,))[0]  # noqa: E731
boss = lambda i: json.loads(row(i)["boss"] or "{}")  # noqa: E731
hp = lambda i: row(i)["hp"]  # noqa: E731
live = lambda c=gm: c.get("/live").get_json()  # noqa: E731
undo = lambda: gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})  # noqa: E731
act = lambda i, op, **kw: post(f"/campaign/{cid}/boss/act", cb=i, op=op, **kw)  # noqa: E731


def hit(i, n, **kw):
    return gm.post(f"/campaign/{cid}/action", data=dict({"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "other", "desc": "Удар", "econ": "free", "effect": "damage",
                                                       "amount": str(n), "dtype": "рубящий", "target": [f"en:{i}"]}, **kw))


def typed(i, text, action="save"):
    return gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": action, f"hp_{i}": text, f"hpmax_{i}": str(row(i)["hp_max"]), f"ini_{i}": ""})


def everything(c):
    """Всё, что уходит этому человеку: страницы, опрос, фрагменты — раскодированным текстом."""
    out = []
    for u in (PARTY, f"/campaign/{cid}/combat", "/live", "/tv/state", "/tv/frame", f"/campaign/{cid}/log"):
        r = c.get(u)
        t = r.get_data(as_text=True)
        out.append(json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else t)
    return "\n".join(out)


# ---------------- подготовка ----------------
THREE = [ph(66, "Барон-зверь", ac="+2", say="Вы сами этого хотели", conds=1, conc=1, hue="blood", res="огонь", actions="Когти: +8 к попаданию, досягаемость 5 фт., 13 (2к8+4) рубящего урона."),
         ph(33, "Пепел", ac="20", hp="pool", hpn=60, speed="+20", imm="огонь")]
ok(gm.get(f"/campaign/{cid}/boss").status_code == 200 and gm.get(f"/campaign/{cid}/boss/plan").status_code == 200, "страницы заготовок открываются")
ok(all(pl.get(f"/campaign/{cid}/boss{u}").status_code in (302, 403) for u in ("", "/plan")) and post(f"/campaign/{cid}/boss/act", pl, op="go")[0] in (302, 403), "игроку закрыты")
for bad, why in (([], "без смен"), ([ph("", "x")], "без порога"), ([ph(50, hp="heal")], "лечение без числа"), ([ph(0, when="zero")], "на нуле без хитов"), ([ph(50, ac="крепкий")], "КД не числом")):
    ok(post(f"/campaign/{cid}/boss/plan", boss=json.dumps({"title": "Т", "phases": bad}))[0] == 400, f"заготовка не сохраняется: {why}")
ok(post(f"/campaign/{cid}/boss/plan", boss=json.dumps({"phases": THREE}))[0] == 400, "без названия и существа — нельзя")
three = plan("Барон", THREE)
ok(isinstance(three, int) and gm.get(f"/campaign/{cid}/boss/plan/{three}").status_code == 200 and "Барон" in gm.get(f"/campaign/{cid}/boss").get_data(as_text=True), "заготовка сохранена и видна в списке")

# ---------------- без фаз бой прежний ----------------
(a,) = fight(foe())
hit(a, 60)
ok(hp(a) == 40 and row(a)["boss"] == "" and not live()["boss"], "враг без фаз: урон проходит целиком")
hit(a, 60)
ok(hp(a) == 0 and row(a)["defeated"], "и умирает, как раньше")

# ---------------- обычная атака ----------------
(b,) = fight(foe(enemy_boss=str(three)))
ok(len(boss(b)["phases"]) == 2 and "Фазы босса" in q("SELECT group_concat(text) t FROM log_entries WHERE gm_only = 1")[0]["t"], "фазы подключены из окна «+ Враги»")
t0 = everything(pl)
ok(not [w for w in SECRET if w in t0], "до порога игрок о фазах не знает: " + ", ".join(w for w in SECRET if w in t0))
tv0 = gm.get("/tv/state").get_json()
ok(tv0["boss"] == [] and tv0["stage"] is None and not [w for w in ("Зверь", "Пепел", "Барон-зверь") if w in gm.get("/tv/frame").get_data(as_text=True)], "телевизор тоже молчит")
hit(b, 20)
ok(hp(b) == 80 and not live()["boss"], "до порога урон обычный")
hit(b, 30)
card = live()["boss"]
ok(hp(b) == 66 and len(card) == 1 and card[0]["over"] == 16 and card[0]["to"] == "Барон-зверь", f"порог 66 %: враг держится, лишний урон {card and card[0]['over']}")
t1 = everything(pl)
ok(not [w for w in SECRET if w in t1] and "boss" not in live(pl), "на пороге игрок по-прежнему ничего не видит: " + ", ".join(w for w in SECRET if w in t1))
ok(gm.get("/tv/state").get_json()["stage"] is None and "Порог" in gm.get(PARTY).get_data(as_text=True), "сцены ещё нет; у Мастера пометка в строке")
hit(b, 5)
ok(hp(b) == 66 and live()["boss"][0]["wait"] == 5, "удар, пока Мастер решает, ждёт вместе с ним")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"fx:{b}", "cond": ["prone"], "exhaustion": "0", "conc_spell": "Полёт"})
s, j = act(b, "go")
r = row(b)
ok(s == 200 and r["name"] == "Барон-зверь" and r["ac"] is None and hp(b) == 61, f"сцена пущена: имя новое, лишний урон сгорел, ждавшие 5 дошли ({hp(b)})")
st = json.loads(r["state"])
ok(not st["conditions"] and not st["conc"], "состояния сняты, концентрация оборвана")
ok(r["monster"] == f"ph:{b}:1" and "Когти" in gm.get(f"/bestiary/m/ph:{b}:1?frag=1").get_data(as_text=True), "статблок собран, новая атака в нём")
ok("Когти" in gm.get(f"/campaign/{cid}/action?actor=en:{b}").get_data(as_text=True), "и в окне «Действие»")
ok(pl.get(f"/bestiary/m/ph:{b}:1?frag=1").status_code == 403 and "Когти" not in pl.get(f"/bestiary/m/ph:{b}:1").get_data(as_text=True), "игроку статблок закрыт")
tv = gm.get("/tv/state").get_json()
sc = tv["stage"]
ok(sc["kind"] == "phase" and sc["data"]["name"] == "Барон-зверь" and sc["data"]["was"]["name"] == "Барон" and sc["data"]["title"] == "Вы сами этого хотели" and sc["data"]["hue"] == "blood", "на телевизоре сцена смены")
ok(not {"cb", "n", "num", "hp", "phases"} & set(sc["data"]), "в данных сцены нет ни номера фазы, ни хитов")
one = tv["boss"][0]
ok(one["name"] == "Барон-зверь" and one["pct"] % 5 == 0 and one["past"] == 1 and one["left"] == 0 and one["marks"] == [] and not {"hp", "max"} & set(one), f"полоса: доля без чисел, впереди ничего ({one['pct']} %)")
t2 = everything(pl)
ok("Барон-зверь" in t2 and "Пепел" not in t2 and "сгорел" not in t2, "игрок видит новое имя, следующей фазы — нет")
ok(q("SELECT 1 FROM log_entries WHERE gm_only = 0 AND text = 'Барон → Барон-зверь: «Вы сами этого хотели»'"), "в общей строке лога — имя и фраза")
ok(q("SELECT 1 FROM log_entries WHERE gm_only = 1 AND text LIKE '%Лишний урон 16 сгорел%'"), "в логе Мастера — что сгорело")

# ---------------- лечение, вписанное число, пул ----------------
typed(b, "+39")
ok(hp(b) == 100, "вылечен выше порога")
typed(b, "50")
ok(hp(b) == 50 and not live()["boss"], "сыгранный порог второй раз не держит (вписано число)")
typed(b, "-40")
ok(hp(b) == 33 and live()["boss"][0]["over"] == 23, "вписанный урон держит второй порог")
act(b, "go", scene="0", carry="1")
r = row(b)
ok(r["name"] == "Пепел" and r["hp_max"] == 60 and hp(b) == 37 and r["ac"] == 20, f"новый запас 60, перенесённые 23 дошли ({hp(b)}), КД 20")
ok(gm.get("/tv/state").get_json()["stage"]["data"]["name"] == "Барон-зверь", "«без сцены»: новой на телевизоре нет")
with A.app.test_request_context("/"):
    m = A.bestiary.get(r["monster"], A.get_db())
ok(m["imm"] == "огонь" and m["res"] == "огонь" and m["speed"] == "50 фт." and m["name"] == "Пепел" and m["ac"] == 20 and m["hp"] == 60, "изменения фаз складываются")
hit(b, 20, dtype="огонь")
ok(hp(b) == 37, "иммунитет новой фазы работает в расчёте урона")
n_was = len(q("SELECT 1 FROM combatants"))
hit(b, 50)
ok(hp(b) == 0 and row(b)["defeated"] and not live()["boss"] and gm.get("/tv/state").get_json()["boss"] == [], "последняя фаза: настоящая смерть, полосы больше нет")

# ---------------- отмена ----------------
undo()
ok(hp(b) == 37 and not row(b)["defeated"], "отменён последний удар")
undo()
undo()
r = row(b)
ok(r["name"] == "Барон-зверь" and r["hp_max"] == 100 and hp(b) == 33 and live()["boss"], "отменена смена: имя, максимум и порог на месте")
undo()
undo()
undo()
undo()
r = row(b)
ok(r["name"] == "Барон" and r["monster"] == "" and hp(b) == 66 and gm.get("/tv/state").get_json()["stage"] is None and gm.get("/tv/state").get_json()["boss"] == [], "отменена и первая: прежний облик, сцена с телевизора ушла")

# ---------------- один удар через два порога и добивающий ----------------
(b,) = fight(foe(enemy_boss=str(three)))
hit(b, 500)
ok(hp(b) == 66 and not row(b)["defeated"], "добивающий удар раньше порога: сначала фаза")
act(b, "go", carry="1")
ok(hp(b) == 33 and row(b)["name"] == "Барон-зверь" and live()["boss"][0]["to"] == "Пепел", "перенесённый урон доходит до второго порога и снова ждёт")
act(b, "go", carry="0")
ok(hp(b) == 60 and not live()["boss"], "вторая фаза с полным запасом, лишнее сгорело")
ok(act(b, "go")[0] == 409, "решать больше нечего")
(b,) = fight(foe(enemy_boss=str(three)))
hit(b, 40)
act(b, "skip")
ok(hp(b) == 60 and row(b)["name"] == "Барон" and not live()["boss"], "«Не менять»: урон применён, облик прежний")
hit(b, 40)
ok(hp(b) == 33 and live()["boss"][0]["to"] == "Пепел", "следующий порог в силе")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"defeat:{b}"})
ok(hp(b) == 0 and row(b)["defeated"] and not live()["boss"], "«повержен»: смерть настоящая, карточка ушла")

# ---------------- сразу, перенос по умолчанию, встаёт с нуля ----------------
auto = plan("Сам", [ph(50, "Второй", ac="17"), ph(25, "Третий"), ph(0, "Восставший", when="zero", hp="half", say="Ещё не всё")], auto=1, carry=1)
(b,) = fight(foe(enemy_boss=str(auto)))
hit(b, 60)
r = row(b)
ok(r["name"] == "Второй" and r["ac"] == 17 and hp(b) == 40 and not live()["boss"], "«Сразу»: фаза сменилась вместе с ударом, урон прошёл дальше")
hit(b, 1000)
ok(row(b)["name"] == "Восставший" and len(boss(b)["done"]) == 3 and hp(b) == 0 and row(b)["defeated"], "перенесённый удар прошёл обе оставшиеся фазы и добил: облики сменились по порядку")
(b,) = fight(foe(enemy_boss=str(plan("Нежить", [ph(0, "Восставший", when="zero", hp="half")]))))
typed(b, "0")
ok(hp(b) == 1 and not row(b)["defeated"], "ноль вписан: босс ещё стоит")
act(b, "go")
ok(hp(b) == 50 and row(b)["name"] == "Восставший", "встал с половиной")
typed(b, "0")
ok(hp(b) == 0 and row(b)["defeated"], "второй раз падает насовсем")
(b,) = fight(foe(enemy_boss=str(plan("Нежить 2", [ph(0, "Восставший", when="zero", hp="half")]))))
hit(b, 100)
act(b, "skip")
ok(hp(b) == 0 and row(b)["defeated"], "«Не менять» на нуле: враг пал")

# ---------------- мгновенная смерть и урон мимо расчёта ----------------
(b,) = fight(foe(enemy_boss=str(three)))
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    db = A.get_db()
    st, ctx, save, _ = A.combatant_subject(db.execute("SELECT * FROM combatants WHERE id = ?", (b,)).fetchone(), {}, {})
    dead = A.tracker.kill(st, ctx, "«Слово силы: смерть»", [])
    save()
    db.commit()
ok(dead is False and hp(b) == 66 and boss(b)["pend"], "«Слово силы: смерть» на пороге меняет фазу")
(b,) = fight(foe(enemy_boss=str(three)))
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    db = A.get_db()
    st, ctx, save, _ = A.combatant_subject(db.execute("SELECT * FROM combatants WHERE id = ?", (b,)).fetchone(), {}, {})
    st["hp"] = 10
    save()
    db.commit()
ok(hp(b) == 66 and boss(b)["pend"]["over"] == 56, "хиты вписаны прямо в состояние — порог всё равно держит")

# ---------------- область ----------------
(b, g) = fight(foe(enemy_boss=str(three)), foe("Слуга", 100, enemy_boss="0"))
hit(b, 50, target=[f"en:{b}", f"en:{g}"], dtype="огонь", gs_on="1", gs_ab="dex", gs_dc="15", gs_half="1")
gid = q("SELECT MAX(id) i FROM group_saves")[0]["i"]
post(f"/gsave/{gid}/gm", action="all_fail")
post(f"/gsave/{gid}/gm", action="apply")
ok(hp(b) == 66 and hp(g) == 50 and live()["boss"][0]["cb"] == b, "урон по области: босс на пороге, слуга получил всё")

# ---------------- фазы для стоящего врага и кнопка ----------------
(b,) = fight(foe())
U = f"/campaign/{cid}/boss/foe/{b}"
ok(gm.get(U).status_code == 200, "форма для врага, который уже стоит")
s, j = post(U, boss=json.dumps({"phases": [ph(0, "По кнопке", when="hand", hp="full"), ph(50, "Половина", form="srd:wolf", hp="pool", hpn="")], "bar": "start", "ahead": 1}))
ok(s == 200 and boss(b)["phases"][1]["hpn"] == 11, "сохранено; запас из статблока волка")
z = gm.get("/tv/state").get_json()["boss"][0]
ok(z["pct"] == 100 and z["marks"] == [50] and z["left"] == 1, "полоса с начала боя с делением впереди — если Мастер разрешил")
hit(b, 7)
TV = lambda: gm.get("/tv/state").get_json()["boss"]  # noqa: E731
ok(TV()[0]["pct"] == 95, "93 хита из 100: шаг 5 показывает 95")
for step, pct, mark in ((10, 100, 50), (15, 100, 60)):
    s, j = act(b, "bar", step=step)
    ok(s == 200 and TV()[0]["pct"] == pct and TV()[0]["marks"] == [mark], f"шаг {step}: полоса {pct}, деление {mark}")
ok(act(b, "bar", step=7)[0] == 409 and act(b, "bar", step="")[0] == 409, "другого шага нет")
ok(post(f"/campaign/{cid}/boss/act", c=pl, cb=b, op="bar", step=5)[0] in (302, 403) and boss(b)["step"] == 15, "игрок полосу не меняет")
hit(b, 3)
ok(TV()[0]["pct"] == 90, "90 хитов при шаге 15 — ровно 90")
act(b, "bar", step=0)
ok(TV() == [] and boss(b)["step"] == 15, "полоса скрыта, шаг запомнен")
undo()
ok(hp(b) == 93 and TV() == [], "«Отменить» возвращает хиты, но скрытую полосу не открывает")
hit(b, 3)
act(b, "bar", step=5)
ok(TV()[0]["pct"] == 90, "полоса снова видна")
act(b, "next")
ok(row(b)["name"] == "По кнопке" and hp(b) == 100, "следующая фаза по кнопке, хиты полные")
hit(b, 90)
act(b, "go")
r = row(b)
ok(r["name"] == "Половина" and r["hp_max"] == 11 and hp(b) == 11 and r["ac"] == 13, "другой статблок: хиты и КД волка")
s, j = post(U, boss=json.dumps({"phases": [dict(p) for p in boss(b)["phases"]] + [ph(50, "Ещё")]}))
ok(s == 200 and [p["name"] for p in boss(b)["phases"]] == ["По кнопке", "Половина", "Ещё"] and len(boss(b)["done"]) == 2, "добавить фазу на ходу: сыгранные не трогаются")
post(U, op="off")
ok(row(b)["name"] == "Половина" and len(boss(b)["phases"]) == 2, "«Убрать фазы»: облик остаётся, порогов больше нет")

# ---------------- существо бестиария: сама подключается, логово, опыт ----------------
lich = plan("Лич", [ph(50, "Архилич", ac="+2", legend=1, legendary="Взгляд (стоит 2 действия): страх.", traits="- Легендарное сопротивление")], ref="srd:lich")
(b,) = fight({"enemy_pick": "Лич", "enemy_count": "1", "hp_mode": "std", "enemy_ref": "srd:lich"})
ok(boss(b).get("plan") == lich, "заготовка подключилась к существу сама")
x("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps({"la_used": 3, "lr_used": 2}), b))
ac0, top = row(b)["ac"], row(b)["hp_max"]
hit(b, top - 10, dtype="силовое поле")
act(b, "go")
r = row(b)
ok(r["ac"] == ac0 + 2 and json.loads(r["extra"])["la_used"] == 0, "КД +2, легендарные действия вернулись")
page = gm.get(f"/bestiary/m/{r['monster']}?frag=1").get_data(as_text=True)
ok("Взгляд" in page and "Легендарное сопротивление" not in page and gm.get(f"/bestiary/m/{r['monster']}").status_code == 302, "строка добавлена, лишняя убрана; отдельная страница ведёт к фазам")
with A.app.test_request_context("/"):
    ok(A.bestiary.get(r["monster"], A.get_db())["xp"] == A.bestiary.get("srd:lich", A.get_db())["xp"], "опыт — за существо, один раз")
two = fight({"enemy_pick": "Лич", "enemy_count": "2", "hp_mode": "std", "enemy_ref": "srd:lich"})
ok(not any(row(i)["boss"] for i in two), "двум одинаковым сама не подключается")

# ---------------- поле: урон с фишек, спрятанный босс ----------------
post(f"/campaign/{cid}/combat", action="end")
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)
(h,) = add(gm, mid, [["pc", torin]], 175, 175)
(t,) = add(gm, mid, [["mon", "srd:lich"]], 595, 175)
P(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h, t]))
b = q("SELECT id FROM combatants WHERE kind = 'enemy'")[0]["id"]
ok(boss(b).get("plan") == lich, "существо с поля вступило в бой вместе с фазами")
P(gm, f"/map/{mid}/token", action="harm", ids=json.dumps([t]), n="90", half="[]")
ok(live()["boss"] and hp(b) == row(b)["hp_max"] // 2, "урон с поля держит порог")
seen = json.dumps(pl.get(f"/map/{mid}/state").get_json(), ensure_ascii=False)
ok("Архилич" not in seen and "ph:" not in seen, "в данных поля у игрока фаз нет")
P(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([t]), hidden="1")
act(b, "go")
ok(gm.get("/tv/state").get_json()["stage"] is None and gm.get("/tv/state").get_json()["boss"] == [] and "Архилич" not in everything(pl), "босс спрятан: ни сцены, ни полосы, ни строки игрокам")
P(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([t]), hidden="0")
g = tokens(gm, mid)[t]
ok(g["name"] == "Архилич" and g["letter"].startswith("А") and f"ph:{b}:1" in g["links"]["statblock"] and "ph:" not in json.dumps(tokens(pl, mid)[t], ensure_ascii=False), "на фишке новое имя, статблок фазы — только у Мастера")

# ---------------- «Тихая сессия», заготовку убрать ----------------
(b,) = fight(foe(enemy_boss=str(three)))
post(f"/campaign/{cid}/calm", on="1")
if A.calm_on is not None:
    with A.app.test_request_context("/"):
        quiet = A.calm_on(cid)
    hit(b, 50)
    act(b, "go")
    ok(not quiet or gm.get("/tv/state").get_json()["stage"] is None, "«Тихая сессия»: без сцены, числа сменились")
    ok(quiet and row(b)["name"] == "Барон-зверь", "тишина включена")
ok(post(f"/campaign/{cid}/boss/plan/{three}", op="delete")[0] == 200 and not q("SELECT 1 FROM boss_plans WHERE id = ?", (three,)) and boss(b)["phases"], "заготовка удалена, стоящий босс цел")
s, j = post(f"/campaign/{cid}/boss/preview", boss=json.dumps({"who": "Барон", "phases": THREE}), n="1")
ok(s == 200 and j["data"]["was"]["name"] == "Барон-зверь" and j["data"]["name"] == "Пепел", "окошко сцены: из полей формы")
mark = A.boss_phases.mark_at
ok((mark({"when": "pct", "at": 66}, None), mark({"when": "hp", "at": 40}, 144), mark({"when": "hp", "at": 40}, None), mark({"when": "zero", "at": 0}, 144)) == (66, 28, 0, 0), "метки порогов на полосе заготовки")
print("ALL OK")
