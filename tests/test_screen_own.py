"""Своё на ширме (turntables/screen_own.py): хоумрул строкой и свой раздел; «Вижу только я» не видно игрокам нигде —
ни в списке, ни по ссылке, ни на телевизоре; чужая кампания, общее, учебная, удаление."""
import json
from common import *  # noqa: F401,F403
import seed

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
x("INSERT INTO campaigns (number, name, status, created_at) VALUES (77, 'Другая', 'planned', '2026-01-01')")
other = q("SELECT id FROM campaigns WHERE number = 77")[0]["id"]


def save(id="", c=cid, rev=0, all="", force="", kind="", sec="", **f):
    return gm.post("/screen/own", data={"csrf_token": gm.t, "c": c, "id": id, "kind": kind, "sec": sec, "all": all, "force": force,
                                        "data": json.dumps([{"key": k, "text": v, "rev": rev} for k, v in f.items()])})


def rule(who, rid, c=cid):
    return who.get(f"/ref/rules/{rid}?frag=1&c={c}").get_data(as_text=True)


last = lambda: q("SELECT * FROM screen_own ORDER BY id DESC LIMIT 1")[0]

# ---------------------------------------------------------------- хоумрул строкой
ok(save(kind="rule", sec="rest", text="Долгий отдых — только в поселении.").status_code == 200, "хоумрул сохранён")
line = last()
html = rule(pl, "rest")
ok("Долгий отдых — только в поселении" in html and "ref-home-badge" in html, "игрок видит его вверху раздела с меткой «хоумрул»")
ok("data-scr-own" not in html, "но без карандаша")
ok(f'data-scr-own-id="{line["id"]}"' in rule(gm, "rest") and 'data-scr-own="rule"' in rule(gm, "rest"), "у Мастера — карандаш и «+ Хоумрул»")
ok("в поселении" not in rule(gm, "rest", other) and "в поселении" not in rule(gm, "travel"), "в другой кампании и другом разделе его нет")
ok("Долгий отдых — только в поселении" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "он и в рамке хоумрулов боковой ширмы")
save(id=line["id"], text="Секрет Мастера.", gm="1", sec="rest", rev=1)
ok("Секрет Мастера" in rule(gm, "rest") and "видите только вы" in rule(gm, "rest") and "Секрет Мастера" not in rule(pl, "rest"), "«Вижу только я»: игрокам не показан")
ok(save(id=line["id"], text="Опоздал.", rev=1).status_code == 409 and "Секрет Мастера" in rule(gm, "rest"), "опоздавшая правка не затирает свежую")
ok(save(kind="rule", sec="rest", text="  ").status_code == 422, "пустой не сохранить")
save(kind="rule", sec="travel", text="Для всех кампаний: ** жирно **.", all="1")
ok("Для всех кампаний" in rule(gm, "travel") and "Для всех кампаний" in rule(gm, "travel", other), "с галочкой — во всех кампаниях")

# ---------------------------------------------------------------- свой раздел
r = save(kind="sec", title="Мана вместо ячеек", lead="Как считать ману", grp="combat", icon="u-magic",
         text="**Сколько маны**\n| Уровень | Мана |\n| 1 | 4 |\n**Отдых**\n- Короткий возвращает {крит} половину.")
sec = last()
rid = f"own-{sec['id']}"
ok(r.get_json()["open"] == rid and "Мана вместо ячеек" in r.get_json()["list"], "раздел создан, список для боковой ширмы обновлён")
html = rule(pl, rid)
ok(html.count('class="rt-h"') == 2 and "<table" in html and "Мана вместо ячеек" in html, "подзаголовки и таблица на месте")
page = pl.get("/ref/rules").get_data(as_text=True)
ok("Мана вместо ячеек" in page and "Свой раздел" not in page, "игрок видит раздел в списке, но создать не может")
ok(page.index("Состояния и истощение") < page.index("Мана вместо ячеек") < page.index("Проверки и Сл"), "стоит в конце выбранной группы")
ok(rid in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "есть в боковой ширме")
ok(gm.get(f"/ref/rules/{rid}?c={other}").status_code == 404, "в другой кампании раздела нет")
ok(gm.get(f"/ref/rules/{rid}/print").status_code == 200, "печатается")
ok(gm.post("/ref/mark", data={"csrf_token": gm.t}).status_code < 500, "закладки не ломаются")
tv = lambda: gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": f"rules/{rid}"}, headers={"X-Requested-With": "fetch"})
ok(tv().status_code == 200 and "Сколько маны" in gm.get("/tv/frame").get_json()["html"], "показывается на телевизоре")
save(kind="rule", sec=rid, text="Хоумрул своего раздела.")
ok("Хоумрул своего раздела" in rule(pl, rid), "хоумрул можно добавить и в свой раздел")

save(id=sec["id"], title="Мана", lead="", grp="gm", icon="u-magic", text="Тайная мана.", gm="1", rev=1)
ok("Тайная мана" in rule(gm, rid), "раздел переписан")
ok(pl.get(f"/ref/rules/{rid}?c={cid}").status_code == 404 and "Мана" not in pl.get("/ref/rules").get_data(as_text=True), "«Вижу только я»: игроку — ни в списке, ни по ссылке")
ok(pl.get(f"/ref/rules/{rid}/print").status_code == 404, "ни в печати")
ok(tv().status_code == 400 and "Тайная мана" not in gm.get("/tv/frame").get_json()["html"], "ни на телевизоре")
was = gm.get(f"/screen/own?id={sec['id']}&c={cid}").get_json()
ok("Сколько маны" in was["versions"][0]["text"] and was["title"] == "Мана", "прежний текст раздела хранится")
ok(save(id=sec["id"], title="", text="Без имени", rev=2).status_code == 422, "без названия не сохранить")
save(id=sec["id"], icon="<svg>", rev=2)
ok(last()["icon"] != "<svg>" and q("SELECT icon FROM screen_own WHERE id=?", (sec["id"],))[0]["icon"] == "u-magic", "чужой значок не принимается")

# ---------------------------------------------------------------- «Что изменено» и права
html = rule(gm, "changes")
ok(all(t in html for t in ("Хоумрулы строкой", "Свои разделы", "Тайная мана", "Секрет Мастера", "Удалить")), "всё своё — в «Что изменено»")
ok(pl.get("/screen/own?kind=sec").status_code == 403 and pl.post("/screen/own", data={"csrf_token": pl.t}).status_code == 403
   and pl.post("/screen/own/drop", data={"csrf_token": pl.t, "id": sec["id"]}).status_code == 403, "игроку окно закрыто")
x("INSERT INTO campaigns (number, name, status, created_at, sandbox_user) VALUES (78, 'Учебная', 'planned', '2026-01-01', 1)")
box = q("SELECT id FROM campaigns WHERE number = 78")[0]["id"]
ok("Для всех кампаний" not in rule(gm, "travel", box) and gm.get(f"/screen/own?kind=sec&c={box}").status_code == 409, "учебная кампания — по книге")
ok(gm.get(f"/screen/own?id={sec['id']}&c={other}").status_code == 404, "своё чужой кампании отсюда не открыть")
j = gm.post("/screen/own/drop", data={"csrf_token": gm.t, "id": sec["id"], "c": cid}).get_json()
ok(j["gone"] and gm.get(f"/ref/rules/{rid}?c={cid}").status_code == 404, "раздел удалён")
ok(not q("SELECT 1 FROM screen_own WHERE sec = ?", (rid,)) and not q("SELECT 1 FROM screen_was WHERE key = ?", (f"own/{sec['id']}",)), "вместе с его хоумрулами и прежними текстами")
save(kind="rule", sec="rest", text="Другой кампании.", c=other)
gm.post(f"/campaign/{other}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM screen_own WHERE cid = ?", (other,)), "вместе с кампанией ушло и её своё")
print("ALL OK")
