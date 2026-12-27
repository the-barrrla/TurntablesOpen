"""Карточки ловушек на ширме (turntables/screen_traps.py): правка готовой, своя, скрыть и вернуть, для всех кампаний, опоздавшая
правка, «Что изменено»; игроки ловушек не видят нигде: ни в разделе, ни на телевизоре, ни в печати."""
import html as H
import json
import re

from common import *  # noqa: F401,F403
import seed
from werkzeug.datastructures import MultiDict

from turntables import rule_nums as RN
from turntables import screen_traps as ST
from turntables import trap_rules as TR

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
x("INSERT INTO campaigns (number, name, status, created_at) VALUES (77, 'Другая', 'planned', '2026-01-01')")
other = q("SELECT id FROM campaigns WHERE number = 77")[0]["id"]


def page(who=gm, c=cid, rid="traps"):
    return H.unescape(who.get(f"/ref/rules/{rid}?frag=1&c={c}").get_data(as_text=True))


def dlg(key, c=cid, **kw):
    return gm.get("/screen/trap", query_string=dict(id=key, c=c, **kw))


def fields(html):
    """Поля окна, как их отправит браузер."""
    html, out = html.replace("\n", " "), {}
    for tag in re.findall(r"<input[^>]*>", html):
        name, val = re.search(r'name="(\w+)"', tag), re.search(r'value="([^"]*)"', tag)
        if name and ("checkbox" not in tag or " checked" in tag):
            out[name[1]] = H.unescape(val[1]) if val else ""
    for name, body in re.findall(r'<select name="(\w+)">(.*?)</select>', html):
        out[name] = (re.search(r'value="([^"]*)" selected', body) or re.search(r'value="([^"]*)"', body))[1]
    for name, body in re.findall(r'<textarea name="(\w+)"[^>]*>(.*?)</textarea>', html):
        out[name] = H.unescape(body)
    return out


def save(key, c=cid, kind="", all="", force="", rev=None, **f):
    data = fields(dlg(key, c, kind=kind).get_data(as_text=True))
    data.update(csrf_token=gm.t, c=c, all=all, force=force, **f)
    if rev is not None:
        data["rev"] = rev
    return gm.post("/screen/trap", data=data)


act = lambda what, key, c=cid, **kw: gm.post("/screen/trap/act", data=dict(csrf_token=gm.t, act=what, id=key, c=c, **kw))
rows = lambda: q("SELECT * FROM screen_traps")

# ---------------------------------------------------------------- готовые карточки
P = page()
ok(all(d["name"] in P for d in ST.SITE.values()) and "Анализ Сл 20" in P and "1 колющего + 2к10 ядом; при успехе весь урон" in P, "все карточки сайта на месте, числа — из полей")
ok("10 фт." in P and "1к6 дробящего" in P and "без спасброска" not in P, "у ямы — глубина и падение")
for k, d in ST.SITE.items():
    ok(ST.clean(MultiDict({f: str(d[f]) for f in ST.EMPTY}), d["kind"]) == ({f: d[f] for f in ST.EMPTY}, ""), f"«{d['name']}»: поля проходят проверку без изменений")
    ok(len(TR.effect(d, RN.BOOK)) <= 300 and len(d["see"]) <= 600, f"«{d['name']}»: помещается в поля сцены и поля")
ok(ST.DC_BOOK == {"nuis": "10–11", "risk": "12–15", "dead": "16–20"} and ST.advice("risk", 3).endswith("урон для героев 1–4 уровня — 2к10.") and "10к10 (5–10 ур.)" in ST.advice("dead", 0),
   "совет книги берётся из таблиц раздела")

# ---------------------------------------------------------------- правка готовой
ok(save("pit").status_code == 200 and not rows(), "сохранили без изменений — правки нет")
ok(save("pit", depth="30", name="Глубокая яма").status_code == 200, "яма поправлена")
P = page()
ok("Глубокая яма" in P and "3к6 дробящего" in P and "Яма с крышкой" not in P and ">изменено</span>" in P, "на ширме — новая, падение пересчитано")
ok("Яма с крышкой" in page(c=other) and "Глубокая яма" not in page(c=other), "в другой кампании — как на сайте")
rev = fields(dlg("pit").get_data(as_text=True))["rev"]
save("pit", depth="40")
ok(save("pit", rev=rev, name="Опоздал").status_code == 409 and "Опоздал" not in page(), "опоздавшая правка не затирает свежую")
ok(save("pit", rev=rev, name="Опоздал", force="1").status_code == 200 and "Опоздал" in page(), "«Заменить» — затирает")
ok(act("reset", "pit").status_code == 200 and "Яма с крышкой" in page() and not rows(), "«Сбросить» возвращает карточку сайта")
for bad, why in (({"name": " "}, "название"), ({"dmg": "много"}, "2к10"), ({"ab": "dex", "save_dc": ""}, "Сл спасброска")):
    r = save("pit", **bad)
    ok(r.status_code == 422 and why in r.get_json()["error"], f"ошибка в поле: {why}")
save("ball", dmg="4d10 + 2")
ok("4к10+2 дробящего" in page(), "«4d10 + 2» понято как 4к10+2")

# ---------------------------------------------------------------- для всех кампаний
save("ball", all="1", dmg="6к10")
ok("6к10 дробящего" in page() and "6к10 дробящего" in page(c=other) and len(rows()) == 1, "с галочкой — везде, правка кампании ушла")
save("ball", c=other, dmg="8к10")
ok("8к10 дробящего" in page(c=other) and "6к10 дробящего" in page(), "поверх общей — своя у кампании")
ok("здесь действует карточка этой кампании" in page(c=other, rid="changes"), "общая помечена: здесь действует другая")
act("reset", "ball", c=other, cid=other)
ok("6к10 дробящего" in page(c=other), "сброс правки кампании возвращает общую")
act("reset", "ball", cid=0)
ok("10к10 дробящего" in page() and not rows(), "сброс общей — карточку сайта")

# ---------------------------------------------------------------- скрыть и вернуть
act("hide", "walls")
P = page()
ok("Сходящиеся стены" not in P.split("Скрыты:")[0] and 'data-trap-act="show"' in P and "Сходящиеся стены" in page(c=other).split("Скрыты:")[0], "скрыта в этой кампании, внизу — «вернуть»")
save("net", text="Сеть с крючьями.")
act("hide", "net", all="1")
ok("Сеть с крючьями" not in page() and "Падающая сеть" not in page(c=other).split("Скрыты:")[0], "скрыта для всех")
act("show", "net")
ok("Сеть с крючьями" in page(), "вернули — правка на месте")
C = page(rid="changes")
ok("Ловушки и опасности" in C and "Скрыта: на ширме её нет." in C and "Падающая сеть" in C, "«Что изменено»: поправленная и скрытая")
act("show", "walls"); act("reset", "net")
ok(not rows() and "Ловушки и опасности" not in page(rid="changes"), "всё вернули — список пуст")
ok(act("show", "walls").status_code == 404 and act("drop", "walls").status_code == 404 and act("reset", "zzz").status_code == 404, "лишние действия не проходят")

# ---------------------------------------------------------------- своя
r = save("new", kind="trap", name="Гнилой мостик", dc="13", ab="dex", save_dc="12", dmg="2к6", dt="bludg", see="Доски темнее.", text="Доски держат одного.")
key = f"own-{rows()[0]['id']}"
P = page()
ok(r.status_code == 200 and r.get_json()["changed"] == 1 and P.index("Гнилой мостик") < P.index("Яма с крышкой") and ">своё</span>" in P, "своя — первой, с меткой")
ok("Гнилой мостик" not in page(c=other) and dlg(key, other).status_code == 404, "в другой кампании её нет")
put = json.loads(re.search(r'data-trap-scene="(.*?)">', gm.get(f"/ref/rules/traps?frag=1&c={cid}").get_data(as_text=True))[1].replace("&#34;", '"').replace("&#39;", "'"))
ok(put["title"] == "Гнилой мостик" and put["dt"] == "дробящий" and put["text"] == "Доски темнее." and put["note"] == "Доски держат одного.", "«В сцену»: поля формы «Скрытое в сцене»")
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "add", **{k: v or "" for k, v in put.items()}})
s = json.loads(q("SELECT data FROM scene_secrets ORDER BY id DESC LIMIT 1")[0]["data"])
ok((s["title"], s["dmg"], s["save_dc"], s["ab"], s["kind"]) == ("Гнилой мостик", "2к6", 12, "dex", "trap"), "и сцена их принимает")
save(key, name="Гнилой мост", all="1")
ok("Гнилой мост" in page(c=other) and len(rows()) == 1, "своя для всех кампаний")
save("new", kind="hazard", name="Едкий туман", ab="none", dmg="1к4", dt="acid")
P = page()
ok(P.index("Опасности") < P.index("Едкий туман") < P.index("Бурая плесень"), "своя опасность — в своей группе")
ok(act("drop", key).status_code == 200 and "Гнилой мост" not in page(), "удалена")
x("INSERT INTO screen_traps (cid, base, kind, data, updated_at) VALUES (?, 'gone', 'trap', ?, '')", (cid, json.dumps({"name": "Старая"})))
ok("Такой карточки на сайте больше нет" in page(rid="changes") and "Старая" not in page() and act("reset", "gone").status_code == 200, "правка пропавшей карточки видна в списке и удаляется")

# ---------------------------------------------------------------- кто видит
ok(pl.get(f"/ref/rules/traps?c={cid}").status_code == 404 and pl.get("/screen/trap?id=pit").status_code in (302, 403) and "Едкий туман" not in page(pl, rid="hp"), "игроку раздел и окно закрыты")
ok("Ловушки и опасности" not in pl.get("/ref/rules").get_data(as_text=True) and "screen-traps" not in pl.get("/ref/rules").get_data(as_text=True), "и в списке их нет")
ok(pl.get("/ref/rules/traps/print").status_code == 404, "игрок не распечатает")
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": "rules/traps"}, headers={"X-Requested-With": "fetch"})
ok("Едкий туман" not in str(gm.get("/tv/frame").get_json()) and "Яма с крышкой" not in str(gm.get("/tv/frame").get_json()), "на телевизоре — тоже")
paper = gm.get("/ref/rules/traps/print").get_data(as_text=True)
ok("Едкий туман" in paper and "data-trap-" not in paper, "на бумаге у Мастера — без кнопок")
x("UPDATE campaigns SET sandbox_user = 1 WHERE id = ?", (other,))
ok("Едкий туман" not in page(c=other) and "data-trap-edit" not in page(c=other), "учебная кампания — по книге, без правки")
x("UPDATE campaigns SET sandbox_user = NULL WHERE id = ?", (other,))
save("pit", c=other, depth="50")
with A.app.app_context():
    ST.forget_campaign(A.get_db(), other); A.get_db().commit()
ok(all(r["cid"] != other for r in rows()), "кампанию удалили — её правки тоже")
print("ALL OK")
