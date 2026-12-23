"""Цены магических предметов — только Мастеру.

Игроки и телевизор цен магических предметов не видят: ни вилки по «Руководству Мастера» и «Руководству Занатара»,
ни подсказки «можно продать за ~». Обычные цены «Книги игрока» (оружие, доспехи, снаряжение) видны всем.
"""
import json
from common import *
import seed  # noqa: F401
from turntables import magic_prices as MP

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvprice", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvprice", "password": "secret12"})

MARKS = ("Руководству Мастера", "Руководству Занатара", "продать", "data-ref-price", "li-sell", "1к6 × 100", "101 зм")


def text(r):
    """Страница или JSON — раскодированным текстом (русское в JSON идёт как \\uXXXX); неразрывные пробелы в ценах — обычными,
    иначе проверка «игрок цены не видит» утечку не заметит."""
    return (json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else r.get_data(as_text=True)).replace("\u00a0", " ")


def clean(t, where):
    for m in MARKS:
        ok(m not in t, f"{where}: нет «{m}»")


# ---------- расчёт ----------
p = MP.price("необычный")
ok(p["dmg"] == "101 зм – 500 зм" and p["xge"] == "1к6 × 100 зм" and p["sell"] == "250 зм", f"необычный: {p}")
p = MP.price("rare", consumable=True)
ok(p["dmg"] == "250 зм – 2 500 зм" and p["xge"].endswith("÷ 2") and p["sell"] == "1 250 зм", f"редкий расходник — вдвое дешевле: {p}")
ok(MP.price("legendary")["dmg"] == "от 50 001 зм" and not MP.price("legendary")["sell"] and MP.price("legendary")["note"], "легендарный: «от», покупателя нет")
ok(MP.price("") is None and MP.for_entry({"kind": "gear", "id": "rope"}) is None, "обычные вещи — без цены магии")
ok(MP.for_entry({"kind": "consumable", "id": "potion-greater-healing", "magic": True})["rarity"] == "uncommon", "зелье большого лечения — необычное")
ok(MP.for_loot("magic", {}) == "~250 зм" and MP.for_loot("gear", {"rarity": "rare"}) == "~2 500 зм" and MP.for_loot("gear", {}) == "", "подсказка в добыче")

ok(MP.coins("15 зм") == "15\u00a0зм" and MP.coins("(2к6 × 25 000 зм)") == "(2к6 × 25\u00a0000\u00a0зм)" and MP.coins("30 смелых, 5 1234") == "30 смелых, 5 1234", "число и монета не разрываются")

# ---------- карточка справочника ----------
G = text(gm.get("/ref/gear/wand-of-fireballs?frag=1"))
ok("data-ref-price" in G and "501 зм – 5 000 зм" in G and "2к10 × 1 000 зм" in G and "~2 500 зм" in G, "Мастер видит вилку, формулу и «продать за ~»")
PB = G[G.index("data-ref-price"):]; PB = PB[:PB.index("</dl>")]       # сам блок цены: в описании предмета «бросьте к20» бывает
ok("бросьте" not in PB and "видите только" not in G and "от игроков скрыты" in PB and "help-q" in PB, "без ремарок: «?» с подсказкой, что цены от игроков скрыты")
H = text(gm.get("/ref/gear/potion-healing?frag=1"))
ok("25 зм – 50 зм" in H and "50 зм" in H, "зелье лечения: вилка расходника и цена «Книги игрока» — у Мастера")
for path in ("/ref/gear/wand-of-fireballs?frag=1", "/ref/gear/wand-of-fireballs", "/ref/gear/potion-healing?frag=1", "/ref/gear"):
    t = text(pl.get(path))
    clean(t, "игрок " + path)
ok("Цена" not in text(pl.get("/ref/gear/potion-healing?frag=1")), "у игрока в карточке зелья нет строки «Цена»")
L = text(pl.get("/ref/gear"))
seg = L.split('href="/ref/gear/potion-healing"')[1].split("</li>")[0]
ok("50 зм" not in seg, "в списке у игрока цены зелья нет")
ok("50 зм" in text(gm.get("/ref/gear")).split('href="/ref/gear/potion-healing"')[1].split("</li>")[0], "в списке у Мастера цена есть")
ok("Цена" in text(pl.get("/ref/weapons/longsword?frag=1")) and "15 зм" in text(pl.get("/ref/weapons/longsword?frag=1")),
   "обычные цены «Книги игрока» игрок видит")

# ---------- телевизор ----------
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": "gear/wand-of-fireballs"}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 200, "палочка — на телевизор")
clean(text(gm.get("/tv/frame")), "кадр ТВ (Мастер)")
clean(text(tv.get("/tv/frame")), "кадр ТВ")
clean(text(tv.get("/tv/state")), "состояние ТВ")
clean(text(tv.get("/tv")), "страница ТВ")

# ---------- добыча ----------
x("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, 'Палочка огненных шаров', 'magic', 1, 1, ?, '2026-12-20')",
  (cid, json.dumps({"magic": True, "rarity": "rare"})))
P = text(gm.get(f"/campaign/{cid}/party"))
ok("li-sell" in P and "продать ~2 500 зм" in P, "Мастер видит в добыче «продать ~»")
for path in (f"/campaign/{cid}/party", f"/campaign/{cid}/loot", "/"):
    r = pl.get(path)
    if r.status_code == 200:
        clean(text(r), "игрок " + path)
for path in ("/api/state", f"/campaign/{cid}/party?part=loot"):
    r = pl.get(path)
    if r.status_code == 200:
        clean(text(r), "игрок " + path)
print("ALL OK")
