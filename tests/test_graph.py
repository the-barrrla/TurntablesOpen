"""Граф статей на главной вики (turntables/graph.py): данные, тайное для игроков, кэш и ETag, место на странице."""
from common import *
import seed  # noqa: F401

gm = client("gm", admin=True, create=False)
pl = client("pl_graph")
x("UPDATE users SET tutorial_seen = 1")


def art(title, content, cat="История", secret=0, kind=""):
    x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at, kind) VALUES (?,?,?,?,?,?,?,?)",
      (title, A.key_of(title), cat, content, secret, A.now(), A.now(), kind))


def graph(c):
    r = c.get("/wiki-graph.json")
    assert r.status_code == 200, r.status_code
    d = r.get_json()
    names = [n[0] for n in d["n"]]
    pairs = {frozenset((names[d["e"][i]], names[d["e"][i + 1]])) for i in range(0, len(d["e"]), 2)}
    return d, names, pairs, r


art("Мельница", "---\naliases: [Старая мельница]\n---\nНа реке [[Река]].", cat="География")
art("Река", "Течёт к [[Мельница#Плотина|плотине]] и к [[Нет такой]].", cat="География")
art("Мельник", "Живёт у [[Старая мельница|мельницы]]. %%Тайно служит [[Культ]]%%\n\n> [!secret]\n> Брат [[Барон]]", cat="Фракции и NPC")
art("Культ", "Тайный культ.", cat="Пантеон", secret=1)
art("Барон", "Правит землями у [[Река|реки]].", cat="Фракции и NPC")
art("Одиночка", "Без ссылок.")

d, names, pairs, r = graph(gm)
ok(set(d) == {"n", "c", "e", "v"} and r.mimetype == "application/json", "данные графа")
ok({"Мельница", "Река", "Мельник", "Культ", "Барон", "Одиночка"} <= set(names), "все статьи — точки, и без ссылок тоже")
ok(frozenset(("Мельница", "Река")) in pairs, "ссылка — линия; взаимные ссылки — одна линия")
ok(len([p for p in pairs if p == frozenset(("Мельница", "Река"))]) == 1 and len(d["e"]) % 2 == 0, "без повторов")
ok(frozenset(("Мельник", "Мельница")) in pairs, "ссылка на псевдоним ведёт к статье")
ok(frozenset(("Мельник", "Культ")) in pairs and frozenset(("Мельник", "Барон")) in pairs, "Мастер видит и тайные связи")
ok(not any("Нет такой" in p for p in pairs), "ссылки на ненаписанные статьи — без линий")
cats = {c[0]: c[1] for c in d["c"]}
ok(cats.get("География") == "var(--green)" and "Без раздела" in cats or "История" in cats, "разделы с цветами")

d, names, pairs, _ = graph(pl)
ok("Культ" not in names and "Мельник" in names, "игрок: без скрытых статей")
ok(frozenset(("Мельник", "Барон")) not in pairs, "игрок: без связей из тайного текста")
ok(frozenset(("Мельник", "Мельница")) in pairs and frozenset(("Барон", "Река")) in pairs, "игрок: открытые связи на месте")
ok(not any("Культ" in str(c) for c in d["n"]), "игрок: названия скрытых статей не уходят")

r1 = gm.get("/wiki-graph.json")
r2 = gm.get("/wiki-graph.json", headers={"If-None-Match": r1.headers["ETag"]})
ok(r2.status_code == 304 and not r2.data, "без изменений — пустой ответ 304")
ok(r1.headers["ETag"] != pl.get("/wiki-graph.json").headers["ETag"], "у Мастера и игрока — разные версии")
art("Новая", "[[Одиночка]]")
r3 = gm.get("/wiki-graph.json", headers={"If-None-Match": r1.headers["ETag"]})
ok(r3.status_code == 200 and frozenset(("Новая", "Одиночка")) in graph(gm)[2], "новая статья — граф пересчитан")
ok(pl.get("/wiki-graph.json?as=player").status_code == 200, "игрок не обходит ограничения параметром")
ok(A.app.test_client().get("/wiki-graph.json").status_code in (302, 401), "без входа — нельзя")

h = gm.get("/wiki").get_data(as_text=True)
ok("data-wiki-graph" in h and "wiki-graph.js" in h and "Связи статей" in h, "граф на главной вики")
ok(h.index("data-wiki-graph") < h.index("wk-recent-below"), "недавние правки — ниже графа")
ok(h.split("wk-recent-below", 1)[1].count('<li style="--tone') == 6, "недавних правок — шесть")
ok("wk-recent-only" not in h, "отдельного списка вместо графа нет")
x("DELETE FROM articles WHERE title != 'Одиночка'")
h = gm.get("/wiki").get_data(as_text=True)
ok("data-wiki-graph" not in h and "wk-recent-only" in h and "Одиночка" in h, "статья одна — вместо графа недавние правки")
print("ALL OK")
