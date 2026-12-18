"""Поле, фаза 10: подготовка — «Проверить поле»: предупреждения (сетка, герои и стартовая зона, фишки за краем, двери без
стен, запертые и тайные двери без Сложности, туман по зрению без стен, черновик тумана) и сведения (скрыто, спрятано)."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gm, cid, "Склеп", w=1400, h=980, name="m.png")
C = f"/map/{mid}/check"
W = f"/map/{mid}/wall"


def chk():
    return gm.get(C).get_json()


def has(j, word, key="warn"):
    return any(word in s for s in j[key])


j = chk()
ok(j["ok"] and has(j, "Сетка не выровнена") and has(j, "Героев на поле нет и стартовой зоны нет") and has(j, "Поле скрыто от игроков", "info"), "новое поле: сетка, герои, «скрыто от игроков»")
ok(pl.get(C).status_code in (302, 403), "проверка поля — только Мастеру")
P(gm, f"/map/{mid}/edit", action="grid", px="70", ox="0", oy="0")
P(gm, f"/map/{mid}/edit", action="publish", on="1")
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
g1, g2 = add(gm, mid, [["mon", "srd:goblin", 2]], x=420, y=280)
j = chk()
ok(not has(j, "Сетка") and not has(j, "Героев") and not has(j, "скрыто", "info") and j["counts"]["tokens"] == 3 and j["counts"]["heroes"] == 1, "сетку выровняли, поле показали, героя поставили — замечаний об этом нет")

# ---------- фишки ----------
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g2]), hidden="1")
x("UPDATE vtt_tokens SET x = ? WHERE id = ?", (5000, g1))
j = chk()
ok(has(j, "За краем картинки 1 фишка") and has(j, "Спрятано от игроков: 1 фишка", "info"), "фишка за краем картинки и спрятанная фишка")
x("UPDATE vtt_tokens SET x = 420 WHERE id = ?", (g1,))

# ---------- двери ----------
d1 = J(gm, W, action="add", segs=json.dumps([[700, 140, 700, 210]]), kind="door")
ok(has(chk(), "1 дверь висит без стен рядом"), "дверь без стен рядом")
J(gm, W, action="add", segs=json.dumps([[700, 0, 700, 140]]), kind="wall")
ok(has(chk(), "висит без стен"), "стена только с одной стороны — дверь всё ещё висит")
J(gm, W, action="add", segs=json.dumps([[700, 210, 700, 980]]), kind="wall")
ok(not has(chk(), "висит без стен"), "стены с обеих сторон — замечания нет")
did = q("SELECT id FROM vtt_walls WHERE kind = 'door'")[0]["id"]
x("UPDATE vtt_walls SET door = 'locked' WHERE id = ?", (did,))
ok(has(chk(), "У 1 запертой двери нет Сложности"), "запертая дверь без Сложности")
x("UPDATE vtt_walls SET dc_pick = 15 WHERE id = ?", (did,))
ok(not has(chk(), "запертой"), "Сложность взлома задана")
x("UPDATE vtt_walls SET kind = 'secret', door = 'closed' WHERE id = ?", (did,))
ok(has(chk(), "У 1 тайной двери нет Сложности «заметить»"), "тайная дверь без Сложности «заметить»")
x("UPDATE vtt_walls SET dc_find = 14 WHERE id = ?", (did,))
ok(not has(chk(), "тайной"), "Сложность «заметить» задана")

# ---------- туман ----------
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
J(gm, f"/map/{mid}/fog", action="mode", mode="vision")
ok(has(chk(), "Туман «по зрению», а стен на поле нет"), "туман по зрению без стен")
J(gm, f"/map/{mid}/fog", action="mode", mode="none")
ok(has(chk(), "Тумана нет", "info") and chk()["counts"]["fog"] == "none", "без тумана: напоминание, что видна вся картинка")
x("UPDATE campaign_maps SET settings = json_set(settings, '$.pause', 1) WHERE id = ?", (mid,))
ok(has(chk(), "Пауза движения", "info"), "напоминание о паузе движения")
h = gm.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True)
ok('data-vtt-menu="check"' in h and "/check" in h, "в меню «⋯» поля — «Проверить поле»")
print("ALL OK")
