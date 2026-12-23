"""Своё на ширме: хоумрул строкой (вверху раздела, с меткой «хоумрул») и свой раздел с подзаголовками и таблицами.

cid — кампания, 0 — для всех кампаний; gm — видит только Мастер. В учебной кампании своего нет: она всегда по книге.
Показывает их turntables/rules_screen.py через own_sections и own_lines (подставляются в install), окно — static/screen-edit.js,
список всего своего — «Что изменено» (turntables/screen_edit.py). Прежние тексты раздела — в screen_was под ключом own/<id>.
"""
import json

from flask import abort, g, has_app_context, jsonify, request, url_for

from turntables import rules_screen as RS
from turntables import rules_text
from turntables import screen_edit as SE

SCHEMA = """
CREATE TABLE IF NOT EXISTS screen_own (           -- своё на ширме: хоумрулы и разделы Мастера (turntables/screen_own.py)
    id         INTEGER PRIMARY KEY,
    kind       TEXT NOT NULL,                     -- rule — хоумрул строкой, sec — раздел
    cid        INTEGER NOT NULL DEFAULT 0,        -- кампания; 0 — для всех кампаний
    sec        TEXT NOT NULL DEFAULT '',          -- у хоумрула: раздел ширмы
    grp        TEXT NOT NULL DEFAULT 'own',       -- у раздела: группа в списке, значок, название и строка под ним
    icon       TEXT NOT NULL DEFAULT 'u-scroll',
    title      TEXT NOT NULL DEFAULT '',
    lead       TEXT NOT NULL DEFAULT '',
    text       TEXT NOT NULL DEFAULT '',
    gm         INTEGER NOT NULL DEFAULT 0,        -- 1 — видит только Мастер
    rev        INTEGER NOT NULL DEFAULT 0,
    updated_by INTEGER,
    updated_at TEXT NOT NULL DEFAULT ''
);
"""
ICONS = [("u-scroll", "Свиток"), ("u-book", "Книга"), ("u-flag", "Флаг"), ("u-combat", "Мечи"), ("u-shield", "Щит"), ("u-skull", "Череп"),
         ("u-magic", "Магия"), ("u-potion", "Зелье"), ("u-flame", "Огонь"), ("u-moon", "Луна"), ("u-map", "Карта"), ("u-coins", "Монеты"),
         ("u-crown", "Корона"), ("u-users", "Люди"), ("u-hourglass", "Часы"), ("u-gem", "Самоцвет")]
LINE = 600


def _rows():
    if "_screen_own" not in g:
        g._screen_own = [dict(r) for r in SE._db().execute("SELECT * FROM screen_own ORDER BY id")]
    return g._screen_own


def _mine(rules, full, kind):
    """Своё, что действует в кампании: её и общее; игрокам — без «вижу только я»."""
    if not has_app_context() or (rules or {}).get("book"):
        return []
    cid = (rules or {}).get("cid") or 0
    return [r for r in _rows() if r["kind"] == kind and r["cid"] in (0, cid) and (full or not r["gm"])]


def sections(rules, full):
    """Свои разделы в том же виде, что и разделы сайта."""
    return [{"id": f"own-{r['id']}", "own": r["id"], "title": r["title"], "icon": r["icon"], "group": r["grp"] if r["grp"] in RS.GROUPS else "own",
             "lead": r["lead"], "gm": bool(r["gm"]), "all": not r["cid"], "body": r["text"],
             "parts": [{"id": "text", "key": "", "title": "", "head": False, "auto": True, "text": r["text"]}]} for r in _mine(rules, full, "sec")]


def lines(rules, full, sec=None):
    """Хоумрулы строкой: [{id, sec, text, gm, all}] — раздела sec или всех."""
    return [{"id": r["id"], "sec": r["sec"], "text": RS.fill(r["text"], rules), "gm": bool(r["gm"]), "all": not r["cid"]}
            for r in _mine(rules, full, "rule") if sec in (None, r["sec"])]


def changes(rules):
    """Для «Что изменено»: [(заголовок, [строка])]."""
    names = {s["id"]: s["title"] for s in RS.sections(True, rules)}
    out = []
    rows = [{"own": x["id"], "title": names.get(x["sec"], "Раздел удалён"), "text": rules_text.plain(x["text"]), "all": x["all"], "gm": x["gm"], "ask": "Удалить хоумрул?"}
            for x in lines(rules, True)]
    if rows:
        out.append(("Хоумрулы строкой", rows))
    rows = [{"own": s["own"], "title": s["title"], "text": SE.excerpt(s["body"]) or s["lead"], "all": s["all"], "gm": s["gm"], "href": s["id"],
             "ask": f"Удалить раздел «{s['title']}»? Вернуть его будет нельзя."} for s in sections(rules, True)]
    if rows:
        out.append(("Свои разделы", rows))
    return out


def forget_campaign(db, cid):
    db.execute("DELETE FROM screen_was WHERE key IN (SELECT 'own/' || id FROM screen_own WHERE cid = ?)", (cid,))
    db.execute("DELETE FROM screen_own WHERE cid = ?", (cid,))


def install(a):
    app, get_db = a.app, a.get_db
    RS.own_sections, RS.own_lines = sections, lines

    def item():
        """Правимая запись: по id — своя, иначе заготовка нового хоумрула или раздела."""
        camp, rules = a.screen_camp()
        cid = camp["id"] if camp else 0
        oid = request.values.get("id", type=int)
        if oid:
            row = get_db().execute("SELECT * FROM screen_own WHERE id = ? AND cid IN (0, ?)", (oid, cid)).fetchone()
            if not row:
                abort(404)
            return camp, rules, dict(row)
        kind = request.values.get("kind")
        if kind not in ("rule", "sec"):
            abort(404)
        sec = request.values.get("sec") or RS.SECTIONS[0]["id"]
        return camp, rules, {"id": 0, "kind": kind, "cid": cid, "sec": sec, "grp": "own", "icon": ICONS[0][0], "title": "", "lead": "", "text": "", "gm": 0, "rev": 0}

    def fields(r, rules):
        f = lambda key, label, kind, value, **more: dict({"key": key, "label": label, "type": kind, "value": value, "site": value, "scope": "", "rev": r["rev"]}, **more)
        only = f("gm", "Вижу только я", "check", "1" if r["gm"] else "")
        if r["kind"] == "rule":
            secs = [[s["id"], s["title"]] for s in RS.sections(True, rules)]
            return [f("text", "Правило", "note", r["text"], max=LINE), f("sec", "Раздел ширмы", "select", r["sec"], opts=secs), only]
        return [f("title", "Название", "line", r["title"], max=80), f("lead", "Коротко, строка в списке", "line", r["lead"], max=160),
                f("grp", "Место в списке", "select", r["grp"], opts=[list(x) for x in RS.GROUPS.items()]),
                f("icon", "Значок", "icons", r["icon"], opts=ICONS), f("text", "Текст", "text", r["text"]), only]

    def saved(rules, gone=False, oid=0, kind="", sec=""):
        """Ответ после записи: сколько всего изменено и новый список разделов для боковой ширмы."""
        g.pop("_screen_own", None)
        cid = (rules or {}).get("cid")
        t = app.jinja_env.get_template("_gm_screen_list.html").module
        return jsonify({"ok": True, "gloss": app.jinja_env.globals["gloss_url"](cid), "changed": a.screen_changed(rules), "gone": gone, "kind": kind, "sec": sec,
                        "open": f"own-{oid}" if kind == "sec" and not gone else "", "camp": str(t.camp_box(cid)) if cid else "", "list": str(t.items(cid)) if cid else "",
                        "url": url_for("ref_section", sec="rules", rid=f"own-{oid}") if kind == "sec" and not gone else url_for("ref_section", sec="rules")})

    @app.route("/screen/own", methods=["GET", "POST"])
    @a.admin_required
    def screen_own():
        """Окно своего хоумрула или раздела: GET — поля, POST — сохранить (data — [{key, text, rev}], all — для всех кампаний)."""
        camp, rules, r = item()
        rows = fields(r, rules)
        if request.method == "GET":
            new = not r["id"]
            was = get_db().execute("SELECT text, at FROM screen_was WHERE key = ? ORDER BY id DESC", (f"own/{r['id']}",)) if not new else ()
            name = {"rule": ("Новый хоумрул" if new else "Хоумрул"), "sec": ("Свой раздел" if new else r["title"])}[r["kind"]]
            return jsonify({"own": r["id"], "kind": r["kind"], "sec": r["sec"], "title": name, "where": "Ширма", "fields": rows, "all": bool(not r["cid"]) if r["id"] else False,
                            "note": "", "camp": {"id": camp["id"], "name": camp["name"]} if camp else None, "inserts": [],
                            "versions": [{"key": "text", "text": v["text"], "at": v["at"], "all": False} for v in was]})
        try:
            got = {str(x["key"]): x for x in json.loads(request.form.get("data") or "")}
            revs = {int(x["rev"]) for x in got.values()}
        except (ValueError, KeyError, TypeError):
            abort(400)
        if r["id"] and revs != {r["rev"]} and not request.form.get("force"):
            return jsonify({"late": rows}), 409
        new = dict(r)
        for f in rows:
            v = str(got[f["key"]]["text"]).strip() if f["key"] in got else f["value"]
            if f["type"] in ("line", "note"):
                v = " ".join(v.split())[:f["max"]]
            elif f["type"] == "text":
                v = SE.clean(v)
            elif f["type"] in ("select", "icons") and v not in {o[0] for o in f["opts"]}:
                v = f["value"] if f["value"] in {o[0] for o in f["opts"]} else f["opts"][0][0]
            new[f["key"]] = int(bool(v)) if f["type"] == "check" else v
        if not new["text"] or (new["kind"] == "sec" and not new["title"]):
            return jsonify({"error": "Напишите правило." if new["kind"] == "rule" else "Нужны название и текст."}), 422
        new["cid"] = 0 if request.form.get("all") or not camp else camp["id"]
        db = get_db()
        vals = [new[k] for k in ("kind", "cid", "sec", "grp", "icon", "title", "lead", "text", "gm")] + [r["rev"] + 1, a.current_user()["id"], SE._now()]
        if r["id"]:
            if new["kind"] == "sec" and new["text"] != r["text"]:
                SE._keep(db, f"own/{r['id']}", 0, r["text"])
            db.execute("UPDATE screen_own SET kind=?, cid=?, sec=?, grp=?, icon=?, title=?, lead=?, text=?, gm=?, rev=?, updated_by=?, updated_at=? WHERE id = ?", (*vals, r["id"]))
            oid = r["id"]
        else:
            oid = db.execute("INSERT INTO screen_own (kind, cid, sec, grp, icon, title, lead, text, gm, rev, updated_by, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", vals).lastrowid
        db.commit()
        return saved(rules, oid=oid, kind=new["kind"], sec=new["sec"])

    @app.post("/screen/own/drop")
    @a.admin_required
    def screen_own_drop():
        _camp, rules, r = item()
        if not r["id"]:
            abort(404)
        db = get_db()
        db.execute("DELETE FROM screen_own WHERE id = ?", (r["id"],))
        db.execute("DELETE FROM screen_was WHERE key = ?", (f"own/{r['id']}",))
        if r["kind"] == "sec":                              # хоумрулы удалённого раздела больше негде показать
            db.execute("DELETE FROM screen_own WHERE kind = 'rule' AND sec = ?", (f"own-{r['id']}",))
        db.commit()
        return saved(rules, gone=True, oid=r["id"], kind=r["kind"], sec=r["sec"])
