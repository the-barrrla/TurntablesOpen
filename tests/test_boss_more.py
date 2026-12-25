"""«Фазы босса», вторая часть (turntables/boss_more.py): картинка в сцене, подмога, смена по раунду и гибели союзника, фазы в итогах боя."""
import io

from PIL import Image

from vtt_util import *
import seed

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
FETCH = {"X-Requested-With": "fetch"}
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})


def post(url, c=gm, **d):
    r = c.post(url, data=dict(d, csrf_token=c.t), headers=FETCH)
    return r.status_code, (r.get_json(silent=True) or {})


def ph(at, name="", when="pct", **kw):
    return dict({"when": when, "at": at, "name": name, "hp": "keep"}, **kw)


def plan(title, phases, **kw):
    s, j = post(f"/campaign/{cid}/boss/plan", boss=json.dumps(dict({"title": title, "phases": phases}, **kw)))
    return j if s != 200 else q("SELECT MAX(id) i FROM boss_plans")[0]["i"]


def foe(name="Барон", hp=100, n=1, **kw):
    return dict({"enemy_pick": name, "enemy_count": str(n), "hp_mode": "custom", "enemy_hp": str(hp)}, **kw)


def end():
    if q("SELECT 1 FROM combats"):
        post(f"/campaign/{cid}/combat", action="end")


def fight(*enemies):
    end()
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps(list(enemies))})
    gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, **{f"ini_{r['id']}": "10" for r in q("SELECT id FROM combatants")}})
    return [r["id"] for r in q("SELECT id FROM combatants WHERE kind = 'enemy' ORDER BY id")]


row = lambda i: q("SELECT * FROM combatants WHERE id = ?", (i,))[0]  # noqa: E731
boss = lambda i: json.loads(row(i)["boss"] or "{}")  # noqa: E731
names = lambda: [r["name"] for r in q("SELECT name FROM combatants WHERE kind = 'enemy' ORDER BY id")]  # noqa: E731
rnd = lambda: q("SELECT round FROM combats")[0]["round"]  # noqa: E731
undo = lambda: gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})  # noqa: E731
redo = lambda: gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})  # noqa: E731
act = lambda i, op, **kw: post(f"/campaign/{cid}/boss/act", cb=i, op=op, **kw)  # noqa: E731
card = lambda: gm.get("/live").get_json()["boss"]  # noqa: E731
stage = lambda c=gm: c.get("/tv/state").get_json()["stage"]  # noqa: E731


def hit(i, n, **kw):
    return gm.post(f"/campaign/{cid}/action", data=dict({"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "other", "desc": "Удар", "econ": "free", "effect": "damage",
                                                       "amount": str(n), "dtype": "рубящий", "target": [f"en:{i}"]}, **kw))


def to_round(n):
    for _ in range(60):
        if rnd() >= n:
            return
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


def seen(c):
    out = []
    for u in (f"/campaign/{cid}/party", f"/campaign/{cid}/combat", "/live", "/tv/state", "/tv/frame", f"/campaign/{cid}/log"):
        r = c.get(u)
        out.append(json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else r.get_data(as_text=True))
    return "\n".join(out)


# ---------------- раунд ----------------
for bad, why in (([ph("", when="round")], "без раунда"), ([ph(50, adds=[{"name": "Нет такого зверя", "n": 2}])], "подмоги нет в бестиарии"),
                 ([ph(50, adds=[{"ref": "srd:wolf", "name": "Волк", "n": 1}] * 5)], "видов подмоги больше четырёх")):
    ok(post(f"/campaign/{cid}/boss/plan", boss=json.dumps({"title": "Т", "phases": bad}))[0] == 400, f"заготовка не сохраняется: {why}")
late = plan("Поздний", [ph(3, "Барон в ярости", when="round")])
(b,) = fight(foe(enemy_boss=str(late)))
to_round(2)
ok(not card() and "раунд 3" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "второй раунд: тихо, в строке врага «раунд 3»")
hit(b, 60)
ok(row(b)["hp"] == 40 and not card(), "хиты этой смене не порог: урон проходит целиком")
t = seen(pl)
ok("в ярости" not in t and "раунд 3" not in t, "игрок о смене по раунду не знает")
to_round(3)
ok(card() and card()[0]["why"] == "раунд 3", f"третий раунд: карточка Мастеру ({card() and card()[0]['why']})")
ok("в ярости" not in seen(pl), "и по-прежнему не игроку")
undo()
ok(rnd() == 2 and not card(), "отмена хода вернула второй раунд и убрала карточку")
to_round(3)
ok(card(), "ход снова — карточка снова")
act(b, "go")
ok(row(b)["name"] == "Барон в ярости" and row(b)["hp"] == 40 and stage(), "смена пошла, хиты прежние, сцена на телевизоре")
hit(b, 40)
ok(row(b)["defeated"], "дальше умирает по-настоящему")

# ---------------- гибель союзника ----------------
wolf = plan("Мать-волчица", [ph(2, "Обезумевшая мать", when="fall", who="Волк")], auto=1)
m, w1, w2, g1 = fight(foe("Мать", 80, enemy_boss=str(wolf)), foe("Волк", 10, 2), foe("Гоблин", 5))
hit(g1, 5)
hit(w1, 10)
ok(row(m)["name"] == "Мать" and not card(), "гоблин и один волк из двух: рано")
hit(w2, 10)
ok(row(m)["name"] == "Обезумевшая мать" and stage(), "второй волк: смена сама, без карточки")
ok(row(m)["hp"] == 80, "хиты прежние")
undo()
ok(row(m)["name"] == "Мать" and not row(w2)["defeated"], "отмена удара по волку вернула и волка, и мать")
anyone = plan("Любой", [ph(1, "Мститель", when="fall")])
m, w1 = fight(foe("Вожак", 80, enemy_boss=str(anyone)), foe("Волк", 10))
hit(w1, 10)
ok(card() and card()[0]["why"] == "погиб: Волк", f"любой союзник: {card() and card()[0]['why']}")
act(m, "skip")
hit(m, 5)
ok(row(m)["name"] == "Вожак" and not card(), "«Не менять»: больше не спрашивает")

# ---------------- подмога ----------------
adds = plan("Зов", [ph(50, "Барон-волк", adds=[{"ref": "srd:wolf", "name": "Волк", "n": 2}, {"name": "Гоблин", "n": 1}])])
b, w = fight(foe(enemy_boss=str(adds)), foe("Волк", 10))
turn = q("SELECT turn FROM combats")[0]["turn"]
hit(b, 60)
ok(card()[0]["adds"] == "Волк ×2, Гоблин", f"карточка: кто войдёт — {card()[0]['adds']}")
ok("Гоблин" not in seen(pl), "игрок о подмоге до смены не знает")
act(b, "go")
ok(names() == ["Барон-волк", "Волк", "Волк 2", "Волк 3", "Гоблин"], f"подмога в бою, номера продолжаются: {names()}")
new = q("SELECT * FROM combatants WHERE name = 'Волк 2'")[0]
ok(new["initiative"] is None and new["hp"] == A.bestiary.get("srd:wolf", None)["hp"], "инициатива пустая — её бросает Мастер; хиты из бестиария")
ok(q("SELECT turn FROM combats")[0]["turn"] == turn, "ход никуда не сдвинулся")
undo()
ok(names() == ["Барон", "Волк"] and card(), "отмена убрала подмогу и вернула порог")
redo()
ok(names() == ["Барон-волк", "Волк", "Волк 2", "Волк 3", "Гоблин"], "повтор вернул")

# ---------------- подмога на поле ----------------
end()
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)
(h,), (t,) = add(gm, mid, [["pc", torin]], 175, 175), add(gm, mid, [["mon", "srd:wolf"]], 35, 35)
P(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h, t]))
b = q("SELECT id FROM combatants WHERE kind = 'enemy'")[0]["id"]
post(f"/campaign/{cid}/boss/foe/{b}", boss=json.dumps(dict(json.loads(q("SELECT data FROM boss_plans WHERE id = ?", (adds,))[0]["data"]), title="")))
if not row(b)["boss"]:
    x("UPDATE combatants SET boss = (SELECT data FROM boss_plans WHERE id = ?) WHERE id = ?", (adds, b))
P(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([t]), hidden="1")
before = set(tokens(gm, mid))
act(b, "next")
act(b, "go")
fresh = {k: v for k, v in tokens(gm, mid).items() if k not in before}
ok(len(fresh) == 3, f"у подмоги есть фишки: {len(fresh)}")
ok(all(v["hidden"] for v in fresh.values()) and not set(fresh) & set(tokens(pl, mid)), "босс спрятан — спрятаны и они")
spot = [(v["x"], v["y"]) for v in tokens(gm, mid).values()]
ok(len(set(spot)) == len(spot) and all(0 < a < 1400 and 0 < c < 980 for a, c in spot), "каждая на своей клетке и внутри поля, хотя босс в углу")
ok("В бой" not in pl.get(f"/campaign/{cid}/log").get_data(as_text=True) and "Барон-волк" not in seen(pl), "журнал игрока молчит")
undo()
ok(set(tokens(gm, mid)) == before, "отмена убрала и фишки")
redo()
ok(len(tokens(gm, mid)) == len(before) + 3, "повтор вернул фишки")

# ---------------- картинка ----------------
def png(color, mode="RGB"):
    f = io.BytesIO()
    Image.new(mode, (300, 400), color).save(f, "PNG")
    f.seek(0)
    return f


def up(name="a.png"):
    r = gm.post(f"/campaign/{cid}/boss/pic", data={"csrf_token": gm.t, "file": (png((120, 20, 20)), name)}, headers=FETCH, content_type="multipart/form-data")
    return r.status_code, r.get_json(silent=True) or {}


s, j = up()
own = j.get("b", "")
ok(s == 200 and own.startswith("b") and len(own) == 11, f"своя картинка загружена: {j}")
r = gm.get(f"/boss/pic/{own}.f.webp")
ok(r.status_code == 200 and r.mimetype == "image/webp", "Мастеру видна")
r.close()
ok(pl.get(f"/boss/pic/{own}.f.webp").status_code == 404 and pl.post(f"/campaign/{cid}/boss/pic", data={"csrf_token": pl.t}).status_code in (302, 403), "игроку нет: ни посмотреть, ни загрузить")
ok(post(f"/campaign/{cid}/boss/pic")[0] == 400 and gm.get("/boss/pic/..%2Fdnd.db").status_code == 404, "пустая форма и чужой путь отвергнуты")
main = "m0123456789"
for suf in ("f", "v", "s"):
    Image.new("RGB", (300, 400), (20, 60, 120)).save(os.path.join(A.media_dir, f"{main}.{suf}.webp"))
x("INSERT INTO media (target, base, caption, pos, visible, on_field, created_at) VALUES ('bestiary:srd:wolf', ?, 'Седой', 1, 0, 0, '2026-12-25')", (main,))
ok(gm.get(f"/campaign/{cid}/boss/pic?ref=srd:wolf").get_json()["pics"] == [{"b": main, "n": "Седой"}], "фото существа в списке формы")


def looks(phases, **kw):
    """Картинки в сценах: по фазе за раз, как их видит телевизор."""
    p = plan("Вид", phases, **kw)
    (i,) = fight({"enemy_ref": "srd:wolf", "enemy_pick": "Волк", "enemy_count": "1", "hp_mode": "custom", "enemy_hp": "100", "enemy_boss": str(p)})
    out = []
    for _ in phases:
        act(i, "next")
        act(i, "go")
        d = (stage() or {}).get("data") or {}
        out.append((os.path.basename(d.get("pic") or "")[:11], os.path.basename((d.get("was") or {}).get("pic") or "")[:11]))
    return out


got = looks([ph(80, "А"), ph(60, "Б", pic=own), ph(40, "В", pic="no")])
ok(got == [(main, main), (own, main), ("", own)], f"фото существа → своя → силуэт: {got}")
ok(pl.get(f"/boss/pic/{main}.f.webp").status_code == 404, "картинка, которой на экране нет, игроку закрыта")
r = pl.get(f"/boss/pic/{own}.f.webp")
ok(r.status_code == 200, "а та, что на телевизоре, открыта")
r.close()
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvshow", "password": "secret12"})
r = tv.get(f"/boss/pic/{own}.f.webp")
ok(r.status_code == 200 and tv.get(f"/boss/pic/{main}.f.webp").status_code == 404, "телевизору — тоже только она")
r.close()
ok(looks([ph(80, "А")], pics=0) == [("", "")], "фото существа выключены — силуэт")
ok(looks([ph(80, "А", look="0.0")]) == [("", main)], "выбран силуэт — фото уступает ему")
s, j = post(f"/campaign/{cid}/boss/plan", boss=json.dumps({"title": "Т", "phases": [ph(50, "А", pic="../../x")]}))
ok(s == 200 and json.loads(q("SELECT data FROM boss_plans ORDER BY id DESC LIMIT 1")[0]["data"])["phases"][0]["pic"] == "", "чужая строка вместо картинки не сохраняется")

# ---------------- итоги боя ----------------
two = plan("Итоги", [ph(50, "Барон-зверь"), ph(4, "Пепел", when="round")])
(b,) = fight(foe(enemy_boss=str(two)))
to_round(2)
hit(b, 60, crit="1", desc="Секира")
act(b, "go")
to_round(4)
act(b, "go")
hit(b, 50)
end()
rep = q("SELECT * FROM combat_reports ORDER BY id DESC LIMIT 1")[0]
p = next(p for p in json.loads(rep["parts"]) if p.get("phases"))["phases"]
ok([(s["r"], s["to"]) for s in p["steps"]] == [(2, "Барон-зверь"), (4, "Пепел")] and p["end"] == 4, f"в записи боя раунды смен и гибели: {p}")
ok(p["steps"][0]["by"]["a"] == "Торин" and p["steps"][0]["by"]["c"], f"кто пробил порог: {p['steps'][0]['by']}")
g_, p_ = gm.get(f"/combat-report/{rep['id']}").get_data(as_text=True), pl.get(f"/combat-report/{rep['id']}").get_data(as_text=True)
ok("Фазы: " in g_ and "Раунды 2–4" in g_ and "Порог 50 % пробит: Торин" in g_ and "Добит: Торин" in g_, "страница Мастера: раунды, удар, порог")
sec = p_[p_.index("cr-boss-line"):p_.index("cr-boss-rows")] + p_[p_.index("cr-boss-rows"):].split("</section>")[0]
ok("Барон-зверь" in sec and "50 %" not in sec and "Порог пробит: Торин" in sec and "урона" not in sec, "игроку — то же без порога и без чисел")
(b,) = fight(foe())
hit(b, 100)
end()
rep = q("SELECT id FROM combat_reports ORDER BY id DESC LIMIT 1")[0]
ok("cr-boss-line" not in gm.get(f"/combat-report/{rep['id']}").get_data(as_text=True), "без фаз — без раздела")
print("ALL OK")
