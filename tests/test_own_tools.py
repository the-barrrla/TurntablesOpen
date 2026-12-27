"""Свои инструменты в разделе «Инструменты» справочника (turntables/homebrew.py, tool_uses.py): «Свой инструмент», «Изменить», метки,
свой музыкальный инструмент внутри общей записи, предложение игрока «ждёт Мастера» и удаление того, чем владеют герои."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import homebrew as HB
from turntables import inventory as I
from turntables import proficiencies as P

gm = seed.gm
pl, pl2 = client("pl", create=False), client("pl2", create=False)


def text(r):
    return r.get_data(as_text=True)


def save(url, v, c=gm):
    return c.post(url, data={"csrf_token": c.t, "data": json.dumps(v, ensure_ascii=False)})


def init(url):
    """Поля, с которыми открылась форма."""
    return json.loads(text(gm.get(url)).split('id="hb-init">', 1)[1].split("</script>", 1)[0])


def view(rid):
    return HB.view("item", HB.record("item", rid))


# ---- «Свой инструмент» в самом разделе
ok("/ref/tools/new" in text(gm.get("/ref/tools")) and "/ref/tools/new" not in text(pl.get("/ref/tools")), "«Свой инструмент» в разделе — только у Мастера")
f = init("/ref/tools/new")
ok(f["v"]["kind"] == "tool" and f["v"]["tool_group"] == "artisan" and f["itemSec"]["gear"] == "Инструмент", "форма сразу про инструмент")
ok("Свой инструмент" in text(gm.get("/ref/tools/new")), "заголовок формы — «Свой инструмент»")
r = save("/ref/tools/new", dict(f["v"], name="Инструменты костореза", cost="12 зм", weight=4, desc="Резцы, пилки и воск."))
bone = r.headers["Location"].rsplit("/", 1)[1]
ok(r.status_code == 302 and r.headers["Location"].endswith("/ref/tools/" + bone), "добавлено — открывается в «Инструментах»")
ok(P.index()["tool:" + bone]["group"] == "Ремесленные" and any(g["id"] == bone for g in I.EQUIPMENT["gear"]), "и во владениях, и в снаряжении")
t = text(gm.get("/ref/tools/" + bone))
ok(all(s in t for s in (f"/ref/tools/{bone}/edit", f"/ref/tools/{bone}/delete", "</svg> Своё</span>", "12 зм, 4 фнт.", "Резцы, пилки и воск.")), "в записи — «Изменить», «Удалить», цена, вес и описание")
t = text(pl.get("/ref/tools/" + bone))
ok("Резцы, пилки и воск." in t and "</svg> Своё</span>" in t and f"/ref/tools/{bone}/edit" not in t, "игрок читает, но не правит")
ok(pl.get(f"/ref/tools/{bone}/edit").status_code in (302, 403), "игроку правка закрыта")

# ---- правка своего и книжного
r = save(f"/ref/tools/{bone}/edit", dict(view(bone), name="Набор костореза", cost="15 зм"))
ok(r.headers["Location"].endswith("/ref/tools/" + bone) and P.index()["tool:" + bone]["name"] == "Набор костореза", "своё правится прямо из раздела")
ok("/ref/tools/thieves-tools/edit" in text(gm.get("/ref/tools/thieves-tools")), "у книжного инструмента тоже есть «Изменить»")
save("/ref/tools/thieves-tools/edit", dict(view("thieves-tools"), desc="Отмычки в кожаном чехле."))
t = text(pl.get("/ref/tools/thieves-tools"))
ok("Отмычки в кожаном чехле." in t and "Изменено Мастером" in t, "правка описания видна игрокам")
gm.post("/ref/tools/thieves-tools/reset", data={"csrf_token": gm.t})
ok("Отмычки в кожаном чехле." not in text(gm.get("/ref/tools/thieves-tools")) and not q("SELECT 1 FROM ref_edits WHERE rid = 'thieves-tools'"), "«Сбросить всё» возвращает книжное")
ok(gm.get("/ref/tools/rope-hempen/edit").status_code == 404 and gm.get("/ref/tools/music/edit").status_code == 404, "не инструмент и общая запись так не правятся")

# ---- свой музыкальный — внутри общей записи, но виден сам
r = save("/ref/tools/new", dict(f["v"], name="Стеклянная гармоника", tool_group="music", desc="Поёт от мокрых пальцев."))
harp = r.headers["Location"].rsplit("/", 1)[1]
t = text(gm.get("/ref/tools"))
ok(f"/ref/tools/{harp}" in t and "Стеклянная гармоника" in t, "свой музыкальный инструмент — строкой в списке")
t = text(gm.get("/ref/tools/" + harp))
ok(all(s in t for s in ("Поёт от мокрых пальцев.", f"/ref/tools/{harp}/edit", 'href="/ref/tools/music"', "Опознать мелодию")), "запись: описание, «Изменить», дела и ссылка на общую")
ok("data-tlu-pen" not in t and "data-tlu-pen" in text(gm.get("/ref/tools/music")), "общие дела правятся в общей записи")
ok("Стеклянная гармоника" in text(gm.get("/ref/tools/music")), "и в перечне общей записи она есть")

# ---- сменили вид: в «Инструментах» записи больше нет
r = save(f"/ref/tools/{harp}/edit", dict(view(harp), kind="gear"))
ok(r.headers["Location"].endswith("/ref/gear/" + harp) and gm.get("/ref/tools/" + harp).status_code == 404, "стало снаряжением — открывается в снаряжении")

# ---- предложение игрока из файла LSS
with A.app.test_request_context():
    db = A.get_db()
    uid = {u: db.execute("SELECT id FROM users WHERE username = ?", (u,)).fetchone()["id"] for u in ("pl", "pl2")}
    offer, _ = HB.add_new(db, "item", {"section": "gear", "kind": "tool", "tool_group": "artisan", "name": "Набор часовщика"}, uid["pl"], "offer", "Из файла LSS")
    tune, _ = HB.add_new(db, "item", {"section": "gear", "kind": "tool", "tool_group": "music", "name": "Поющая пила"}, uid["pl"], "offer", "Из файла LSS")
    db.commit()
    HB.sync(db)
for rid, name in ((offer, "Набор часовщика"), (tune, "Поющая пила")):
    ok(name in text(gm.get("/ref/tools")) and "ждёт Мастера" in text(gm.get("/ref/tools")) and f"/ref/tools/{rid}/accept" in text(gm.get("/ref/tools/" + rid)), f"Мастер видит предложение и «Принять»: {name}")
    ok(name in text(pl.get("/ref/tools")), "автор своё предложение видит")
    ok(name not in text(pl2.get("/ref/tools")) and pl2.get("/ref/tools/" + rid).status_code == 404 and name not in text(pl2.get("/ref/tools/music")), "другой игрок — нет")
ok(pl2.get("/tools/" + offer).status_code == 404, "и окном инструмента его не открыть")
gm.post(f"/ref/tools/{offer}/accept", data={"csrf_token": gm.t})
ok("Набор часовщика" in text(pl2.get("/ref/tools")), "принято — видят все")

# ---- удаление: предупреждает, чьё это
torin = q("SELECT id, data FROM characters WHERE name = 'Торин'")[0]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(dict(json.loads(torin["data"]), proficiency_ids=["tool:" + bone]), ensure_ascii=False), torin["id"]))
t = text(gm.get("/ref/tools/" + bone))
ok("Это есть у героев: Торин — владение у них пропадёт." in t, "перед удалением видно, кто владеет")
r = gm.post(f"/ref/tools/{bone}/delete", data={"csrf_token": gm.t})
ok(r.headers["Location"].endswith("/ref/tools") and "tool:" + bone not in P.index(), "удалено — назад к списку")
ok(gm.get(f"/character/{torin['id']}").status_code == 200, "лист героя после удаления открывается")

print("ALL OK")
