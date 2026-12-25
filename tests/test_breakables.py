"""Разрушаемые предметы (turntables/breakables.py): числа по книге, слова о прочности, удар из окна «Действие», порог,
невосприимчивости, область, отмена и повтор, преграды поля, права, привязка к кампании, утечки, одновременные удары."""
import threading

from vtt_util import *
import seed  # noqa: F401
from turntables import breakables_data as D

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
tv = tv_client(gm)
URL, PARTY, ACT = f"/campaign/{cid}/breakable", f"/campaign/{cid}/party", f"/campaign/{cid}/action"


def weapon(hero, dtype="рубящий"):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
             (hero, json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": dtype, "props": ["versatile"], "versatile": "1к10"}, ensure_ascii=False), A.now()))


sword, sword2 = weapon(torin), weapon(elara)


def add_thing(**kw):
    j = J(gm, URL, action="add", **kw)
    assert j["ok"], j
    return q("SELECT MAX(id) AS id FROM breakables")[0]["id"]


def thing(i):
    r = q("SELECT * FROM breakables WHERE id = ?", (i,))
    return dict(r[0], d=json.loads(r[0]["data"])) if r else None


def logs(n=6):
    return q("SELECT id, text, gm_only, private_to FROM log_entries ORDER BY id DESC LIMIT ?", (n,))


def open_logs(n=6):
    return " | ".join(r["text"] for r in logs(n) if not r["gm_only"] and not r["private_to"])


def aim(c, key, hero=torin, src=None, **kw):
    d = {"csrf_token": c.t, "actor": f"pc:{hero}", "target": key, "src": f"src-weapon={src or sword}", "d1": "19", "d2": "19"}
    d.update(kw)
    return c.post(f"/campaign/{cid}/attack/roll", data=d).get_json()


def hit(c, key, n, hero=torin, src=None, dt="рубящий", atk=True, **kw):
    """Удар мечом из окна «Действие»: бросок по КД, потом урон."""
    d = {"csrf_token": c.t, "actor": f"pc:{hero}", "type": "attack", "src_sel": f"src-weapon={src or sword}", "desc": "Удар: Длинный меч",
         "effect": "damage", "amount": str(n), "dtype": dt, "target": key}
    if atk:
        j = aim(c, key, hero, src)
        assert j["ok"], j
        d["atk_id"] = str(j["id"])
    d.update(kw)
    return c.post(ACT, data=d)


undo = lambda: gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})  # noqa: E731
redo = lambda: gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})  # noqa: E731

print("книга")
ok([v[1] for v in D.MATERIALS.values()] == [11, 13, 15, 17, 19, 21, 23], "КД по материалу — Руководство Мастера, с. 246")
ok({k: (v[2], v[4]) for k, v in D.SIZES.items()} == {"tiny": (2, 5), "small": (3, 10), "medium": (4, 18), "large": (5, 27)}, "хиты по размеру — с. 247")
P_ = D.PRESET
ok((P_["rope"]["hp"], P_["rope"]["dc"], P_["chain"]["hp"], P_["chain"]["dc"], P_["net"]["ac"], P_["net"]["hp"]) == (2, 17, 10, 20, 10, 5), "верёвка, цепь, сеть — Книга игрока")
icons = open(os.path.join(A.app.static_folder, "icons.svg"), encoding="utf-8").read()
ok(all(f'id="{p["icon"]}"' in icons for p in D.PRESETS) and 'id="u-smash"' in icons, "значки готовых предметов есть")
ok([D.gender(n) for n in ("Дубовая дверь", "Дверь", "Сундук", "Окно", "Цепь", "Ворота", "Кандалы", "Старое зеркало")] == ["f", "f", "m", "n", "f", "p", "p", "n"],
   "род названия")
ok([D.stage(h, 27) for h in (27, 26, 1, 0)] == [0, 1, 2, 3], f"ступени: {[D.stage(h, 27) for h in (27, 26, 1, 0)]}")

ok([D.word(n, m, 0, 5) for n, m in (("Верёвка", "cloth"), ("Окно", "glass"), ("Статуя", "stone"), ("Дверь", "wood"), ("Ворота", "metal"))]
   == ["порвана", "разбито", "разрушена", "сломана", "сломаны"], "слово о сломанном — по материалу")

print("поставить")
oak = add_thing(preset="door_oak", seen="1")
t = thing(oak)
ok((t["name"], t["ac"], t["hp"], t["hp_max"], t["d"]["thr"]) == ("Дубовая дверь", 15, 27, 27, 5), f"дубовая дверь: {t}")
own = add_thing(name="  Витраж  храма ", mat="glass", size="small", tough="0", res="fire,cold", seen="1", icon="u-window")
t = thing(own)
ok((t["name"], t["ac"], t["hp"], t["d"]["res"]) == ("Витраж храма", 13, 3, ["fire", "cold"]), f"свой предмет: пустые числа — по книге: {t}")
ok(P(gm, URL, action="add", name="", mat="wood").status_code == 409, "без названия нельзя")
t = thing(add_thing(name="Мусор", mat="нет", size="нет", ac="999", hp="-5", thr="x", res="нет", icon="u-<b>"))
ok((t["ac"], t["hp"], t["d"].get("res"), t["d"].get("icon"), t["d"].get("thr")) == (40, 1, None, None, None), f"мусор в форме не проходит: {t}")
hidden = t["id"]                                               # без «Игроки видят»

print("кто что видит")
fr = lambda c: c.get("/tv/frame").get_json()["html"]  # noqa: E731
hp_, hg, ht = pl.get(PARTY).get_data(as_text=True), gm.get(PARTY).get_data(as_text=True), fr(tv)
ok("Дубовая дверь" in hp_ and "Мусор" not in hp_ and "Мусор" in hg, "спрятанный предмет — только у Мастера")
sec = lambda h: h[h.index('id="breakables"'):].split("</section>")[0]  # noqa: E731
ok("КД" not in sec(hp_) and "27" not in re.sub(r"<svg.*?</svg>", "", sec(hp_)).replace('ob:27', '') and "Порог" not in sec(hp_) and "data-bkb=" not in hp_, "у игрока нет чисел")
ok("цела" in sec(hp_) and "Ударить" in sec(hp_) and f"t=ob:{oak}" in sec(hp_).replace("%3A", ":"), "у игрока слово и кнопка «Ударить»")
ok("Порог <b>5</b>" in sec(hg), "у Мастера порог")
frame = ht + text_of(tv.get("/tv/state"))
ok("Дубовая дверь" in frame and "Мусор" not in frame, "телевизор: предмет виден, спрятанный нет")
strip = re.sub(r"<svg.*?</svg>", "", ht[ht.index("tv-bkb"):].split("</ul>")[0], flags=re.S)
ok("цела" in strip and "КД" not in strip and "27" not in strip, "на телевизоре без чисел")
ok("Мусор" not in fr(gm), "телевизор, открытый под входом Мастера, спрятанного не показывает")
page = pl.get(f"{ACT}?actor=pc:{torin}&t=ob:{oak}&ty=attack").get_data(as_text=True)
ok("Предметы" in page and "Дубовая дверь" in page and "Мусор" not in page, "окно «Действие»: предмет среди целей, спрятанного нет")
i = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=ob:{oak}&src=src-weapon={sword}").get_json()
ig = gm.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=ob:{oak}&src=src-weapon={sword}").get_json()
ok(i["ok"] and "ac" not in i and ig["ac"] == 15 and '"thr"' not in json.dumps(i), f"сведения о броске: КД только Мастеру: {i}")
i = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=ob:{hidden}&src=src-weapon={sword}")
ok("Мусор" not in text_of(i) and not (i.get_json() or {}).get("ok"), "спрятанный предмет целью не выбрать")

print("удар")
ok(aim(pl, f"ob:{oak}", d1="3")["hit"] is False, "по КД можно промахнуться")
hit(pl, f"ob:{oak}", 4)
ok(thing(oak)["hp"] == 27 and "Дубовая дверь: удар не оставил следа" in open_logs(3), f"меньше порога: {open_logs(3)}")
ok(any("порог 5 не пройден" in r["text"] and r["gm_only"] for r in logs(4)) and "порог" not in open_logs(6), "Мастеру сказано про порог, игрокам нет")
hit(pl, f"ob:{oak}", 5)
ok(thing(oak)["hp"] == 22 and "Дубовая дверь: попадание, трещит" in open_logs(4), f"равен порогу — проходит весь: {open_logs(4)}")
ok(any("осталось 22 из 27" in r["text"] and r["gm_only"] for r in logs(5)), "точный остаток — Мастеру")
ok(sum("ломают громко" in r["text"] and r["gm_only"] for r in logs(8)) == 1, "напоминание о шуме")
hit(pl, f"ob:{oak}", 6)
ok(thing(oak)["hp"] == 16 and sum("ломают громко" in r["text"] for r in logs(20)) == 1, "о шуме — один раз на предмет")
undo()
ok(thing(oak)["hp"] == 22, "отмена удара")
redo()
ok(thing(oak)["hp"] == 16, "повтор удара")
before = thing(oak)["hp"]
for dt in ("яд", "психический"):
    hit(pl, f"ob:{oak}", 12, dt=dt)
ok(thing(oak)["hp"] == before, "яд и психический урон не вредят")
rope = add_thing(preset="rope", seen="1")
hit(pl, f"ob:{own}", 5, dt="огонь", atk=False)
ok(thing(own)["hp"] == 1, f"сопротивление огню: 5 → 2: {thing(own)['hp']}")
hit(pl, f"ob:{own}", 5, dt="рубящий", gs_on="1", gs_ab="con", gs_dc="13", atk=False)
ok(thing(own)["hp"] == 1 and "не действует" in open_logs(3), "спасбросок Телосложения предмета не касается")
n0 = q("SELECT COUNT(*) AS n FROM fx_events WHERE kind = 'tv-smash'")[0]["n"]
hit(pl, f"ob:{rope}", 9)
t = thing(rope)
ev = q("SELECT data FROM fx_events WHERE kind = 'tv-smash' ORDER BY id DESC")
ok(t["hp"] == 0 and len(ev) == n0 + 1 and json.loads(ev[0]["data"]) == {"name": "Верёвка", "word": D.word("Верёвка", "cloth", 0, 2), "mat": "cloth", "icon": "u-swirl"}, f"сцена: {ev[:1]}")
ok("tv-smash" not in text_of(pl.get("/live")) and "tv-smash" in text_of(tv.get("/tv/state")), "сцена только на телевизоре")
ok(f'value="ob:{rope}"' not in pl.get(f"{ACT}?actor=pc:{torin}").get_data(as_text=True), "сломанный предмет целью не предлагается")
hit(pl, f"ob:{rope}", 9, atk=False)
ok(thing(rope)["hp"] == 0, "по сломанному бить нечего")
fx = q("SELECT COUNT(*) AS n FROM fx_events")[0]["n"]
J(gm, URL, action="smash", id=hidden)
ok(thing(hidden)["hp"] == 0 and q("SELECT COUNT(*) AS n FROM fx_events")[0]["n"] == fx and "Мусор" not in open_logs(8), "спрятанный сломан молча")

print("область")
hp0 = thing(oak)["hp"]
hit(pl, f"ob:{oak}", 20, atk=False, dt="огонь", type="other", src_sel="", gs_on="1", gs_ab="dex", gs_dc="15")
ok(thing(oak)["hp"] == hp0 and "область не задела" in open_logs(4), f"без разрешения Мастера область не задевает: {open_logs(4)}")
J(gm, URL, action="area", id=oak)
hit(pl, f"ob:{oak}", 8, atk=False, dt="огонь", type="other", src_sel="", gs_on="1", gs_ab="dex", gs_dc="15")
ok(thing(oak)["hp"] == hp0 - 8, "разрешил — задевает, спасбросок Ловкости провален")

print("Мастер")
r = J(gm, URL, action="hit", id=oak, n="3")
ok(r["ok"] and "меньше порога 5" in r["text"], f"порог с карточки: {r}")
r = J(gm, URL, action="hit", id=oak, n="6", dt="poison")
ok("не вредит" in r["text"], f"яд с карточки: {r}")
hp0 = thing(oak)["hp"]
J(gm, URL, action="hit", id=oak, n="6")
ok(thing(oak)["hp"] == hp0 - 6, "урон с карточки")
undo()
ok(thing(oak)["hp"] == hp0, "и его отмена")
J(gm, URL, action="open", id=oak)
h = sec(pl.get(PARTY).get_data(as_text=True))
ok("КД <b>15</b>" in h and "Порог <b>5</b>" in h and f"<b>{hp0}</b> из 27" in h, "числа открыты игрокам")
J(gm, URL, action="save", id=oak, name="Дубовая дверь", mat="wood", size="large", tough="1", ac="16", hp="30", left="12", thr="6", seen="1", imm="cold")
t = thing(oak)
ok((t["ac"], t["hp"], t["hp_max"], t["d"]["thr"], t["d"]["imm"], t["d"]["open"]) == (16, 12, 30, 6, ["cold"], 0), f"правка: {t}")
J(gm, URL, action="mend", id=oak)
ok(thing(oak)["hp"] == 30 and "Дубовая дверь: снова цела" in open_logs(3), "починка")
J(gm, URL, action="sweep")
ok(thing(rope) is None and thing(oak), "сломанные убраны")
undo()
ok(thing(rope) and thing(rope)["hp"] == 0, "отмена вернула")
J(gm, URL, action="del", id=own)
ok(thing(own) is None, "убрать")

print("права")
for c in (pl, tv):
    ok(P(c, URL, action="smash", id=oak).status_code == 403 and thing(oak)["hp"] == 30, "не Мастеру нельзя")
c2 = x("INSERT INTO campaigns (name, status, created_at) VALUES ('Другая', 'active', ?)", (A.now(),))
far = x("INSERT INTO breakables (campaign_id, name, ac, hp, hp_max, data) VALUES (?, 'Чужой алтарь', 10, 9, 9, '{\"seen\": 1}')", (c2,))
ok(P(gm, URL, action="smash", id=far).status_code == 409 and thing(far)["hp"] == 9, "предмет другой кампании через эту не сломать")
hit(pl, f"ob:{far}", 9, atk=False)
ok(thing(far)["hp"] == 9 and "Чужой алтарь" not in open_logs(4), "и из окна «Действие» тоже")
ok(hit(pl, f"ob:{oak}", 9, hero=elara, src=sword2, atk=False).status_code == 403 and thing(oak)["hp"] == 30, "за чужого героя ударить нельзя")

print("два удара сразу")
big = add_thing(name="Ворота", mat="wood", size="large", ac="5", hp="500", seen="1")
gate, codes = threading.Barrier(2), []


def rush(c, hero, src):
    for _ in range(4):
        gate.wait()
        codes.append(hit(c, f"ob:{big}", 7, hero=hero, src=src, atk=False).status_code)


ts = [threading.Thread(target=rush, args=a) for a in ((pl, torin, sword), (pl2, elara, sword2))]
[t_.start() for t_ in ts]
[t_.join() for t_ in ts]
ok(codes == [302] * 8 and thing(big)["hp"] == 500 - 56, f"восемь ударов по 7: {codes}, осталось {thing(big)['hp']}")

print("поле")
mid = new_field(gm, cid, "Гробница", w=2100, h=1400, name="Гробница 30x20.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
WALL, TOUGH = f"/map/{mid}/wall", f"/map/{mid}/tough"
(h1,) = add(gm, mid, [["pc", torin]], *C(4, 4))


def wall(kind, seg):
    j = J(gm, WALL, action="add", kind=kind, segs=json.dumps([seg]))
    assert j["ok"], j
    return q("SELECT MAX(id) AS id FROM vtt_walls")[0]["id"]


def row(i):
    r = q("SELECT * FROM vtt_walls WHERE id = ?", (i,))
    return r[0] if r else None


st = lambda c: state(c, mid).get_json()  # noqa: E731
door, secret, window, plain = wall("door", [420, 280, 420, 350]), wall("secret", [420, 700, 420, 770]), wall("window", [140, 280, 210, 280]), wall("wall", [700, 0, 700, 200])
ok(st(gm)["brks"] == [] and st(pl)["brks"] == [], "без чисел всё как раньше")
ok(P(pl, TOUGH, id=door, preset="door_oak").status_code == 403, "прочность задаёт Мастер")
for w_, p_ in ((door, "door_oak"), (secret, "door_iron"), (window, "window"), (plain, "wall_stone")):
    ok(J(gm, TOUGH, id=w_, preset=p_)["ok"], p_)
r = row(door)
ok((r["ac"], r["hp"], r["hp_max"]) == (15, 27, 27) and json.loads(r["tough"])["thr"] == 5, "дубовая дверь на поле")
ok({b["id"] for b in st(gm)["brks"]} == {door, secret, window, plain}, "Мастеру видны все")
sp, stv = st(pl), state(tv, mid).get_json() if state(tv, mid).status_code == 200 else {"brks": []}
ok({b["id"] for b in sp["brks"]} == {door}, f"игроку — только обычная дверь: {sp['brks']}")
leak = json.dumps(sp["brks"], ensure_ascii=False) + json.dumps(sp.get("doors"), ensure_ascii=False) + json.dumps(stv["brks"], ensure_ascii=False)
ok(not re.search(r'"(ac|hp|hp_max|thr|nums|tough|t)"', leak) and "walls" not in sp or not sp.get("walls"), f"чисел в состоянии игрока нет: {leak}")
ok(secret not in {b["id"] for b in stv["brks"]}, "тайной двери нет на телевизоре")
r = pl.get(f"{TOUGH}/{door}/strike").get_json()
ok(r["ok"] and f"actor=pc:{torin}" in r["url"].replace("%3A", ":") and f"wl:{door}" in r["url"].replace("%3A", ":"), f"«Ударить» на поле: {r}")
ok(pl.get(f"{TOUGH}/{secret}/strike").status_code == 409, "по незамеченной тайной двери не ударить, и сайт её не выдаёт")
ok(text_of(pl.get(f"{TOUGH}/{secret}/strike")) == text_of(pl.get(f"{TOUGH}/99999/strike")), "ответ как для несуществующей")
page = pl.get(f"{ACT}?actor=pc:{torin}").get_data(as_text=True)
ok("Дубовая дверь, 10 фт." in page or "Дубовая дверь, 5 фт." in page, "дверь в списке целей с расстоянием")
ok("Железная дверь" not in page and "Каменная стена" not in page, "тайная дверь и стена игроку не названы")
hit(pl, f"wl:{secret}", 30, atk=False)
ok(row(secret)["hp"] == 27 and "Железная дверь" not in open_logs(4), "удар по тайной двери не проходит")
hit(pl, f"wl:{door}", 4, atk=False)
ok(row(door)["hp"] == 27, "порог на поле")
hit(pl, f"wl:{door}", 10)
ok(row(door)["hp"] == 17 and next(b for b in st(pl)["brks"] if b["id"] == door)["stage"] == 1, "дверь задета, у игрока ступень 1")
hit(pl, f"wl:{door}", 17)
ok(row(door)["door"] == "broken" and row(door)["hp"] == 0, "дверь сломана, проход открыт")
ok(json.loads(q("SELECT data FROM fx_events WHERE kind = 'tv-smash' ORDER BY id DESC")[0]["data"])["name"] == "Дубовая дверь", "сцена о двери")
undo()
ok(row(door)["door"] != "broken" and row(door)["hp"] == 17, "«Отменить» в журнале ставит дверь на место")
redo()
ok(row(door)["door"] == "broken", "и «Повторить» снова ломает")
ok(J(gm, f"/map/{mid}/undo")["ok"] and row(door)["door"] != "broken" and row(door)["hp"] == 17, "стрелка «Отменить» на поле — тоже")
ok(J(gm, WALL, action="hit", id=window, dmg="3")["ok"] and row(window)["hp"] == 2, "«Ударить» с карточки преграды")
ok(J(gm, WALL, action="hit", id=window, dmg="9")["ok"] and row(window) is None, "окно разбито — преграды нет")
ok(J(gm, f"/map/{mid}/undo")["ok"] and row(window)["hp"] == 2, "отмена вернула окно")
r = P(gm, WALL, action="hit", id=plain, dmg="9")
ok("порога 10" in text_of(r) and row(plain)["hp"] == 27, f"порог с карточки: {text_of(r)[:200]}")
x("INSERT INTO vtt_noticed (map_id, kind, obj_id, character_id, ok, created_at) VALUES (?, 'wall', ?, ?, 1, ?)", (mid, secret, torin, A.now()))
ok(pl.get(f"{TOUGH}/{secret}/strike").status_code == 200, "замеченную своим героем тайную дверь бить можно")
hit(pl, f"wl:{secret}", 12, atk=False)
ok(row(secret)["hp"] == 15 and "Железная дверь" not in open_logs(6) and any("Железная дверь" in r["text"] and r["private_to"] for r in logs(6)), f"удар виден только этому игроку: {logs(4)}")
ok("Железная дверь" not in text_of(pl2.get("/live")) + pl2.get(PARTY).get_data(as_text=True) + text_of(tv.get("/tv/state")), "у другого игрока и на телевизоре её нет")
ok(J(gm, TOUGH, id=door, action="off")["ok"] and row(door)["hp_max"] is None and row(door)["tough"] is None, "прочность снята")
m2 = new_field(gm, cid, "Второе поле")
ok(P(gm, f"/map/{m2}/tough", id=window, preset="window").status_code == 409, "преграда другого поля — нет")
P(gm, f"/map/{mid}/edit", action="publish", on="0")
ok(pl.get(f"{TOUGH}/{secret}/strike").status_code in (403, 404), "скрытое поле закрыто")

print("ширма")
s = gm.get(PARTY).get_data(as_text=True)
ok("Предметы и преграды" in s and "Предметы и преграды" not in pl.get(PARTY).get_data(as_text=True), "раздел на ширме Мастера")
print("ALL OK")
