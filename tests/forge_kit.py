"""Мастерская классов в проверках: собрать запись из частей механики и сохранить её через форму."""
import json
import re

from common import *  # noqa: F401,F403
import seed
from turntables import class_forge as F, dnd_data as D, multiclass as MC, rules_screen as RS

gm, cid_ = client("gm", admin=True, create=False), seed.cid


def b(t, **kw):
    return {"t": t, **kw}


def feat(lvl, name, *blocks, **kw):
    return {"lvl": lvl, "name": name, "desc": "Текст для игрока.", "blocks": [dict(x, id=f"b{i}") for i, x in enumerate(blocks, 1)], **kw}


def save(kind, v, status="ready", rid=None):
    """Запись через форму мастерской → её id."""
    r = gm.post(f"/ref/forge/{rid}" if rid else f"/ref/forge/new/{kind}", data={"csrf_token": gm.t, "data": json.dumps(v, ensure_ascii=False), "status": status})
    errs = re.sub(r"\s+", " ", " ".join(re.findall(r'class="cf-err[^"]*"[^>]*>(.*?)</', r.get_data(as_text=True), re.S)))
    ok(r.status_code == 302, f"«{v['name']}» сохраняется без ошибок {errs[:300]}")
    row = q("SELECT id, kind FROM own_classes ORDER BY id DESC LIMIT 1")[0]
    return rid or F.PREFIX[row["kind"]] + str(row["id"])


def klass(name, **kw):
    return {**F.new_class(), "name": name, "main": ["wis"], "hit_die": 8, "saves": ["con", "wis"], "skill_count": 0, "feats": [feat(1, "Начало")], **kw}


def magic(kind, **kw):
    return {**F.new_class()["magic"], "kind": kind, "ability": "wis", **kw}


# ---------- герои кампании: Торин и Элара
tor, ela = [q("SELECT * FROM characters WHERE name=?", (n,))[0] for n in ("Торин", "Элара")]
AB = {"str": 16, "dex": 14, "con": 14, "int": 10, "wis": 16, "cha": 10}
log = lambda n=3: " / ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))          # noqa: E731


def state(ch):
    with A.app.app_context():
        return A.load_char_state(ch["id"])


def sheet(ch):
    with A.app.test_request_context():
        return A.get_character(ch["id"])


def wear(ch, **data):
    """Герой нового класса: полный трекер, лишнего на нём нет."""
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps({"race": "human", "subrace": "standard", "background": "sage", "abilities_base": AB, "choices": {}, **data}, ensure_ascii=False), ch["id"]))
    x("DELETE FROM character_state WHERE character_id=?", (ch["id"],))


def post(url, **data):
    return gm.post(url, data={"csrf_token": gm.t, **data}, headers={"X-Requested-With": "fetch"})


def look(kind, v, lv):
    with A.app.app_context():
        return F.look(kind, F.clean(kind, v)[0], lv)


does = lambda kind, v, lv, name: next(f["does"] for f in look(kind, v, lv)["feats"] if f["name"] == name)          # noqa: E731
