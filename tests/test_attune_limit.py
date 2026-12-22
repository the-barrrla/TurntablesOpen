"""Предел настройки на магические предметы — число кампании (turntables/attunement.py): по умолчанию 3, прибавка
изобретателя сверху; понизили — настройка не слетает, лишнее видно игроку и Мастеру."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import attunement as T
from turntables import inventory as I

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
text = lambda r: r.get_data(as_text=True)      # noqa: E731
base = lambda: q("SELECT attune_base FROM campaigns WHERE id = ?", (cid,))[0]["attune_base"]      # noqa: E731
attuned = lambda: sum(1 for r in q("SELECT data FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (torin,)) if json.loads(r["data"]).get("attuned"))      # noqa: E731


def save(**kw):
    r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": "Тест", "status": "current", "number": "1", "method": ["standard"], "feat_on": ["1", "4"], **kw})
    assert r.status_code == 302
    return text(gm.get("/campaign/%d/edit" % cid))


def toggle(iid, who=pl):
    return who.post(f"/item/{iid}", data={"csrf_token": who.t, "action": "attune"}, follow_redirects=True)


def calc(cls, lvl):
    return {"cls": {"id": cls}, "level": lvl}


ok([I.attunement_limit(calc("artificer", n)) for n in (9, 10, 14, 18)] == [3, 4, 5, 6] and I.attunement_limit(calc("wizard", 20)) == 3, "по книге: 3, у изобретателя 4, 5 и 6")
ok([I.attunement_limit(calc("artificer", n), 5) for n in (9, 10, 14, 18)] == [5, 6, 7, 8] and I.attunement_limit(calc("wizard", 20), 5) == 5, "число кампании — основа, прибавка изобретателя сверху")
ok(base() == 3, "по умолчанию 3")
items = [x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'magic', 1, 0, ?, 0, ?)",
           (torin, n, json.dumps({"attunement": True}), A.now())) for n in ("Кольцо", "Плащ", "Амулет", "Венец")]
for i in items:
    r = toggle(i)
ok(attuned() == 3 and "Нельзя настроиться больше чем на 3 предмета" in text(r), "по умолчанию четвёртый предмет не настроить")

page = save(attune_base="4")
ok(base() == 4 and 'name="attune_base"' in page and 'value="4"' in page, "Мастер поднял предел до 4")
toggle(items[3])
ok(attuned() == 4, "четвёртый предмет настраивается")
sheet = text(pl.get(f"/character/{torin}"))
ok("Настройки кампании" in sheet and "Число задал Мастер, по книге оно 3" in sheet and "Лишняя настройка" not in sheet, "«Откуда это число»: предел из настроек кампании")
save()
ok(base() == 4, "форма без поля предела его не меняет")

page = save(attune_base="2")
ok(attuned() == 4, "предел понизили — ни одна настройка не снята")
ok("Настроены на предметы сверх нового предела" in page and "Торин (4 из 2)" in page and "Настроены сверх предела" in page, "Мастеру: у кого лишнее — сразу и в настройках кампании")
for who, name in ((pl, "игрок"), (gm, "Мастер")):
    s = text(who.get(f"/character/{torin}"))
    ok("Лишняя настройка" in s and "<b>4</b>, а можно <b>2</b>" in s, f"{name} видит лишнюю настройку в снаряжении")
toggle(items[0]); toggle(items[1])
ok(attuned() == 2 and "Лишняя настройка" not in text(pl.get(f"/character/{torin}")), "отказаться от лишней настройки можно")
r = toggle(items[0])
ok(attuned() == 2 and "больше чем на 2 предмета" in text(r), "сверх нового предела не настроиться")
save(attune_base="1"); r = toggle(items[0])
ok("больше чем на 1 предмет." in text(r), "число и слово согласованы")
save(attune_base="99"); ok(base() == 10, "больше 10 не поставить")
save(attune_base="абв"); ok(base() == 10, "мусор в поле ничего не меняет")
from turntables import rules_screen as RS
with A.app.test_request_context():
    ok(any("Настроиться можно на 10 предметов" in t for t, _ in RS.campaign_summary(A.campaign_rules(cid))), "ширма правил: хоумрул назван")
ok(T.explain_rows(dict(calc("artificer", 14)), 3)[0] == [["По книге", 3], ["Изобретатель, 14 уровень", "+2"], ["Итого", 5]], "пояснение изобретателя: 3 + 2")
print("ALL OK")
