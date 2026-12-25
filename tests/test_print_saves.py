"""Печатный лист: спасброски — те же, что на листе героя: с кольцом и плащом защиты, пока они надеты и настроены."""
import json
import re
from werkzeug.datastructures import MultiDict
from common import *
import seed
from turntables import dnd_data as D
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
I = A.inventory
AB = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}


def give(chid, name, **more):
    """Вещь из справочника — надета и настроена (more — что поменять: attuned=False, equipped=False)."""
    form = I.catalog_form(name)
    nm, kind, qty, weight, data = I.clean_item(MultiDict({**form, "props": list(form.get("props") or [])}))
    data["equipped"], data["attuned"] = True, bool(data.get("attunement"))
    data.update(more)
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, 1, ?, ?, 0, ?)",
             (chid, nm, kind, weight, json.dumps(data, ensure_ascii=False), A.now()))


def paper(chid, who=pl):
    """Спасброски печатного листа: {название: «+7»}."""
    r = who.get(f"/character/{chid}/print")
    html = r.get_data(as_text=True)
    r.close()
    box = re.search(r'Спасброски.*?<ul class="rows"[^>]*>(.*?)</ul>', html, re.S).group(1)
    return dict((name, n) for n, name in re.findall(r"<b>([^<]+)</b><span>([^<]+)</span>", box))


def sheet(chid):
    """Те же спасброски на листе героя (окно проверок)."""
    with A.app.test_request_context():
        ch = A.load_characters("c.id = ?", (chid,), everyone=True)[0]
        return {r["short"]: r["bonus"] for _, rows in A.check_sheet(ch)["groups"] for r in rows if r["key"].startswith("sv:")}


def calc(chid):
    with A.app.test_request_context():
        return {s["name"]: s["bonus_n"] for s in A.load_characters("c.id = ?", (chid,), everyone=True)[0]["calc"]["saves"]}


f = seed.char("Рагнар", seed.uid["pl"], {"class": "fighter", "subclass": "champion", "level": 5, "abilities_base": AB})
base = calc(f)
ok(len(base) == 6 and paper(f) == sheet(f) == {n: D.fmt_mod(v) for n, v in base.items()}, f"без вещей печать, лист и расчёт сходятся: {paper(f)}")

ring = give(f, "Кольцо защиты")
ok(paper(f) == {n: D.fmt_mod(v + 1) for n, v in base.items()}, f"кольцо защиты: на печати все шесть спасбросков на 1 больше: {paper(f)}")
ok(paper(f) == sheet(f) == paper(f, gm), f"печать — как на листе, у игрока и у Мастера: лист {sheet(f)}")

cloak = give(f, "Плащ защиты")
ok(paper(f) == sheet(f) == {n: D.fmt_mod(v + 2) for n, v in base.items()}, f"кольцо и плащ складываются: {paper(f)}")

x("UPDATE items SET data = json_set(data, '$.attuned', json('false')) WHERE id = ?", (cloak,))
ok(paper(f) == sheet(f) == {n: D.fmt_mod(v + 1) for n, v in base.items()}, f"плащ без настройки не считается: {paper(f)}")
x("UPDATE items SET data = json_set(data, '$.equipped', json('false')) WHERE id = ?", (ring,))
ok(paper(f) == sheet(f) == {n: D.fmt_mod(v) for n, v in base.items()}, f"снятое кольцо не считается: {paper(f)}")

# аура паладина сидит в самом расчёте — второй раз не прибавляется
p = seed.char("Свет", seed.uid["pl"], {"class": "paladin", "subclass": "devotion", "level": 6, "abilities_base": {"str": 15, "dex": 10, "con": 13, "int": 8, "wis": 12, "cha": 15}})
ok(paper(p) == sheet(p) == {n: D.fmt_mod(v) for n, v in calc(p).items()}, f"паладин 6: аура защиты на печати один раз: {paper(p)}")
give(p, "Кольцо защиты")
ok(paper(p) == sheet(p) == {n: D.fmt_mod(v + 1) for n, v in calc(p).items()}, f"паладин с кольцом: аура и кольцо вместе: {paper(p)}")

# временное на бумагу не идёт: «Замедление» на листе даёт −2 к спасброскам Ловкости, на печати — обычное число
with A.app.test_request_context():
    st = A.load_char_state(f)
    st["ac_effects"] = [{"key": "slow", "value": -2, "rounds": 10, "source": ""}]
    A.save_char_state(f, st)
    A.get_db().commit()
ok(sheet(f)["Ловкость"] == D.fmt_mod(base["Ловкость"] - 2), f"«Замедление»: на листе спасбросок Ловкости на 2 меньше: {sheet(f)['Ловкость']}")
ok(paper(f) == {n: D.fmt_mod(v) for n, v in base.items()}, f"на бумаге — постоянное число: {paper(f)}")
print("ALL OK")
