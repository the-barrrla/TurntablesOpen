"""Поле, фаза 10: группы врагов — сохранить выделенные фишки существ группой, список в палитре, постановка группы на
другом поле обычной постановкой фишек, удаление, права."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gm, cid, "Мост", w=1400, h=980, name="m.png", publish=True)
mid2 = new_field(gm, cid, "Лес", w=1400, h=980, name="m.png")
G_ = f"/map/{mid}/group"
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
gobs = add(gm, mid, [["mon", "srd:goblin", 3]], x=420, y=280)
(wolf,) = add(gm, mid, [["mon", "srd:wolf", 1]], x=700, y=280)


def pal(m=mid):
    return gm.get(f"/map/{m}/palette").get_json()


ok(pal()["groups"] == [], "групп пока нет")
ok(P(gm, G_, action="save", ids=json.dumps([hero])).status_code == 400 and P(gm, G_, action="save", ids="[]").status_code == 400, "герой в группу не входит; пустое выделение не сохраняется")
ok(P(pl, G_, action="save", ids=json.dumps(list(gobs))).status_code in (302, 403), "группы — только у Мастера")
j = J(gm, G_, action="save", ids=json.dumps([hero, wolf] + list(gobs)), title="  Засада у   моста ")
g = j["groups"][0]
ok(j["ok"] and g["title"] == "Засада у моста" and g["n"] == 4 and g["hidden"] is False and sorted((i[0], i[1]) for i in g["items"]) == [("srd:goblin", 3), ("srd:wolf", 1)],
   "группа сохранена: 3 гоблина и волк, герой не вошёл")
ok("Гоблин × 3" in g["text"] and pal(mid2)["groups"][0]["id"] == g["id"], "группа видна в палитре любого поля кампании")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps(list(gobs)), hidden="1")
j = J(gm, G_, action="save", ids=json.dumps(list(gobs)))
g2 = next(x for x in j["groups"] if x["id"] != g["id"])
ok(g2["title"] == "Гоблин × 3" and g2["hidden"] is True, "без названия — по составу; все фишки спрятаны — группа ставится спрятанной")

# ---------- постановка на другом поле ----------
made = add(gm, mid2, [["mon", i[0], i[1]] for i in g["items"]], x=700, y=490)
names = sorted(t["name"] + (" " + t["label"] if t.get("label") else "") for t in tokens(gm, mid2).values())
ok(len(made) == 4 and len(names) == 4 and sum(1 for n in names if n.startswith("Гоблин")) == 3, f"группа поставлена на другом поле обычной постановкой: {names}")

# ---------- удаление ----------
ok(J(gm, G_, action="del", id=g2["id"])["groups"][0]["id"] == g["id"] and P(gm, G_, action="del", id=g2["id"]).status_code == 409, "группа удаляется; повторно — «не найдена»")
ok(len(tokens(gm, mid)) == 5, "фишки на поле при удалении группы остаются")
h = gm.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True)
ok(f"/map/{mid}/group" in h, "адрес групп есть на странице поля")
print("ALL OK")
