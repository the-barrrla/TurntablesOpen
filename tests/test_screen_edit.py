"""Карандаш на ширме (turntables/screen_edit.py): правка действует везде и только там, где должна; прежние тексты, сброс,
одновременная правка, «Что изменено», учебная кампания; игроки карандашей не видят."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import rules_screen as RS
from turntables import screen_edit as SE

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
x("INSERT INTO campaigns (number, name, status, created_at) VALUES (77, 'Другая', 'planned', '2026-01-01')")
other = q("SELECT id FROM campaigns WHERE number = 77")[0]["id"]


def window(key, c=cid):
    return gm.get(f"/screen/text?key={key}&c={c}").get_json()


def field(key, c=cid):
    return next(f for f in window(key, c)["fields"] if f["key"] == key)


def save(key, text, c=cid, rev=None, **more):
    rev = field(key, c)["rev"] if rev is None else rev
    return gm.post("/screen/text", data={"csrf_token": gm.t, "c": c, "data": json.dumps([{"key": key, "text": text, "rev": rev}]), **more})


def rule(who, rid, c=cid):
    return who.get(f"/ref/rules/{rid}?frag=1&c={c}").get_data(as_text=True)


# ---------------------------------------------------------------- разметка кусков
ok(all(p["title"] for s in RS.SECTIONS for p in s["parts"]), "у каждого куска есть имя")
ok(len({p["key"] for s in RS.SECTIONS for p in s["parts"]}) == sum(len(s["parts"]) for s in RS.SECTIONS), "имена кусков не повторяются")
ok("[[" not in "".join(s["body"] for s in RS.SECTIONS), "служебных меток в тексте нет")
ok("{" not in "".join(RS.section(s["id"])["body"] for s in RS.SECTIONS), "все вставки заменены")
ok(all(RS.site_text(k) is not None for k in list(SE.RELATED) + list(SE.NOTES)), "пояснения и связи — о живых кусках")
ok(all("term/" + t in RS.SITE for t in SE.PIECE_OF), "связанные подсказки существуют")
ok("особенность." in RS.text("combat/turn") and "особенность. \n" not in RS.text("combat/turn"), "выключенная вставка не оставляет пробела")
ok("зелье лечения" in RS.text("combat/turn", {"combat": {"potion_bonus": True}}), "включённая — показывает правило")

# ---------------------------------------------------------------- кто видит карандаш
html = rule(gm, "travel")
ok('data-scr-edit="travel/nav"' in html, "у Мастера карандаш рядом с подзаголовком")
ok('data-scr-edit="downtime/life"' not in rule(gm, "downtime"), "у таблицы, которую собирает сайт, карандаша нет")
html = rule(pl, "travel")
ok("data-scr-edit" not in html and "data-scr-rec" not in html, "у игрока карандаша нет")
ok(pl.get("/screen/text?key=travel/nav").status_code == 403, "окно игроку закрыто")
ok(pl.post("/screen/text", data={"csrf_token": pl.t, "data": "[]"}).status_code == 403, "и запись тоже")
ok(gm.get("/screen/text?key=travel/nope").status_code == 404, "неизвестный кусок — 404")

# ---------------------------------------------------------------- правка одной кампании
w = window("travel/nav")
ok(w["title"] == "Навигация" and w["where"] == "Ширма, «Путешествие»" and "не бросает" in w["note"], "окно говорит, что за текст и считает ли по нему сайт")
r = save("travel/nav", "Следопыт ведёт без проверки.\r\n\r\n| Где | Сл |\n| Лес | 12 |  ")
ok(r.status_code == 200 and r.get_json()["changed"] == 1, "сохранено")
ok(q("SELECT text FROM screen_texts")[0]["text"] == "Следопыт ведёт без проверки.\n| Где | Сл |\n| Лес | 12 |", "пустые строки и хвосты убраны")
html = rule(gm, "travel")
ok("Следопыт ведёт" in html and ">изменено</span>" in html, "на ширме новый текст с пометкой для Мастера")
html = rule(pl, "travel")
ok("Следопыт ведёт" in html and ">изменено</span>" not in html, "игрок видит новый текст без пометки")
ok("Следопыт ведёт" not in rule(gm, "travel", other), "другая кампания — по-прежнему")

# ---------------------------------------------------------------- для всех кампаний
save("travel/nav", "Общий текст.", all="1")
ok("Общий текст" in rule(gm, "travel") and "Общий текст" in rule(gm, "travel", other), "галочка — текст во всех кампаниях")
ok([r["cid"] for r in q("SELECT cid FROM screen_texts WHERE key='travel/nav'")] == [0], "своего текста у этой кампании больше нет")
save("travel/nav", "Текст другой.", c=other)
ok("Текст другой" in rule(gm, "travel", other) and "Общий текст" in rule(gm, "travel"), "своя правка кампании сильнее общей")
save("travel/nav", "Общий текст 2.", all="1")
ok("Текст другой" in rule(gm, "travel", other), "новый общий текст чужую правку не трогает")
save("travel/nav", "Общий текст 2.", c=other)
ok(not q("SELECT 1 FROM screen_texts WHERE cid = ?", (other,)), "совпал с общим — своя правка снята")
save("travel/nav", RS.site_text("travel/nav"))
ok("Проводник бросает" in rule(gm, "travel") and "Общий текст 2" in rule(gm, "travel", other), "в одной кампании можно вернуть текст книги поверх общего")
ok(">изменено</span>" not in rule(gm, "travel"), "и он уже не «ваш»")
save("travel/nav", RS.site_text("travel/nav"), all="1")
ok(not q("SELECT 1 FROM screen_texts"), "вернули текст сайта для всех — правок нет")

# ---------------------------------------------------------------- прежние тексты
for i in range(14):
    save("cover/main", f"Версия {i}.")
v = [x["text"] for x in window("cover/main")["versions"]]
ok(len(v) == 10 and v[0] == "Версия 12.", "хранятся десять прежних, свежие первыми")

# ---------------------------------------------------------------- две правки сразу
rev = field("cover/main")["rev"]
save("cover/main", "Первый успел.", rev=rev)
r = save("cover/main", "Второй опоздал.", rev=rev)
ok(r.status_code == 409 and r.get_json()["late"][0]["value"] == "Первый успел.", "опоздавшему — предупреждение и свежий текст")
ok("Первый успел" in rule(gm, "cover"), "и ничего не затёрто")
ok(save("cover/main", "Второй настоял.", rev=rev, force="1").status_code == 200 and "Второй настоял" in rule(gm, "cover"), "«Оставить мой» — записывает")

# ---------------------------------------------------------------- состояния, истощение, подсказки
save("cond/prone", "Лежит и ворчит.")
ok("Лежит и ворчит" in rule(gm, "conditions"), "состояние — в таблице ширмы")
ok("Лежит и ворчит" in gm.get(f"/ref/conditions/prone?c={cid}").get_data(as_text=True), "в справочнике")
terms = {t["id"]: t["text"] for t in gm.get(f"/ref/glossary.json?c={cid}").get_json()["terms"]}
ok(terms["cond-prone"] == "Лежит и ворчит.", "в подсказке к слову")
with A.app.test_request_context():
    st = {"conditions": [{"key": "prone", "rounds": None}]}
    ok(A.condition_view(st, cid)[0]["desc"] == "Лежит и ворчит." and A.condition_view(st, other)[0]["desc"] != "Лежит и ворчит.", "в трекере — по кампании героя")
    ok(A.conds_for(cid)["exhaustion_levels"][1] == A.dnd_data.EXHAUSTION[1], "истощение без правок — по книге")
save("exh/1", "Помеха на всё подряд.")
with A.app.test_request_context():
    ok(A.conds_for(cid)["exhaustion_levels"][1] == "Помеха на всё подряд.", "уровень истощения — в трекере")
terms = {t["id"]: t["text"] for t in gm.get(f"/ref/glossary.json?c={cid}").get_json()["terms"]}
ok("1 — помеха на всё подряд" in terms["cond-exhaustion"], "и в подсказке: текст один на всех")
w = window("term/cover")
ok([f["key"] for f in w["fields"]] == ["term/cover", "cover/main"], "у подсказки в окне и раздел о том же")
ok([f["key"] for f in window("cond/prone")["fields"]] == ["cond/prone", "condfull/prone"], "у состояния — кратко и полностью")
a, b = [gm.get(f"/ref/rules/cover?c={c}").get_data(as_text=True).split("glossary.json?")[1][:14] for c in (cid, other)]
ok(a != b, "у кампаний с разными текстами разный адрес подсказок")

# ---------------------------------------------------------------- «Что изменено»
html = gm.get(f"/ref/rules/changes?frag=1&c={cid}").get_data(as_text=True)
ok(all(t in html for t in ("Лежит и ворчит", "Помеха на всё подряд", "Второй настоял", "Сбросить")), "список всех правок")
ok(pl.get(f"/ref/rules/changes?c={cid}").status_code == 404, "игроку его нет")
ok("Что изменено" not in pl.get("/ref/rules").get_data(as_text=True) and "Что изменено" in gm.get("/ref/rules").get_data(as_text=True), "ссылка — только у Мастера")
ok(gm.post("/screen/drop", data={"csrf_token": gm.t, "key": "cond/prone", "cid": cid, "c": cid}).get_json()["changed"] == 2, "«Сбросить» из списка")
ok("Лежит и ворчит" not in rule(gm, "conditions"), "текст сайта вернулся")
ok(window("cond/prone")["versions"][0]["text"] == "Лежит и ворчит.", "сброшенный текст остался среди прежних")
x("UPDATE screen_texts SET base = 'старый' WHERE key = 'cover/main'")
ok("сайт обновил свой текст" in rule(gm, "cover") and field("cover/main")["fresh"], "сайт обновил текст — видно на ширме и в окне")
x("INSERT INTO screen_texts (key, cid, text) VALUES ('travel/gone', ?, 'Текст-сирота')", (cid,))
html = gm.get(f"/ref/rules/changes?frag=1&c={cid}").get_data(as_text=True)
ok("Текста больше нет на сайте" in html and "Текст-сирота" in html, "правка пропавшего куска не теряется")
ok(gm.get(f"/ref/rules/travel?c={cid}").status_code == 200, "и ширму не ломает")

# ---------------------------------------------------------------- учебная кампания
save("cover/main", "Для всех.", all="1")
x("INSERT INTO campaigns (number, name, status, created_at, sandbox_user) VALUES (78, 'Учебная', 'planned', '2026-01-01', 1)")
box = q("SELECT id FROM campaigns WHERE number = 78")[0]["id"]
html = rule(gm, "cover", box)
ok("Для всех." not in html and "data-scr-edit" not in html, "учебная кампания всегда по книге")
ok(gm.get(f"/screen/text?key=cover/main&c={box}").status_code == 409, "и карандаш в ней не открыть")

# ---------------------------------------------------------------- опасный текст
save("cover/main", "<script>alert(1)</script> **жирно**")
html = rule(pl, "cover")
ok("<script>alert" not in html and "<b>жирно</b>" in html, "разметка сайта работает, чужая — нет")

# ---------------------------------------------------------------- кампанию удалили
save("cover/main", "Другой кампании.", c=other)
gm.post(f"/campaign/{other}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM screen_texts WHERE cid = ?", (other,)), "вместе с кампанией ушли и её правки")
print("ALL OK")
