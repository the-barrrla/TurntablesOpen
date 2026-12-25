"""Общее для проверок «инструменты у ломаемого предмета» (test_break_*.py): отряд, оружие, предметы, удары, поиск слабого места."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
tv = tv_client(gm)
URL, PARTY, ACT = f"/campaign/{cid}/breakable", f"/campaign/{cid}/party", f"/campaign/{cid}/action"
AB = {"str": 14, "dex": 16, "con": 12, "int": 12, "wis": 14, "cha": 8}


def sheet(who, tools=()):
    """Лист заново: воин 5 уровня с этими инструментами."""
    d = A.clean_character_data({"race": "human", "class": "fighter", "level": 5, "abilities_base": AB, "abilities_extra": {},
                                "proficiency_version": 1, "proficiency_ids": ["tool:" + t for t in tools]})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), who))
    x("DELETE FROM character_state WHERE character_id=?", (who,))


def weapon(hero):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
             (hero, json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий", "props": ["versatile"], "versatile": "1к10"}, ensure_ascii=False), A.now()))


sheet(torin, ["masons-tools"])
sheet(elara)
sword, sword2 = weapon(torin), weapon(elara)


def add_thing(**kw):
    j = J(gm, URL, action="add", **dict({"seen": "1"}, **kw))
    assert j["ok"], j
    return q("SELECT MAX(id) AS id FROM breakables")[0]["id"]


def thing(i):
    r = q("SELECT * FROM breakables WHERE id = ?", (i,))
    return dict(r[0], d=json.loads(r[0]["data"])) if r else None


def hurt(i, left):
    """Оставить предмету left хитов."""
    x("UPDATE breakables SET hp = ? WHERE id = ?", (left, i))


hp = lambda i: thing(i)["hp"]  # noqa: E731


def said(gm_only=True, n=5):
    """Последние строки журнала: Мастеру или всем."""
    return " | ".join(r["text"] for r in q("SELECT text, gm_only, private_to FROM log_entries ORDER BY id DESC LIMIT ?", (n,)) if bool(r["gm_only"]) == gm_only and not r["private_to"])


def hit(c, key, n, hero=torin, src=None, **kw):
    """Удар мечом из окна «Действие» без броска по КД."""
    d = {"csrf_token": c.t, "actor": f"pc:{hero}", "type": "attack", "src_sel": f"src-weapon={src or sword}", "desc": "Удар: Длинный меч",
         "effect": "damage", "amount": str(n), "dtype": "рубящий", "target": key}
    d.update(kw)
    r = c.post(ACT, data=d)
    assert r.status_code == 302, r.status_code
    return r


undo = lambda: gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})  # noqa: E731
tools = lambda c, key, **kw: c.get(f"/campaign/{cid}/thing/{key}/tools", query_string=kw)  # noqa: E731


def seek(c, key, d1=None, who=torin, **kw):
    d = {"csrf_token": c.t, "mode": "normal", **({"d1": str(d1)} if d1 else {}), **kw}
    r = c.post(f"/campaign/{cid}/thing/{key}/weak?who={who}", data=d, headers=FETCH)
    return dict(r.get_json(), code=r.status_code)


card = lambda c, name: next((x_.split("</li>")[0] for x_ in c.get(PARTY).get_data(as_text=True).split('<li class="bkb-card')[1:] if f'bkb-name">{name}<' in x_), "")  # noqa: E731
tag = lambda p, i: re.search(rf'<input[^>]*value="ob:{i}"[^>]*>', p).group(0)  # noqa: E731
