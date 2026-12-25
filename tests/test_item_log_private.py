"""Строки лога о вещах и деньгах героя — личные: их видят владелец и Мастер, а не другие игроки и не телевизор (LK-10).
Отмена и повтор личной строки остаются личными, «Вернуть набор» — тоже (LK-11). Общим остаётся то, что и так происходит
при всех: вещь легла в общую добычу, книга открыта всему отряду."""
import json
from html import unescape

from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import inventory as I
from vtt_util import FETCH, P, tv_client

seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid, uid = seed.cid, seed.uid
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
tv = tv_client(gm, "tvlog")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1, log_public = 1 WHERE id = ?", (cid,))
x("UPDATE users SET tutorial_seen = 1")
P(gm, "/tv/remote", action="page", page="party", arg="")


def text(c, *urls):
    """Что видит смотрящий на этих страницах — одним раскодированным текстом."""
    out = []
    for u in urls:
        r = c.get(u, headers=FETCH if u == "/live" else {})
        out.append(json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else unescape(r.get_data(as_text=True)))
    return "\n".join(out)


def others():
    """Другой игрок (лог открыт) и телевизор."""
    return text(pl2, f"/campaign/{cid}/party", "/live") + text(tv, "/tv/frame", "/tv/state")


def last(n=1):
    rows = q("SELECT text, gm_only, private_to FROM log_entries ORDER BY sort DESC LIMIT ?", (n,))
    return rows[0] if n == 1 else rows


def mine(who="pl"):
    """Последняя строка лога — личная этому игроку."""
    e = last()
    return (e["gm_only"], e["private_to"]) == (0, uid[who])


def item(name):
    return q("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND name = ? ORDER BY id DESC", (torin, name))[0]


# ---------- вещи и деньги героя ----------
P(pl, f"/character/{torin}/items", name="ZZКИНЖАЛ", kind="gear", qty="2", weight="1")
ok(mine() and "в инвентарь добавлено «ZZКИНЖАЛ»" in last()["text"], f"«в инвентарь добавлено» — строка владельца и Мастера: {dict(last())}")
P(pl, f"/character/{torin}/coins", gp="55", sp="7", cp="0", ep="0", pp="0")
ok(mine() and "деньги:" in last()["text"], f"деньги героя — тоже: {dict(last())}")
P(gm, f"/campaign/{cid}/loot", action="gift", chid=str(torin), name="ZZПОДАРОК", kind="gear", qty="1", weight="1", c_gp="12")
ok(mine() and last()["text"].startswith("Мастер выдаёт Торин: «ZZПОДАРОК», 12 зм"), f"Мастер выдал герою мимо сундука — видят герой и Мастер: {dict(last())}")
gift = item("ZZПОДАРОК")["id"]
P(pl, f"/item/{gift}", action="equip")
ok(mine() and "ZZПОДАРОК" in last()["text"], f"надел или взял в руки: {dict(last())}")
knife = item("ZZКИНЖАЛ")["id"]
P(pl, f"/item/{knife}", action="qty", delta="-1")
ok(mine() and "ZZКИНЖАЛ" in last()["text"], f"потратил: {dict(last())}")
P(pl, f"/character/{torin}/coins", gp="9", sp="0", cp="0", ep="0", pp="0")
ok(mine() and "→ 9 зм" in last()["text"], f"заплатил — остаток кошелька видят герой и Мастер: {dict(last())}")
P(pl, f"/character/{torin}/items", **dict(I.catalog_form("Факел"), qty="1"))
torch = item("Факел")["id"]
P(pl, f"/item/{torch}/light")
ok(mine() and "зажигает «Факел»" in last()["text"], f"зажёг факел: {dict(last())}")
P(pl, f"/character/{torin}/items", **dict(I.catalog_form("Набор путешественника"), qty="1"))
pack = item("Набор путешественника")["id"]
r = P(pl, f"/item/{pack}/unpack").get_json()
ok(r["ok"] and mine() and "разложен" in last()["text"], f"разложил набор: {dict(last())}")
P(pl, r["undo"])
ok(mine() and last()["text"].startswith("↶ Отменено: Торин: «Набор путешественника» разложен"), f"«Вернуть набор» личную строку всем не повторяет: {dict(last())}")
P(pl, f"/character/{torin}/items", **dict(I.catalog_form("Набор путешественника"), qty="1", unpack="1"))
ok(mine() and "сразу разложен" in last()["text"], f"набор, добавленный сразу разложенным: {dict(last())}")
P(pl, f"/campaign/{cid}/undo")
ok(mine() and last()["text"].startswith("↶ Отменено: Торин: добавлен «Набор путешественника»"), f"отмена строки о вещах — тоже личная: {dict(last())}")
P(gm, f"/campaign/{cid}/redo")
ok(mine() and last()["text"].startswith("↷ Повторено: Торин: добавлен «Набор путешественника»"), f"и повтор от Мастера: {dict(last())}")

seen = others()
MARKS = ("ZZКИНЖАЛ", "ZZПОДАРОК", "деньги:", "→ 9 зм", "зажигает", "Набор путешественника", "разложен")
ok(not [m for m in MARKS if m in seen], f"другой игрок и телевизор о вещах и деньгах героя не знают: {[m for m in MARKS if m in seen]}")
own = text(pl, f"/campaign/{cid}/party")
ok(all(m in own for m in ("ZZКИНЖАЛ", "ZZПОДАРОК", "→ 9 зм")), "сам игрок свои строки видит")
log = text(gm, f"/campaign/{cid}/log")
ok(all(m in log for m in ("ZZКИНЖАЛ", "Мастер выдаёт Торин", "→ 9 зм", "зажигает «Факел»")), "Мастер видит всё")

# ---------- то, что происходит при всех, осталось общим ----------
P(pl, f"/item/{knife}/deposit", qty="1", expected_qty="1")
e = last()
ok((e["gm_only"], e["private_to"]) == (0, None) and "в общую добычу положено «ZZКИНЖАЛ»" in e["text"], f"вещь легла в общую добычу — строка общая: {dict(e)}")
ok("в общую добычу положено «ZZКИНЖАЛ»" in others(), "её видят и другой игрок, и телевизор")

# ---------- герой без игрока: строку видит один Мастер ----------
x("UPDATE characters SET owner_id = NULL WHERE id = ?", (elara,))
P(gm, f"/character/{elara}/items", name="ZZНИЧЬЁ", kind="gear", qty="1", weight="1")
e = last()
ok((e["gm_only"], e["private_to"]) == (1, None) and "ZZНИЧЬЁ" in e["text"], f"вещи героя без игрока — строка одного Мастера: {dict(e)}")
ok("ZZНИЧЬЁ" not in others() + text(pl, f"/campaign/{cid}/party"), "игрокам и телевизору её нет")
x("UPDATE characters SET owner_id = ? WHERE id = ?", (uid["pl2"], elara))


# ---------- книга: её читает один хозяин — и строка о ней его ----------
def book(do, **m):
    r = gm.post(f"/campaign/{cid}/books/act", data={"csrf_token": gm.t, "do": do, "data": json.dumps(m)})
    assert r.status_code == 200, (do, r.status_code, r.get_data(as_text=True)[:200])
    return r.get_json()


bid = book("newBook")["made"]["id"]
book("bookSet", book=bid, set={"title": "ZZДНЕВНИК", "access": "owner"})
book("move", book=bid, loc={"k": "hero", "id": torin})
ok(mine() and last()["text"] == "Торин: получена книга «ZZДНЕВНИК»", f"книгу «только хозяину» получил герой — строка его и Мастера: {dict(last())}")
ok("ZZДНЕВНИК" not in others(), "другой игрок и телевизор о книге не знают")
bid2 = book("newBook")["made"]["id"]
book("bookSet", book=bid2, set={"title": "ZZАТЛАС", "access": "party"})
book("move", book=bid2, loc={"k": "hero", "id": torin})
e = last()
ok((e["gm_only"], e["private_to"]) == (0, None) and e["text"] == "Торин: получена книга «ZZАТЛАС»", f"книга, открытая всему отряду, — строка общая: {dict(e)}")

# ---------- ячейки: личная строка и её отмена (LK-11) ----------
P(pl2, f"/character/{elara}/track", op="slot", level="1", used="1")
ok(mine("pl2") and "ячейку 1 круга" in last()["text"], f"ячейка — личная строка: {dict(last())}")
P(pl2, f"/campaign/{cid}/undo")
ok(mine("pl2") and last()["text"].startswith("↶ Отменено: Элара: тратит ячейку"), f"её отмена — личная: {dict(last())}")
P(gm, f"/campaign/{cid}/redo")
ok(mine("pl2") and last()["text"].startswith("↷ Повторено: Элара: тратит ячейку"), f"и повтор: {dict(last())}")
seen = text(pl, f"/campaign/{cid}/party", "/live") + text(tv, "/tv/frame", "/tv/state")
ok("ячейку" not in seen, "чужую ячейку не видят ни другой игрок, ни телевизор — и после отмены тоже")

# ---------- статистика: выданное Мастером по-прежнему идёт в счёт добычи ----------
from turntables import campaign_stats as CS  # noqa: E402

rows = [dict(r) for r in q("SELECT * FROM log_entries WHERE campaign_id = ? ORDER BY sort", (cid,))]
party, per = CS.party_blank(), {}
CS.read_log(rows, [{"id": torin, "name": "Торин"}, {"id": elara, "name": "Элара"}], lambda h, ses: per.setdefault(h["id"], CS.blank()), lambda ses: party)
ok(party["found"] >= 1 and party["found_cp"] >= 1200 and per[torin]["loot"] >= 1, f"выданное Мастером в статистике считается: {party['found']} вещь, {party['found_cp']} мм, герою {per[torin]['loot']}")
print("ALL OK")
