"""Яды: яд на клинке, спасбросок цели, иммунитет, отмена, укус существа, «можно добыть яд»."""
import json

from common import *
import seed  # noqa: F401

from turntables import poisons_data as P

# ---------- справочник и разбор строк бестиария ----------
ok(len(P.POISONS) == 15 and all(p["dc"] and p["kind"] in P.KIND_NAMES and P.brief(p) for p in P.POISONS), "15 ядов книги: у каждого способ, Сл и итог")
sp = P.parse_hit_save("Попадание: 4 (1к4 + 2) колющего урона, и цель должна совершить спасбросок Телосложения Сл 11, получая 10 (3к6) урона ядом "
                      "при провале, или половину этого урона при успехе.", "Укус")
ok(sp and sp["ab"] == "con" and sp["dc"] == 11 and sp["dice"] == "3к6" and sp["half"], f"строка укуса разобрана: {sp}")
ok(P.parse_hit_save("Попадание: 5 (1к6 + 2) рубящего урона.", "Сабля") is None, "удар без спасброска — ничего лишнего")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def item(name, kind, data, qty=1):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 1, ?, 0, ?)",
             (torin, name, kind, qty, json.dumps(data, ensure_ascii=False), A.now()))


rapier = item("Рапира", "weapon", {"equipped": True, "srd": "rapier", "damage": "1к8", "dtype": "колющий", "props": ["finesse"]})
club = item("Дубинка", "weapon", {"srd": "club", "damage": "1к4", "dtype": "дробящий", "props": ["light"]})
bow = item("Короткий лук", "weapon", {"equipped": True, "srd": "shortbow", "damage": "1к6", "dtype": "колющий", "props": ["ammunition", "two_handed"], "range": "80/320"})
arrows = item("Стрелы", "ammo", {}, 20)
venom = item("Змеиный яд", "consumable", {"psn": "serpent-venom"}, 3)
simple = item("Яд, простой", "consumable", {"srd": "poison-basic"}, 2)
data = lambda iid: json.loads(q("SELECT data FROM items WHERE id=?", (iid,))[0]["data"])
qty = lambda iid: q("SELECT qty FROM items WHERE id=?", (iid,))[0]["qty"]
post = lambda c, url, **kw: c.post(url, data=dict(kw, csrf_token=c.t), headers={"X-Requested-With": "fetch"})

# ---------- «Нанести» ----------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
j = pl.get(f"/item/{venom}/poison").get_json()
names = {t["id"]: t["name"] for t in j["targets"]}
ok(set(names) == {rapier, arrows} and names[arrows] == "Одна стрела", f"яд ложится на рапиру и стрелу, на дубинку и лук — нет: {names}")
ok("Три стрелы" in [t["name"] for t in pl.get(f"/item/{simple}/poison").get_json()["targets"]], "простого яда хватает на три стрелы")
ok(pl2.get(f"/item/{venom}/poison").status_code == 403, "чужой герой — нельзя")
ok(post(pl, f"/item/{venom}/poison", target=club).get_json()["error"], "на дробящее — отказ")
r = post(pl, f"/item/{venom}/poison", target=rapier).get_json()
ok(r["ok"] and qty(venom) == 2 and data(rapier)["poison"]["dc"] == 11, "яд на рапире, флакон потрачен")
row = q("SELECT * FROM log_entries ORDER BY id DESC")[0]
ok("яд на оружии" in row["text"] and row["private_to"] and "яд на оружии" not in pl2.get(f"/campaign/{cid}/log").get_data(as_text=True), "в логе — только хозяину и Мастеру")
sheet = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("psn-tag" in sheet and "змеиный яд" in sheet and "до первого попадания" in sheet.lower() and "стереть яд" in sheet, "метка на оружии в листе")
other = pl2.get(f"/character/{torin}")
ok(other.status_code in (302, 403) or "змеиный яд" not in other.get_data(as_text=True).lower(), "чужой игрок метку не видит")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok("poison" not in data(rapier) and qty(venom) == 3, "«Отменить» возвращает флакон и чистое оружие")
post(pl, f"/item/{venom}/poison", target=rapier)
post(pl, f"/item/{rapier}/poison/wipe")
ok("poison" not in data(rapier) and qty(venom) == 2, "«Стереть яд»: оружие чистое, флакон не вернулся")

# ---------- бой: удар отравленной рапирой ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Капитан бандитов", "enemy_count": "1", "hp_mode": "std"},
                                                                {"enemy_pick": "Скелет", "enemy_count": "1", "hp_mode": "std"},
                                                                {"enemy_pick": "Ядовитая змея", "enemy_count": "1", "hp_mode": "std"}])})
en = {r_["name"].rstrip(" 1"): r_["id"] for r_ in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
ok(len(en) == 3, f"враги в бою: {en}")
cap, skel, snake = en["Капитан бандитов"], en["Скелет"], en["Ядовитая змея"]
hp = lambda e: q("SELECT hp FROM combatants WHERE id=?", (e,))[0]["hp"]
post(pl, f"/item/{venom}/poison", target=rapier)
econ = json.loads(q("SELECT econ FROM combatants WHERE kind='pc'")[0]["econ"])
ok(econ.get("action"), "в бою нанести яд — действие")


def roll(target, src, c=pl, actor=None, d1="19", **kw):
    return c.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": c.t, "actor": actor or f"pc:{torin}", "target": target, "src": src, "d1": d1, "picked": "1"}, **kw)).get_json()


def act(j_, target, src, c=pl, actor=None, **kw):
    return c.post(f"/campaign/{cid}/action", data=dict({"csrf_token": c.t, "actor": actor or f"pc:{torin}", "type": "attack", "src_sel": src, "desc": "Удар", "econ": "",
                                                        "effect": "damage", "amount": "4", "dtype": "колющий", "atk_id": str(j_["id"])}, **kw))


src = f"src-weapon={rapier}"
info = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=en:{cap}&src={src}").get_json()
ok(info["poison"] == "Змеиный яд", "окно броска знает, что на клинке яд")
miss = roll(f"en:{cap}", src, d1="1")
ok(not miss["hit"] and not miss["addons"] and data(rapier).get("poison"), "промах яд не тратит")
hit = roll(f"en:{cap}", src, d1="20")
psn = next(a_ for a_ in hit["addons"] if a_["id"] == "poison")
ok(psn["on"] and psn["psn"] and psn["dice"] == "3к6", "попал: яд отмечен сразу, кости 3к6 и на крите не удвоены")
h0 = hp(cap)
act(hit, f"en:{cap}", src, addon="poison")
ok(hp(cap) == h0 and data(rapier).get("poison"), "яд отмечен, а выпавшее не вписано — действие не записано")
act(hit, f"en:{cap}", src, addon="poison", psn_n="11")
ok(hp(cap) == h0 - 4 and "poison" not in data(rapier), "урон клинка прошёл, яд с рапиры ушёл")
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("Змеиный яд" in line, f"в логе удара — что добавили: {line}")
lg, lp = gm.get("/live").get_json(), pl.get("/live").get_json()
pr = [p for p in lg["prompts"] if p["type"] == "poison"]
ok(len(pr) == 1 and pr[0]["dc"] == 11 and pr[0]["n"] == 11 and "11 урона" in pr[0]["text"] and "Успех: 5" in pr[0]["text"], f"Мастеру — окно спасброска: {pr}")
ok(not [p for p in lp["prompts"] if p["type"] == "poison"], "игроку спасбросок врага не показываем")
party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(f'data-prompt="psn{pr[0]["key"][6:]}"' in party, "в бою — строка «Внести бросок»")
ok(pl.post(pr[0]["url"], data={"csrf_token": pl.t, "result": "fail"}).status_code == 403, "игрок за врага не вписывает")
gm.post(pr[0]["url"], data={"csrf_token": gm.t, "result": "fail", "roll": "3", "total": "5"})
ok(hp(cap) == h0 - 15, "провал: 11 урона ядом")
line = q("SELECT text, gm_only FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]
ok(line["text"].startswith("Змеиный яд: Капитан бандитов") and "+11 урона ядом" in line["text"] and "(5)" not in line["text"] and not line["gm_only"], f"общий лог: {line['text']}")
note = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "affnote"]
ok(len(note) == 1 and note[0]["title"] == "Яд подействовал" and note[0]["lines"][0][1].startswith("Яд кончился"), f"игроку — карточка: {note}")
ok(pl2.post(note[0]["url"], data={"csrf_token": pl2.t}).status_code == 403, "чужую карточку не закрыть")
pl.post(note[0]["url"], data={"csrf_token": pl.t})
ok(not [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "affnote"], "«Хорошо» — карточка закрыта")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(hp(cap) == h0 - 4 and [p for p in gm.get("/live").get_json()["prompts"] if p["type"] == "poison"], "«Отменить»: урон яда снят, спасбросок снова ждёт")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(hp(cap) == h0 and data(rapier).get("poison") and not [p for p in gm.get("/live").get_json()["prompts"] if p["type"] == "poison"], "ещё раз: удар снят, яд снова на рапире")

# иммунитет: окна нет, яд потрачен, причина — Мастеру
hit = roll(f"en:{skel}", src)
s0 = hp(skel)
act(hit, f"en:{skel}", src, addon="poison", psn_n="9")
ok(hp(skel) == s0 - 4 and "poison" not in data(rapier) and not [p for p in gm.get("/live").get_json()["prompts"] if p["type"] == "poison"], "скелет: спасброска нет")
logs = " | ".join(r_["text"] for r_ in q("SELECT text FROM log_entries WHERE gm_only=0 ORDER BY id DESC LIMIT 2"))
ok("яд не подействовал" in logs and "иммунитет" not in logs, f"всем — «яд не подействовал», без причины: {logs}")
ok(any("иммунитет" in r_["text"] for r_ in q("SELECT text FROM log_entries WHERE gm_only=1 ORDER BY id DESC LIMIT 3")), "причина — Мастеру")

# стрелы: одна доза — одна стрела; «Отменить» возвращает и стрелу
post(pl, f"/item/{venom}/poison", target=arrows)
ok(data(arrows)["poison"]["n"] == 1 and qty(venom) == 0, "одна стрела с ядом")
src2 = f"src-weapon={bow}"
hit = roll(f"en:{cap}", src2, d1="19", on="")
ok(any(a_["id"] == "poison" for a_ in hit["addons"]), "лук берёт отравленную стрелу")
act(hit, f"en:{cap}", src2, addon="poison", psn_n="8")
ok(qty(arrows) == 19 and "poison" not in data(arrows), "стрела ушла вместе с ядом")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(qty(arrows) == 20 and data(arrows)["poison"]["n"] == 1, "«Отменить»: стрела и яд на месте")
post(pl, f"/item/{arrows}/poison/wipe")

# простой яд: минута, каждое попадание
post(pl, f"/item/{simple}/poison", target=rapier)
for k in range(2):
    hit = roll(f"en:{cap}", src)
    act(hit, f"en:{cap}", src, addon="poison", psn_n="2")
ok(data(rapier).get("poison") and len([p for p in gm.get("/live").get_json()["prompts"] if p["type"] == "poison"]) == 2, "простой яд держится, у каждого удара свой спасбросок")
x("UPDATE combats SET round = round + 10")
ok(not any(a_["id"] == "poison" for a_ in roll(f"en:{cap}", src)["addons"]), "через 10 раундов простой яд высох")
x("UPDATE combats SET round = round - 10")
for p in [p for p in gm.get("/live").get_json()["prompts"] if p["type"] == "poison"]:
    gm.post(p["url"], data={"csrf_token": gm.t, "result": "skip"})
ok(not [p for p in gm.get("/live").get_json()["prompts"] if p["type"] == "poison"], "Мастер может убрать ждущий спасбросок")

# ---------- укус змеи: спасбросок у игрока, у дварфа преимущество ----------
bite = roll(f"pc:{torin}", "src-monster=1", c=gm, actor=f"en:{snake}", d1="19")
ok(any(a_["id"] == "poison" and "Сл 10" in a_["name"] and a_["dice"] == "2к4" for a_ in bite["addons"]), f"укус: яд отмечен сам: {bite['addons']}")
thp = lambda: (json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"]) if q("SELECT 1 FROM character_state WHERE character_id=?", (torin,)) else {}).get("hp")
act(bite, f"pc:{torin}", "src-monster=1", c=gm, actor=f"en:{snake}", amount="1", addon="poison", psn_n="6")
mine = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "poison"]
ok(len(mine) == 1 and mine[0]["mode"] == "adv" and mine[0]["can_enter"] and "Дварф" in " ".join(mine[0]["adv"]), f"игроку — окно спасброска, у дварфа ▲: {mine}")
ok([p for p in gm.get("/live").get_json()["prompts"] if p["type"] == "poison"][0]["quiet"], "Мастеру — тихо, по кнопке")
h1 = thp()
pl.post(mine[0]["url"], data={"csrf_token": pl.t, "result": "ok", "roll": "15", "total": "18"})
lost = h1 - thp()
ok(lost == 1, f"успех: половина от 6, у дварфа ещё вдвое меньше (сопротивление яду): {lost}")

# ---------- «можно добыть яд» ----------
gm.post(f"/campaign/{cid}/combatant/{snake}/defeat", data={"csrf_token": gm.t})
if not q("SELECT 1 FROM combatants WHERE id=? AND defeated != ''", (snake,)):
    with A.app.test_request_context():
        db = A.get_db()
        A.mark_defeated(db, db.execute("SELECT * FROM combatants WHERE id=?", (snake,)).fetchone(), None, None)
        db.commit()
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Ядовитая змея: можно добыть яд" in page and "Попросить проверку" in page, "после боя — полоса Мастеру")
ok("можно добыть яд" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "игрок полосы не видит")
hid = q("SELECT id FROM gm_hints WHERE status='open'")[0]["id"]
ok(post(pl, f"/hint/{hid}/harvest", hero=torin).status_code == 403, "просит проверку только Мастер")
gm.post(f"/hint/{hid}/harvest", data={"csrf_token": gm.t, "hero": torin})
ok(not q("SELECT 1 FROM gm_hints WHERE status='open'"), "полоса ушла")
rq = pl.get("/live").get_json()["rolls"]
ok(rq and "Природа" in json.dumps(rq, ensure_ascii=False) and "20" not in json.dumps([r_.get("dc") for r_ in rq]), f"у игрока — просьба о броске без Сл: {rq}")
have = qty(venom)


def answer(n):
    rq = pl.get("/live").get_json()["rolls"][-1]
    return pl.post(rq["url"], data={"csrf_token": pl.t, "die1": str(n), "mode": ""}, headers={"X-Requested-With": "fetch"})


bonus = rq[0]["bonus_n"]
r = answer(20)
ok(r.status_code == 200, f"ответ принят: {r.status_code}")
total = 20 + bonus
got = q("SELECT * FROM items WHERE owner_id=? AND name='Змеиный яд'", (torin,))
if total >= 20:
    ok(sum(i["qty"] for i in got) == have + 1, f"успех — доза в сумке: {got}")
    ok(any(p["type"] == "affnote" and p["title"] == "Яд добыт" for p in pl.get("/live").get_json()["prompts"]), "карточка «Яд добыт»")

# провал на 5 и больше — яд достаётся самому: игрок бросает и урон, и спасбросок
with A.app.test_request_context():
    A.gm_hint(cid, "harvest", {"p": "wyvern-poison", "name": "Виверна"})
    A.get_db().commit()
hid = q("SELECT id FROM gm_hints WHERE status='open'")[0]["id"]
gm.post(f"/hint/{hid}/harvest", data={"csrf_token": gm.t, "hero": torin})
answer(2)
pr = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "poison"]
ok(len(pr) == 1 and pr[0]["dice"] == "7к6" and pr[0]["dc"] == 15, f"провал на 5+: спасбросок от яда виверны: {pr}")
ok("ждём бросок" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "вне боя Мастер видит полосу «ждём бросок»")
r = pl.post(pr[0]["url"], data={"csrf_token": pl.t, "result": "fail", "roll": "4", "total": "7"})
ok(r.status_code == 400 and not r.get_json()["ok"], "без выпавшего урона не принимаем")
h1 = thp()
pl.post(pr[0]["url"], data={"csrf_token": pl.t, "result": "fail", "roll": "4", "total": "7", "dmg": "20"})
ok(h1 - thp() == 10, f"провал: 20 урона, у дварфа половина: {h1 - thp()}")

# ---------- Природа или набор отравителя, мёртвое или недееспособное ----------
def ask_bonus(**patch):
    """Бонус в окне «Добыть яд» у Торина с такими владениями."""
    was = q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"]
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(dict(json.loads(was), **patch), ensure_ascii=False), torin))
    with A.app.test_request_context():
        A.gm_hint(cid, "harvest", {"p": "wyvern-poison", "name": "Виверна"})
        A.get_db().commit()
        calc = A.get_character(torin)["calc"]
        plain_ = next(s["bonus_n"] for s in calc["skills"] if s["id"] == "nature")
    h_ = q("SELECT id FROM gm_hints WHERE status='open' ORDER BY id DESC")[0]["id"]
    gm.post(f"/hint/{h_}/harvest", data={"csrf_token": gm.t, "hero": torin})
    x("UPDATE characters SET data=? WHERE id=?", (was, torin))
    r_ = q("SELECT t.bonus, r.note FROM roll_request_to t JOIN roll_requests r ON r.id = t.request_id ORDER BY r.id DESC")[0]
    return r_["bonus"] - plain_, calc["prof_n"], "набором отравителя" in r_["note"]


KIT = "tool:poisoners-kit"
more, prof, said = ask_bonus(proficiency_ids=[])
ok(more == 0 and not said, "без владений — просто Природа")
more, prof, said = ask_bonus(proficiency_ids=[KIT])
ok(more == prof and said, f"владение набором отравителя вместо Природы: +{more}")
more, prof, said = ask_bonus(proficiency_ids=[KIT, "skill:nature"])
ok(more == 0 and not said, "владеет и Природой — бонус мастерства один раз")

x("UPDATE gm_hints SET status='closed'")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Ядовитая змея", "enemy_count": "1", "hp_mode": "std"}])})
alive = q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id DESC")[0]["id"]
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
ok(not q("SELECT 1 FROM gm_hints WHERE status='open' AND kind='harvest'"), "живая и здоровая змея яд не отдаст")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Ядовитая змея", "enemy_count": "1", "hp_mode": "std"}])})
alive = q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id DESC")[0]["id"]
with A.app.test_request_context():
    c_ = A.combat_creature(f"en:{alive}", cid)
    c_["st"]["conditions"].append({"key": "paralyzed", "rounds": None})
    A.get_db().execute("UPDATE combatants SET state=? WHERE id=?", (json.dumps(c_["st"], ensure_ascii=False), alive))
    A.get_db().commit()
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
ok(q("SELECT 1 FROM gm_hints WHERE status='open' AND kind='harvest'"), "парализованная — отдаст")
print("ALL OK")
