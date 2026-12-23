"""Анимации событий: сцены для всего стола в /live, снимки карточек для static/fx.js, лаборатория."""
import re
from common import *
import seed  # noqa: F401
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def fx(c):
    return [(e["kind"], e["data"]) for e in c.get("/live").get_json()["fx"]]


ok(fx(pl) == [], "пока ничего не случилось — сцен нет")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "3"})
ev = fx(pl)
ok(ev and ev[-1][0] == "session-start" and ev[-1][1]["number"] == 3, "начало сессии — сцена у игрока")
ok(fx(gm)[-1][0] == "session-start", "и у Мастера (его экран может стоять на телевизоре)")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "night": "fight", "hours": "0", "pc": [str(torin)]})
ok(fx(pl2)[-1][0] == "session-start", "стычка посреди долгого отдыха — без сцены: он ещё не кончился")
gm.post(f"/rest/{q('SELECT MAX(id) i FROM rests')[0]['i']}/close", data={"csrf_token": gm.t})
ok(fx(pl2)[-1][0] == "long-rest", "долгий отдых — у всех участников")
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "name": "Зелье лечения", "qty": "2"})
e = fx(pl)[-1]
ok(e[0] == "loot" and e[1]["sub"] == "«Зелье лечения» ×2" and e[1]["item"]["n"] == "Зелье лечения" and e[1]["item"]["q"] == 2, "новая добыча — с подписью и картой предмета")
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "coins", "c_gp": "-1"})
ok(fx(pl)[-1][0] == "loot" and fx(pl)[-1][1]["sub"].startswith("«"), "убрали деньги — новой сцены добычи нет")
keys = [e["key"] for e in pl.get("/live").get_json()["fx"]]
ok(len(keys) == len(set(keys)), "у каждого события свой ключ — устройство покажет его один раз")
x("UPDATE fx_events SET created_at = datetime('now', 'localtime', '-5 minutes')")
ok(fx(pl) == [], "старые события не показываются тем, кто открыл страницу позже")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
ok(fx(pl)[-1] == ("session-end", {"number": 3}), "конец сессии")
outsider = client("stranger")
ok(outsider.get("/live").get_json()["fx"] == [], "чужой кампании события не видны")

# снимок карточки для анимаций: хиты; макс; врем; состояния; концентрация; проверка; вдохн.; провалы; успехи; статус; уровень
def cards(c):
    h = c.get(f"/campaign/{cid}/party").get_data(as_text=True)
    return {n: (v.split(";"), bool(m)) for n, v, m in re.findall(r'data-fx-name="([^"]+)" data-fx="([^"]+)"( data-fx-mine)?', h)}


cs = cards(pl)
ok("Элара" in cs and not cs["Элара"][1], "карточка чужого героя — со снимком состояния, без пометки «мой»")
ok("Торин" in cs and cs["Торин"][1], "свой герой помечен — у владельца бывают эффекты на весь экран")
ok(len(cs["Торин"][0]) == 14 and cs["Торин"][0][13] == "" and cs["Торин"][0][9] == "alive" and cs["Торин"][0][10].isdigit(), "в снимке статус, уровень, истощение, бросок и (пока пустой) последний удар")
before = int(cards(pl2)["Торин"][0][0])
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "damage", "n": "3"}, headers={"X-Requested-With": "fetch"})
ok(int(cards(pl2)["Торин"][0][0]) == before - 3, "урон меняет снимок у других игроков — fx.js проиграет «Урон» (−3)")
ok(not cards(pl2)["Торин"][1], "у чужого игрока карточка Торина — не «моя»")
v = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(('data-fx-key="pc-%d"' % torin) in v and "data-fx-anchor" in v, "свой трекер на «Отряде» анимируется (эффект — у блока хитов)")

# спасбросок от смерти: итог броска попадает в снимок — у всех играет «20», «1», успех или провал
def track(op, **kw):
    gm.post(f"/character/{torin}/track", data=dict(csrf_token=gm.t, op=op, **kw), headers={"X-Requested-With": "fetch"})


track("set_hp", n="0")
track("death_roll", roll="20", bonus="0")
st = cards(pl2)["Торин"][0]
ok(st[0] == "1" and st[12] == "1.death.20.1", "натуральная 20 — встаёт с 1 хитом, в снимке «бросок от смерти: 20, успех»")
track("set_hp", n="0")
track("death_roll", roll="1", bonus="0")
st = cards(pl2)["Торин"][0]
ok(st[7] == "2" and st[12] == "2.death.1.0", "натуральная 1 — два провала, счётчик бросков вырос")
track("death_roll", roll="12", bonus="0")
track("death_roll", roll="15", bonus="0")
track("death_roll", roll="11", bonus="0")
h = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("1к4 часа" in h and "Стабилизирован" in h, "три успеха — подсказка «через 1к4 часа — 1 хит»")
track("heal", n="5")
track("exhaustion", value="5")
ok(cards(pl2)["Торин"][0][11] == "5", "истощение в снимке")

# журнал: новая запись — уведомление в углу у остальных и отметка для анимации появления
pl.post(f"/campaign/{cid}/journal/new", data={"csrf_token": pl.t, "title": "Найти барона", "kind": "quest"})
ok(any("Найти барона" in t["text"] for t in pl2.get("/live").get_json()["toasts"]), "другой игрок видит уведомление о новой записи")
ok(any("Найти барона" in t["text"] for t in gm.get("/live").get_json()["toasts"]), "и Мастер")
ok(not any("Найти барона" in t["text"] for t in pl.get("/live").get_json()["toasts"]), "автору уведомление не нужно")
ok('data-arrive="t' in pl2.get(f"/campaign/{cid}/journal").get_data(as_text=True), "записи журнала помечены для анимации появления")

# чем нанесён удар: вид, подтип и типы урона попадают в снимок; без типа — ничего не меняется
from turntables import fx_hits
ok(fx_hits.types_from_text("огонь, излучение") == ["fire", "radiant"] and fx_hits.types_from_text("рубящий") == ["slash"], "виды урона узнаются из текста")
ok(fx_hits.types_from_text("") == [] and fx_hits.types_from_text("что-то странное") == [], "незнакомый вид урона — без типа")
ok(fx_hits.resolve("src-weapon=7", "attack", "рубящий", {"7": "longsword"}) == ("w", "longsword", "slash"), "выбранное оружие — вид «оружие» и его id из справочника")
ok(fx_hits.resolve("src-weapon=8", "attack", "рубящий", {"8": ""}) == ("w", "slash", "slash"), "своё оружие — подтип по виду урона")
ok(fx_hits.resolve("src-monster=2", "attack", "колющий", {}, (), ["Когти", "Укус"]) == ("n", "bite", "pierce"), "действие существа — подтип по названию («Укус»)")
ok(fx_hits.resolve("", "attack", "", {}, (), (), "Пинок ногой") == ("w", "kick", "bludg"), "рукопашный приём узнаётся по описанию")
ok(fx_hits.resolve("src-weapon=9", "attack", "", {"9": "unarmed"}) == ("w", "unarmed", ""), "безоружный удар из листа героя")
ok(fx_hits.resolve("src-weapon=3", "attack", "колющий", {"3": "dagger"}, thrown=True) == ("w", "dagger-thrown", "pierce"), "метнул кинжал — летящий снаряд")
ok(fx_hits.resolve("src-weapon=3", "attack", "колющий", {"3": "dagger"}) == ("w", "dagger", "pierce"), "тот же кинжал в ближнем бою — удар вблизи")
ok(fx_hits.resolve("src-weapon=4", "attack", "колющий", {"4": "longsword"}, thrown=True)[1] == "longsword", "метнуть можно не всё: длинный меч остаётся ударом вблизи")
ok(fx_hits.resolve("src-feature=Божественная кара", "feature", "") == ("f", "divine-smite", "radiant"), "умение «Божественная кара» — излучение по умолчанию")
ok(fx_hits.resolve("src-feature=Скрытая атака", "feature", "колющий") == ("f", "sneak-attack", "pierce"), "умение «Скрытая атака»")
ok(fx_hits.resolve("src-weapon=5", "attack", "огонь", {"5": "breath"}) == ("w", "breath", "fire"), "оружие дыхания дракона — свой подтип и тип урона")
ok(fx_hits.resolve("src-feature=Ярость", "feature", "") == ("", "", ""), "умение без ролика и без вида урона — не помечается")
ok(fx_hits.resolve("src-melee=kick", "attack", "") == ("w", "kick", "bludg") and fx_hits.resolve("src-melee=grapple", "attack", "")[1] == "grapple", "рукопашный приём из формы действия")
ok(fx_hits.resolve("src-env=fall", "other", "") == ("e", "fall", "bludg"), "окружение «Падение» — дробящий по умолчанию")
ok(fx_hits.resolve("src-env=drowning", "other", "") == ("e", "drowning", ""), "утопление — без типа, но ролик есть")
ok(fx_hits.resolve("src-env=lava", "other", "холод") == ("e", "lava", "cold"), "вид урона из формы важнее умолчания")
ok(fx_hits.simple("fire") == ("m", "fire", "fire") and fx_hits.simple("slash") == ("w", "slash", "slash") and fx_hits.simple("trap-boulder")[0] == "e" and fx_hits.simple("мусор") == ("", "", ""), "простая форма урона: тип, оружие, окружение, мусор")
ok(fx_hits.resolve("src-item=5", "item", "огонь", items={"5": "alchemists-fire"}) == ("i", "alchemists-fire", "fire"), "метаемый предмет — по справочнику")
ok(fx_hits.resolve("src-spell=fireball", "spell", "огонь", (), {"fireball"}) == ("s", "fireball", "fire"), "заклинание — его id и тип урона")
ok(fx_hits.resolve("", "spell", "огонь") == ("m", "fire", "fire"), "своё заклинание без выбора — магия по типу")
ok(fx_hits.resolve("", "attack", "") == ("", "", ""), "без типа и источника удар не помечается — останутся когти")
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
def strike(**kw):
    gm.post(f"/campaign/{cid}/action", data=dict(csrf_token=gm.t, actor=f"pc:{elara}", effect="damage", econ="free",
                                                 target=f"pc:{torin}", amount="1", **kw))
strike(type="attack", desc="Удар", dtype="рубящий")
st = cards(pl2)["Торин"][0]
ok(st[13].endswith(".w.slash.slash.0.") and st[13].split(".")[0] == "1", "удар без оружия, но с типом: в снимке «оружие, рубящий», не крит")
strike(type="other", desc="Жар", dtype="огонь, излучение", crit="1")
st = cards(pl2)["Торин"][0]
ok(st[13].split(".")[0] == "2" and st[13].endswith(".e..fire+radiant.1."), "два типа и критический удар попадают в снимок, счётчик вырос")
strike(type="other", desc="Без типа")
ok(cards(pl2)["Торин"][0][13].split(".")[0] == "2", "урон без типа не меняет «последний удар»")
strike(type="other", desc="Мороз", dtype="холод")
ok(cards(pl2)["Торин"][0][13].split(".")[2:4] == ["", "cold"], "холод — тип в снимке")

strike(type="other", desc="Огонь по стойкому", dtype="огонь", hitmod="r")
ok(cards(pl2)["Торин"][0][13].endswith(".r"), "сопротивление цели попадает в снимок")
n_before = int(cards(pl2)["Торин"][0][13].split(".")[0])
hp_before = cards(pl2)["Торин"][0][0]
gm.post(f"/campaign/{cid}/action", data=dict(csrf_token=gm.t, actor=f"pc:{elara}", effect="damage", econ="free", target=f"pc:{torin}",
                                             amount="0", type="other", desc="Огонь по неуязвимому", dtype="огонь", hitmod="i"))
st = cards(pl2)["Торин"][0]
ok(st[0] == hp_before and int(st[13].split(".")[0]) == n_before + 1 and st[13].endswith(".i"), "иммунитет: хитов не убыло, но удар помечен — fx.js сыграет «отражён»")
ok("static/fx-damage.js" in pl.get("/").get_data(as_text=True) or "fx-damage.js" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "сайт подключает ролики урона")

# простая форма урона на карточке героя: выбранный вид попадает в снимок; без выбора «последний удар» не меняется
n0 = int(cards(pl2)["Торин"][0][13].split(".")[0])
track("damage", n="1", dsrc="lava")
st = cards(pl2)["Торин"][0][13].split(".")
ok(int(st[0]) == n0 + 1 and st[1:4] == ["e", "lava", "fire"], "урон из простой формы с видом «лава» — окружение, огонь")
track("damage", n="1")
ok(int(cards(pl2)["Торин"][0][13].split(".")[0]) == n0 + 1, "урон без выбора вида не трогает последний удар")
strike(type="other", desc="Падение", src_sel="src-env=fall", dtype="")
st = cards(pl2)["Торин"][0][13].split(".")
ok(st[1:4] == ["e", "fall", "bludg"], "окружение из формы действия попадает в снимок")
ok("trk-dsrc" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "в форме урона на карточке есть выбор вида урона")
ok("src-env" in gm.get(f"/campaign/{cid}/action", query_string={"actor": f"pc:{elara}"}).get_data(as_text=True), "в форме действия есть выбор окружения")

# лаборатория — те же файлы, что у сайта
lab = pl.get("/lab/").get_data(as_text=True)
ok("/static/fx.js" in lab and "/static/fx.css" in lab and "/static/live.js" in lab, "лаборатория подключает сайтовые fx.js, fx.css и live.js")
ok(pl.get("/lab/lab.js").status_code == 200, "файлы лаборатории отдаются")
ok(A.app.test_client().get("/lab/").status_code == 302, "без входа — на страницу входа")
base = pl.get("/").get_data(as_text=True)
ok("fx.js" in base and "fx.css" in base, "сайт подключает библиотеку анимаций")
js = open(A.os.path.join(A.BASE_DIR, "static", "fx-scenes.js"), encoding="utf-8").read()
ok(all(f"N.{k} = {{" in js for k in ("death", "resurrect", "level")) and "N['journal-done'] = {" in js and "FX.SCENES['loot-one'] = {" in js, "сцены второй редакции описаны в fx-scenes.js")
# день гибели по календарю мира — для надписи на камне; календарь не задан — атрибута нет
party = f"/campaign/{cid}/party"
x("UPDATE campaigns SET world_time = NULL WHERE id = ?", (cid,))
x("UPDATE characters SET status = 'dead' WHERE id = ?", (torin,))
ok("data-fx-day" not in pl.get(party).get_data(as_text=True), "календаря нет — на камне просто «погиб»")
x("UPDATE campaigns SET world_time = 1000000 WHERE id = ?", (cid,))
with A.app.test_request_context():
    day = A.wcal.date_text(1000000, A.cal_cfg())
html = pl.get(party).get_data(as_text=True)
ok(day and f'data-fx-day="{day}"' in html and html.count("data-fx-day") < html.count("data-fx-key"), "погибший герой несёт день гибели, живые — нет")
x("UPDATE characters SET status = 'alive' WHERE id = ?", (torin,))
for page, html in (("сайт", base), ("ТВ", open(A.os.path.join(A.BASE_DIR, "templates", "tv.html"), encoding="utf-8").read())):
    ok(0 < html.find("fx-damage.js") < html.find("fx-cards.js") and "fx-cards.css" in html, page + " подключает новые эффекты карточки после роликов урона")
    ok(0 < html.find("fx-moments.js") < html.find("fx-scenes.js") < html.find("fx-picks.js") and "fx-scenes.css" in html, page + " подключает новые сцены")
# «уменьшить движение»: на строке, где уже играет финал добивания, карточка («Без сознания») не рисуется — только её звук
fxjs = open(A.os.path.join(A.BASE_DIR, "static", "fx.js"), encoding="utf-8").read().split("FX.card = function", 1)[1].split("function current", 1)[0]
ok(0 < fxjs.find("if (reduced() && FX.finish && el.dataset && el.dataset.fxFinal)") < fxjs.find("host.appendChild(layer)"), "без движения карточка не ложится на павшую строку")
# добивание стоит на своей строке, даже если страница выше выросла посреди сцены (упал ещё один враг, пришло обновление)
fin = open(A.os.path.join(A.BASE_DIR, "static", "fx-finish.js"), encoding="utf-8").read()
follow = fin.split("Ctx.prototype.follow = function", 1)[1].split("Ctx.prototype.makeProto", 1)[0]
ok("    this.follow(rect, pin);" in fin and "pageYOffset" in follow, "сцена добивания следует за строкой на любой странице, а не только в закреплённом блоке")
ok("shake === STILL" in follow and "data-fx-key" in follow, "тряска списка сцену не двигает, а заменённую обновлением строку она находит по метке")
print("ALL OK")
