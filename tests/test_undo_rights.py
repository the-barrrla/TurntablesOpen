"""«Отменить», «Повторить» и «Вернуть набор» у игрока. Раньше сервер проверял только «это моя запись»: игрок отменял
свои действия и после того, как Мастер выключил «Игроки сами вносят данные» или завершил сессию (кнопок на «Отряде»
в это время нет), а «Вернуть набор» отменял любую запись игрока — урон, ячейки, выпитое зелье, — не только распаковку."""
import json

from common import *
import seed
from turntables import inventory as I
seed.free_sheets()        # игрок сам кладёт вещи в сумку своего героя

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
F = {"X-Requested-With": "fetch"}


def post(c, url, fetch=False, **data):
    return c.post(url, data=dict(data, csrf_token=c.t), headers=F if fetch else {})


def hp(hero=torin):
    with A.app.app_context():
        return A.load_char_state(hero).get("hp")


def switch():
    r = post(gm, f"/campaign/{cid}/players-act", fetch=True)
    assert r.status_code == 200, r.status_code
    return q("SELECT players_act FROM campaigns WHERE id = ?", (cid,))[0]["players_act"]


def undo(c):
    return post(c, f"/campaign/{cid}/undo").status_code


def redo(c):
    return post(c, f"/campaign/{cid}/redo").status_code


def buttons(c):
    page = c.get(f"/campaign/{cid}/party").get_data(as_text=True)
    return "Отменить: " in page, "Повторить: " in page


# --- идёт сессия, игроки сами вносят данные: своё последнее действие игрок отменяет и возвращает ---
ok(post(gm, f"/campaign/{cid}/session/live", action="start", number="1").status_code in (200, 302), "Мастер начал сессию")
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
full = hp()
ok(post(pl, f"/character/{torin}/track", fetch=True, op="damage", n="9").status_code == 200, "игрок внёс своему герою 9 урона")
hurt = hp()
ok(hurt != full, f"хиты изменились: {full} → {hurt}")
ok(buttons(pl)[0], "на «Отряде» у игрока есть «Отменить»")
ok(undo(pl) == 302 and hp() == full, "игрок отменил своё действие")
ok(redo(pl) == 302 and hp() == hurt, "и вернул его")

# --- Мастер выключил «Игроки сами вносят данные»: кнопок нет — и сервер отвечает отказом ---
ok(switch() == 0, "Мастер выключил «Игроки сами вносят данные»")
ok(post(pl, f"/character/{torin}/track", fetch=True, op="heal", n="9").status_code == 403, "трекер игроку закрыт")
ok(buttons(pl) == (False, False), "кнопок «Отменить» и «Повторить» у игрока на «Отряде» нет")
ok(undo(pl) == 403 and hp() == hurt, f"«Отменить» у игрока — отказ, хиты прежние: {hp()}")
ok(switch() == 1 and undo(pl) == 302 and hp() == full, "Мастер включил обратно — игрок отменил")
ok(switch() == 0 and redo(pl) == 403 and hp() == full, "выключено — «Повторить» у игрока тоже отказ")
ok(redo(gm) == 302 and hp() == hurt, "Мастер повторяет и при выключенном переключателе")
ok(undo(gm) == 302 and hp() == full, "и отменяет")
ok(redo(gm) == 302 and hp() == hurt, "состояние для следующего шага: урон внесён")

# --- сессия завершена ---
ok(switch() == 1, "переключатель снова включён")
ok(post(gm, f"/campaign/{cid}/session/live", action="stop", number="1").status_code in (200, 302)
   and not q("SELECT 1 FROM sessions WHERE campaign_id = ? AND status = 'running'", (cid,)), "Мастер завершил сессию")
ok(undo(pl) == 403 and hp() == hurt, "после конца сессии «Отменить» у игрока — отказ")
ok(undo(gm) == 302 and hp() == full, "Мастер отменяет и вне сессии")

# --- чужое действие игрок не отменяет (как и раньше) ---
ok(post(gm, f"/campaign/{cid}/session/live", action="start", number="2").status_code in (200, 302), "новая сессия")
ok(post(gm, f"/character/{torin}/track", fetch=True, op="damage", n="3").status_code == 200, "Мастер внёс герою 3 урона")
ok(undo(pl) == 403 and undo(pl2) == 403, "действие Мастера игроки не отменяют")

# --- «Вернуть набор» отменяет только распаковку ---
ok(post(pl, f"/character/{torin}/track", fetch=True, op="damage", n="4").status_code == 200, "игрок внёс себе ещё 4 урона")
mine = q("SELECT id FROM log_entries WHERE campaign_id = ? AND user_id = ? AND undo IS NOT NULL AND undone = 0 ORDER BY sort DESC", (cid, seed.uid["pl"]))[0]["id"]
ok(post(gm, f"/character/{elara}/track", fetch=True, op="damage", n="2").status_code == 200, "Мастер внёс урон другому герою: последняя запись лога — его")
before = hp()
r = post(pl, f"/pack-undo/{mine}", fetch=True)
ok(r.status_code == 404 and hp() == before and not q("SELECT undone FROM log_entries WHERE id = ?", (mine,))[0]["undone"],
   f"«Вернуть набор» запись об уроне не отменяет: {r.status_code}")
ok(post(gm, f"/pack-undo/{mine}", fetch=True).status_code == 404, "и у Мастера тоже: для этого есть «Отменить»")

r = pl.post(f"/character/{torin}/items", data=dict(I.catalog_form("Набор священника"), qty="1", csrf_token=pl.t), headers=F).get_json()
ok(r["ok"], "в сумке героя — целый набор")
pack = [i for i in q("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (torin,)) if json.loads(i["data"]).get("srd") == "pack-priest"][0]
ok(switch() == 0, "Мастер выключил «Игроки сами вносят данные»: сумка остаётся за хозяином героя")
r = post(pl, f"/item/{pack['id']}/unpack", fetch=True).get_json()
ok(r["ok"] and r["undo"], "игрок распаковал набор")
eid = int(r["undo"].rsplit("/", 1)[1])
ok(post(pl2, r["undo"], fetch=True).status_code == 403, "чужую распаковку другой игрок не вернёт")
u = post(pl, r["undo"], fetch=True)
ok(u.status_code == 200 and u.get_json()["ok"] and q("SELECT 1 FROM items WHERE id = ?", (pack["id"],)), "«Вернуть набор» свою распаковку отменяет")
ok(hp() == before, "хиты героя при этом не тронуты")
ok(post(pl, r["undo"], fetch=True).status_code == 409, "второй раз вернуть нельзя")
print("ALL OK")
