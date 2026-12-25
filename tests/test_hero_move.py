"""Игрок переносит героя в другую кампанию (редактор листа, поле «Кампания»): согласие Мастера остаётся в прежней.
В новой кампании герой — как только что созданный: черновик, которого отряд ещё не видел и Мастер ещё не согласовал;
правила создания этой кампании (записки нулевой сессии, «классы не повторяются») действуют и на него. Раньше учебный герой
из обучения, где игрок правит всё сам, переезжал в настоящую кампанию уже согласованным (охота за багами, AZ-08)."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401

gm, cid, uid = seed.gm, seed.cid, seed.uid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
text = lambda r: r.get_data(as_text=True)      # noqa: E731
HERO = {"race": "human", "class": "fighter", "background": "soldier", "ability_method": "standard",
        "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}


def hero(i):
    r = q("SELECT * FROM characters WHERE id = ?", (i,))[0]
    return dict(r, data=json.loads(r["data"]))


def edit(who, hid, camp, name=None, **patch):
    """Сохранить лист героя в редакторе: campaign_id — выбранная в списке кампания."""
    h = hero(hid)
    return who.post(f"/character/{hid}/edit", data={"csrf_token": who.t, "name": name or h["name"], "campaign_id": str(camp),
                                                    "data": json.dumps(dict(h["data"], **patch), ensure_ascii=False), "rules_ack": "1"})


def state(hid):
    h = hero(hid)
    return h["campaign_id"], h["approval"], h["joined"]


def toasts(user):
    return [t["text"] for t in q("SELECT text FROM toasts WHERE user_id = ? ORDER BY id", (uid[user],))]


elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]

# ---- контроль: в настоящей кампании согласованного героя игрок сам не меняет ----
edit(pl2, elara, cid, level=20)
ok(hero(elara)["data"]["level"] == 3 and hero(elara)["approval"] == "approved", "согласованная Элара: уровень в редакторе игрок не поднимет")

# ---- учебный герой: в обучении игрок правит его как хочет ----
r = pl2.post("/tutorial/start", data={"csrf_token": pl2.t})
sb = q("SELECT id FROM campaigns WHERE sandbox_user = ?", (uid["pl2"],))[0]["id"]
till = q("SELECT id FROM characters WHERE campaign_id = ?", (sb,))[0]["id"]
ok(state(till) == (sb, "approved", 1), "обучение начато: в учебной кампании герой согласован сразу")
edit(pl2, till, sb, name="Двадцатый", level=20, **{"class": "wizard", "subclass": ""})
r = pl2.post(f"/character/{till}/coins", data={"csrf_token": pl2.t, "gp": "99999"})
with A.app.app_context():
    purse = A.load_char_state(till)["coins"].get("gp")
ok(hero(till)["data"]["level"] == 20 and hero(till)["data"]["class"] == "wizard" and purse == 99999,
   "в обучении игрок сам ставит герою 20 уровень, другой класс и 99 999 зм — это песочница")
form = text(pl2.get(f"/character/{till}/edit"))
ok(f'<option value="{cid}"' in form and f'<option value="{sb}" selected' in form, "в его редакторе в списке «Кампания» есть и настоящая кампания")

# ---- перенос в настоящую кампанию: черновик, а не согласованный ----
before = toasts("gm")
r = edit(pl2, till, cid)
ok(r.status_code == 302 and state(till) == (cid, "draft", 0),
   f"перенос в настоящую кампанию: герой там черновик и в отряд ещё не вошёл: {state(till)}")
page = text(pl2.get(r.headers["Location"]))
ok("перенесён в другую кампанию" in page and "черновик" in page.lower(), "игроку сказано, что герой перенесён и стал черновиком")
ok("Черновик" in text(gm.get(f"/character/{till}")) and "Черновик" not in text(gm.get(f"/character/{elara}")), "Мастер видит у героя пометку «Черновик»")
ok(q("SELECT approval FROM characters WHERE id = ?", (elara,))[0]["approval"] == "approved", "другие герои игрока остались как были")
edit(pl2, till, cid, level=19)
ok(hero(till)["data"]["level"] == 19, "черновик игрок правит сам, как любой черновик")
r = gm.post(f"/character/{till}/approval", data={"csrf_token": gm.t, "action": "approve"})
ok(state(till) == (cid, "approved", 1), "согласует героя Мастер — тогда он и входит в отряд")
edit(pl2, till, cid, level=20)
ok(hero(till)["data"]["level"] == 19, "после согласия Мастера герой закрыт, как любой согласованный")
ok(toasts("gm") == before, "без просьбы игрока Мастеру о герое ничего не приходит — как и о новом черновике")

# ---- героя, созданного в обучении, перенос тоже делает черновиком ----
r = pl2.post("/character/new", data={"csrf_token": pl2.t, "name": "Свой", "campaign_id": sb, "data": json.dumps(HERO)})
own = q("SELECT id FROM characters WHERE name = 'Свой'")[0]["id"]
ok(state(own) == (sb, "approved", 1), "героя, созданного в учебной кампании, обучение согласует сразу")
edit(pl2, own, cid)
ok(state(own) == (cid, "draft", 0), "перенос в настоящую кампанию: он черновик")
edit(pl2, own, sb)
ok(state(own) == (sb, "approved", 1), "обратно в учебную: там он снова согласован — как созданный в ней")
edit(pl2, own, cid)
ok(state(own) == (cid, "draft", 0), "и снова в настоящую — снова черновик: кругом согласие не добыть")
x("UPDATE characters SET approval = 'pending' WHERE id = ?", (own,))
edit(pl2, own, cid, name="Свой II")
ok(state(own) == (cid, "draft", 0), "правка отправленного героя без переноса, как и раньше, возвращает его в черновики")

# ---- кампания «игрок правит сам»: согласие из неё в другую кампанию тоже не переезжает ----
c2 = x("INSERT INTO campaigns (name, status, number, created_at, rulings_mode) VALUES ('Вольная', 'current', 2, ?, 'a:a:free')", (A.now(),))
x("INSERT INTO campaign_members VALUES (?, ?)", (c2, uid["pl"]))
free = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at) VALUES (?, ?, 'Вольный', ?, ?, ?)",
         (c2, uid["pl"], json.dumps(dict(HERO, level=3)), A.now(), A.now()))
edit(pl, free, c2, level=9)
ok(hero(free)["data"]["level"] == 9 and state(free) == (c2, "approved", 1), "в кампании «игрок правит сам» согласованный герой меняется без Мастера и остаётся согласованным")
edit(pl, free, cid)
ok(state(free) == (cid, "draft", 0), "перенос в кампанию с согласованием: черновик")

# ---- Мастер переносит героя сам: это его решение, согласие остаётся ----
r = gm.post(f"/character/{torin}/edit", data={"csrf_token": gm.t, "name": "Торин", "campaign_id": str(c2), "owner_id": str(uid["pl"]), "status": "alive",
                                              "data": json.dumps(hero(torin)["data"], ensure_ascii=False)})
ok(r.status_code == 302 and state(torin) == (c2, "approved", 1), "героя перенёс Мастер — он остаётся согласованным")

# ---- правила создания новой кампании действуют и на перенесённого ----
x("UPDATE campaigns SET zero = ? WHERE id = ?", (json.dumps({"prologue": True, "class_repeat": False, "race_repeat": True, "mystery": False}), cid))
wiz = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, approval) VALUES (?, ?, 'Чародей', ?, ?, ?, 'draft')",
        (c2, uid["pl"], json.dumps(dict(HERO, **{"class": "wizard", "level": 1})), A.now(), A.now()))
r = edit(pl, wiz, cid)
ok(r.status_code == 400 and "уже занят" in text(r) and hero(wiz)["campaign_id"] == c2,
   "классы в кампании не повторяются: волшебника не перенести туда, где волшебница уже есть")
x("DELETE FROM sessions WHERE campaign_id = ?", (cid,))
gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="start", number="0"))
ok(q("SELECT phase FROM zero_run WHERE cid = ?", (cid,))[0]["phase"] == "class", "в кампании начались записки нулевой сессии")
rogue = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, approval) VALUES (?, ?, 'Плут', ?, ?, ?, 'draft')",
          (c2, uid["pl"], json.dumps(dict(HERO, **{"class": "rogue", "level": 1})), A.now(), A.now()))
r = edit(pl, rogue, cid)
ok(r.status_code == 400 and "Сначала записки" in text(r) and hero(rogue)["campaign_id"] == c2,
   "пока идут записки, героя из другой кампании не перенести — как и не создать")
print("ALL OK")
