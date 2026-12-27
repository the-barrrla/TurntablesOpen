"""Карточки ловушек и опасностей на ширме: готовые, поправленные Мастером и свои. Видит их только Мастер.

Поля карточки — те же, что у «Скрытого в сцене» и «Тайного» на поле (turntables/trap_rules.py): «В сцену» и «На поле»
переносят их туда копией. Сверх того: name, level (насколько опасна), see (что увидит заметивший), text (что происходит).

Чья правка. cid — кампания, 0 — для всех. Готовая карточка: сайт ← общая правка ← правка кампании; скрытая любой из них
не показывается. Своя (base пустая) — одна запись. Учебная кампания всегда по книге. Окно — static/screen-traps.js.
"""
import json

from flask import abort, g, has_app_context, jsonify, render_template, request, url_for

from turntables import combat_rules as CR
from turntables import rule_nums as RN
from turntables import rules_screen as RS
from turntables import trap_rules as TR

SCHEMA = """
CREATE TABLE IF NOT EXISTS screen_traps (         -- карточки ловушек и опасностей на ширме (turntables/screen_traps.py)
    id         INTEGER PRIMARY KEY,
    cid        INTEGER NOT NULL DEFAULT 0,        -- кампания; 0 — для всех кампаний
    base       TEXT NOT NULL DEFAULT '',          -- какую готовую правили; пусто — своя
    kind       TEXT NOT NULL,                     -- trap — ловушка, hazard — опасность
    data       TEXT NOT NULL DEFAULT '',          -- поля карточки, JSON; пусто — как на сайте (готовую только скрыли)
    hidden     INTEGER NOT NULL DEFAULT 0,
    rev        INTEGER NOT NULL DEFAULT 0,
    updated_by INTEGER,
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS screen_traps_base ON screen_traps (base, cid) WHERE base <> '';
"""
KINDS = {"trap": "ловушка", "hazard": "опасность"}
LEVELS = {"nuis": "неприятность", "risk": "опасная", "dead": "смертельная"}
LEVEL_GEN = {"nuis": "ловушки-неприятности", "risk": "опасной ловушки", "dead": "смертельной ловушки"}
TEXTS = {"name": 100, "see": 750, "text": 1450}
INTS = {"dc": 40, "disarm": 40, "save_dc": 40, "depth": 5000}
EMPTY = {"name": "", "how": "mech", "level": "risk", "find": "per", "dc": 0, "see": "", "disarm": 0, "ab": "dex", "save_dc": 0, "ok": "half",
         "dmg": "", "dt": "", "dmg2": "", "dt2": "", "depth": 0, "cond": "", "text": ""}

# Готовые карточки: числа — по Руководству Мастера, тексты — своими словами. src — чего в книге нет.
SITE = {
    "pit": {"kind": "trap", "name": "Яма с крышкой", "level": "nuis", "dc": 15, "ab": "none", "depth": 10,
            "see": "На полу ровный участок без единого следа: здесь никто не ходит.",
            "text": "Крышка проваливается под весом. Найденную яму обходят или вгоняют в щель железный шип: крышка держится, и по ней можно пройти, проверка не нужна. "
                    "Бывает яма с засовом: крышка запирает упавшего. Открыть — Сила Сл 20 или Ловкость (воровские инструменты) Сл 15."},
    "needle": {"kind": "trap", "name": "Отравленная игла в замке", "level": "risk", "find": "inv", "dc": 20, "disarm": 15, "ab": "con", "save_dc": 15, "ok": "full",
               "dmg": "1", "dt": "pierce", "dmg2": "2к10", "dt2": "poison", "cond": "poisoned",
               "see": "Замок переделан: в скважине спрятано что-то тонкое.",
               "text": "Срабатывает, когда замок открывают без ключа или вскрывают неудачно. Отравление держится 1 час."},
    "net": {"kind": "trap", "name": "Падающая сеть", "level": "nuis", "dc": 10, "disarm": 15, "ab": "str", "save_dc": 10, "cond": "prone",
            "see": "Над самым полом натянута верёвка, а под потолком висит сеть.",
            "text": "Верёвка роняет сеть на квадрат 10 × 10 фт. Все под ней опутаны, даже при успехе. Выбраться или вытащить соседа — действие и Сила Сл 10. "
                    "У сети КД 10 и 20 хитов; 5 рубящего урона освобождают квадрат 5 × 5 фт."},
    "statue": {"kind": "trap", "name": "Огненное дыхание статуи", "how": "magic", "level": "risk", "dc": 15, "ab": "dex", "save_dc": 13, "ok": "half", "dmg": "4к10", "dt": "fire",
               "see": "Одна плита чуть выше соседних, на полу и стенах вокруг — подпалины.",
               "text": "Плита срабатывает от 20 фунтов веса, и статуя выдыхает огонь конусом 30 фт. Железный шип под плитой обезвреживает ловушку без проверки, "
                       "«Рассеивание магии» (Сл 13) на статую уничтожает её."},
    "ball": {"kind": "trap", "name": "Катящийся шар", "level": "dead", "dc": 15, "ab": "dex", "save_dc": 15, "ok": "none", "dmg": "10к10", "dt": "bludg", "cond": "prone",
             "see": "Плита в полу ходит под ногой, а в потолке над коридором виден люк.",
             "text": "Каменный шар ходит по инициативе (+8) и катится 60 фт. за ход по прямой, пока не упрётся в стену. Рядом с ним (5 фт.) можно упереться: "
                     "Сила Сл 20 замедляет его на 15 фт., на нуле он останавливается. Железный шип под плитой не даёт ловушке сработать."},
    "walls": {"kind": "trap", "name": "Сходящиеся стены", "level": "dead", "src": "не из книги", "dc": 15, "disarm": 15, "ab": "none", "dmg": "4к10", "dt": "bludg",
              "see": "Вдоль стен на полу глубокие борозды, у дверей нет ручек изнутри.",
              "text": "Двери запираются, стены двигаются 1–3 раунда. Когда они сошлись, урон — в начале каждого хода. Механизм спрятан в стене; распереть стены — Сила Сл 20."},
    "brown-mold": {"kind": "hazard", "name": "Бурая плесень", "ab": "con", "save_dc": 12, "ok": "half", "dmg": "4к10", "dt": "cold",
                   "see": "Вокруг бурого налёта заметно холоднее.",
                   "text": "Высасывает тепло у каждого, кто подойдёт на 5 фт. Огонь рядом заставляет её разрастись, холод убивает."},
    "yellow-mold": {"kind": "hazard", "name": "Жёлтая плесень", "ab": "con", "save_dc": 15, "ok": "none", "dmg": "2к10", "dt": "poison", "cond": "poisoned",
                    "see": "Жёлтый пушистый налёт пылит, стоит его задеть.",
                    "text": "Касание выбрасывает облако спор — куб 10 фт. Отравление — на 1 минуту: в начале каждого своего хода ещё 1к10 яда, в конце — новый спасбросок. "
                            "Огонь и солнечный свет её уничтожают."},
    "green-slime": {"kind": "hazard", "name": "Зелёная слизь", "ab": "dex", "save_dc": 10, "ok": "none", "dmg": "1к10", "dt": "acid",
                    "see": "На потолке влажно блестит зелёное пятно.",
                    "text": "Падает с потолка на движение. Увернуться может только тот, кто о ней знал, остальным спасбросок не положен. Ещё 1к10 в начале каждого хода, пока её не соскоблят "
                            "или не уничтожат. Дереву и металлу — 2к10 за раунд. Её убивают огонь, холод, излучение, солнечный свет и лечение болезней."},
    "web": {"kind": "hazard", "name": "Паутина", "ab": "dex", "save_dc": 12, "cond": "restrained",
            "text": "Труднопроходимая местность. Спасбросок — когда вошёл или начал в ней ход. Вырваться — действие и Сила (Атлетика) или Ловкость (Акробатика) Сл 12. "
                    "Куб 10 фт. — КД 10, 15 хитов, уязвим к огню, иммунитет к дробящему, колющему и психическому урону."},
    "thin-ice": {"kind": "hazard", "name": "Тонкий лёд", "ab": "none",
                 "text": "Выдерживает 3к10 × 10 фунтов на квадрат 10 × 10 фт. Провалившийся оказывается в ледяной воде (см. «Окружающая среда»)."},
}
SITE = {k: {**EMPTY, **v} for k, v in SITE.items()}


def _table(key):
    """Строки таблицы раздела, как на сайте: советы книги берутся оттуда же, откуда их показывает ширма."""
    return [[c.strip() for c in line.strip("|").split("|")] for line in RS.site_text(key).split("\n") if line.startswith("|")][1:]


DC_BOOK = {k: row[1] for k, row in zip(LEVELS, _table("traps/dc"))}
DMG_BOOK = [(row[0], dict(zip(LEVELS, row[1:]))) for row in _table("traps/damage")]


def advice(level, party):
    """«Для опасной ловушки книга советует Сл 12–15, а урон для героев 1–4 уровня — 2к10»."""
    band = next(((lv, by) for lv, by in DMG_BOOK if party and party <= int(lv.split("–")[1])), None)
    hurt = f"урон для героев {band[0]} уровня — {band[1][level]}" if band else "урон — " + ", ".join(f"{by[level]} ({lv} ур.)" for lv, by in DMG_BOOK)
    return f"Для {LEVEL_GEN[level]} книга советует Сл {DC_BOOK[level]}, а {hurt}."


# ---------- чтение ----------

def _rows():
    if "_screen_traps" not in g:
        g._screen_traps = [dict(r) for r in _app.get_db().execute("SELECT * FROM screen_traps ORDER BY id")]
    return g._screen_traps


_app = None


def _data(row):
    return {**EMPTY, **json.loads(row["data"])}


def _layers(base, cid):
    """Строки готовой карточки: общая, потом этой кампании."""
    return sorted((r for r in _rows() if r["base"] == base and r["cid"] in (0, cid)), key=lambda r: r["cid"])


def _ready(base, cid, use=True):
    """Готовая карточка с правками; use=False — как на сайте."""
    rows = _layers(base, cid) if use else []
    mine = [r for r in rows if r["data"]]
    d = _data(mine[-1]) if mine else SITE[base]
    return {"key": base, "own": False, "kind": SITE[base]["kind"], "d": d, "scope": ("camp" if mine[-1]["cid"] else "all") if mine else "",
            "hidden": any(r["hidden"] for r in rows), "rev": ".".join(f"{r['id']}-{r['rev']}" for r in rows), "src": "" if mine else SITE[base].get("src", "")}


def _own(r):
    return {"key": f"own-{r['id']}", "own": True, "kind": r["kind"], "d": _data(r), "scope": "camp" if r["cid"] else "all", "hidden": False, "rev": str(r["rev"]), "src": ""}


def _rows_of(d, kind, nums):
    """Строки карточки: [(подпись, текст)] — пустых нет."""
    hurt, saves = " + ".join(p[2] for p in TR.parts(d, nums)), d["ab"] != "none"
    out = [("Заметить", f"{TR.FIND[d['find']]} Сл {d['dc']}" if d["dc"] else ""),
           ("Обезвредить", f"{TR.DISARM[d['how']]} Сл {d['disarm']}" if d["disarm"] and kind == "trap" else ""),
           ("Спасбросок", f"{TR.AB[d['ab']]} Сл {d['save_dc']}" if saves else ""),
           ("Глубина", f"{d['depth']} фт." if d["depth"] else ""),
           ("Урон", hurt + (f"; при успехе {TR.ON_OK[d['ok']]}" if saves and hurt else "")),
           ("При провале" if saves else "Состояние", TR.cond_name(d)), ("Видно", d["see"])]
    return [x for x in out if x[1]]


def _show(c, nums):
    """Карточка для показа и для кнопок «В сцену», «На поле»."""
    d = c["d"]
    scene = {k: d[k] for k in EMPTY if k not in ("level", "see", "text", "name")}
    scene.update(kind=c["kind"], title=d["name"], text=d["see"], note=d["text"], dt=CR.DTYPE_RU.get(d["dt"], ""), dt2=CR.DTYPE_RU.get(d["dt2"], ""))
    harm = TR.parts(d, nums) or d["cond"] or d["ab"] != "none"
    return dict(c, name=d["name"], text=d["text"], rows=_rows_of(d, c["kind"], nums),
                head=", ".join(x for x in (TR.HOW[d["how"]], c["src"], LEVELS[d["level"]]) if x) if c["kind"] == "trap" else "",
                put={"scene": scene, "field": {"name": d["name"], "dc": d["dc"], "find": d["find"], "text": d["see"], "note": d["text"],
                                               "dc_disarm": d["disarm"], "effect": TR.effect(d, nums) if harm else ""}})


def cards(rules):
    """Карточки раздела: {"trap": […], "hazard": […], "hidden": […]}; свои — первыми."""
    cid, use, nums = (rules or {}).get("cid") or 0, has_app_context() and _app and not (rules or {}).get("book"), RN.of(rules)
    all_ = [_own(r) for r in _rows() if not r["base"] and r["cid"] in (0, cid)] if use else []
    all_ = [_show(c, nums) for c in all_ + [_ready(b, cid, use) for b in SITE]]
    return {**{k: [c for c in all_ if c["kind"] == k and not c["hidden"]] for k in KINDS}, "hidden": [c for c in all_ if c["hidden"]]}


def changes(rules):
    """Для «Что изменено»: свои, поправленные и скрытые карточки."""
    cid, nums, out = (rules or {}).get("cid") or 0, RN.of(rules), []
    line = lambda d: TR.effect(d, nums) if TR.parts(d, nums) or d["cond"] or d["ab"] != "none" else d["text"]  # noqa: E731
    for r in _rows():
        if r["cid"] not in (0, cid):
            continue
        x = {"cid": r["cid"], "all": not r["cid"], "lost": bool(r["base"]) and r["base"] not in SITE}
        if x["lost"]:
            out.append(dict(x, trap=r["base"], title=_data(r)["name"] if r["data"] else r["base"], text="Такой карточки на сайте больше нет.", act="reset"))
        elif not r["base"]:
            out.append(dict(x, trap=f"own-{r['id']}", title=_data(r)["name"], text=line(_data(r)), act="drop"))
        else:
            if r["data"]:
                covered = not r["cid"] and any(o["cid"] and o["data"] for o in _layers(r["base"], cid))
                out.append(dict(x, trap=r["base"], title=_data(r)["name"], text=line(_data(r)), act="reset", covered=covered))
            if r["hidden"]:
                out.append(dict(x, trap=r["base"], title=_ready(r["base"], cid)["d"]["name"], text="Скрыта: на ширме её нет.", act="show"))
    return [("Ловушки и опасности", out)] if out else []


def forget_campaign(db, cid):
    db.execute("DELETE FROM screen_traps WHERE cid = ?", (cid,))


# ---------- запись ----------

def clean(form, kind):
    """(поля карточки, ошибка) из окна."""
    d = dict(EMPTY)
    d["name"] = " ".join((form.get("name") or "").split())[:TEXTS["name"]]
    for k in ("see", "text"):
        d[k] = "\n".join(x.strip() for x in (form.get(k) or "").splitlines() if x.strip())[:TEXTS[k]]
    for k, hi in INTS.items():
        d[k] = max(0, min(hi, form.get(k, type=int) or 0))
    for k, allowed in (("how", TR.HOW), ("level", LEVELS), ("find", TR.FIND), ("ok", TR.ON_OK), ("ab", {**TR.AB, "none": 1}), ("cond", dict(TR.CONDS)), ("dt", CR.DTYPE_RU), ("dt2", CR.DTYPE_RU)):
        d[k] = form.get(k) if form.get(k) in allowed else EMPTY[k]
    if not d["name"]:
        return d, "Напишите название."
    for k in ("dmg", "dmg2"):
        v = TR.dice(form.get(k))
        if v is None:
            return d, "Урон пишите так: 2к10, 2к10+3 или просто 5."
        d[k] = v
    if d["ab"] == "none":
        d["save_dc"], d["ok"] = 0, EMPTY["ok"]
    elif not d["save_dc"]:
        return d, "Укажите Сл спасброска или выберите «без спасброска»."
    if kind == "hazard":
        d["how"], d["level"], d["disarm"] = EMPTY["how"], EMPTY["level"], 0
    return d, ""


def _write(db, base, cid, uid, now, data=None, hidden=None):
    """Строка готовой карточки: меняет то, что передано; пустая строка (и не правлена, и не скрыта) уходит."""
    r = db.execute("SELECT * FROM screen_traps WHERE base = ? AND cid = ?", (base, cid)).fetchone()
    data = (r["data"] if r else "") if data is None else data
    hidden = (r["hidden"] if r else 0) if hidden is None else hidden
    if not data and not hidden:
        db.execute("DELETE FROM screen_traps WHERE base = ? AND cid = ?", (base, cid))
    elif r:
        db.execute("UPDATE screen_traps SET data = ?, hidden = ?, rev = rev + 1, updated_by = ?, updated_at = ? WHERE id = ?", (data, hidden, uid, now, r["id"]))
    else:
        db.execute("INSERT INTO screen_traps (cid, base, kind, data, hidden, rev, updated_by, updated_at) VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                   (cid, base, SITE[base]["kind"], data, hidden, uid, now))


def install(a):
    global _app
    _app = a
    app, get_db = a.app, a.get_db

    def card():
        """(кампания, правила, номер кампании, карточка) из запроса; id=new — пустая заготовка."""
        camp, rules = a.screen_camp()
        cid, key = camp["id"] if camp else 0, request.values.get("id") or ""
        if key == "new":
            kind = request.values.get("kind") if request.values.get("kind") in KINDS else "trap"
            return camp, rules, cid, {"key": "new", "own": True, "kind": kind, "d": dict(EMPTY), "scope": "", "hidden": False, "rev": "", "src": ""}
        if key in SITE:
            return camp, rules, cid, _ready(key, cid)
        r = next((r for r in _rows() if key == f"own-{r['id']}" and not r["base"] and r["cid"] in (0, cid)), None)
        if not r:
            abort(404)
        return camp, rules, cid, _own(r)

    def saved(db, rules):
        db.commit()
        g.pop("_screen_traps", None)
        return jsonify({"ok": True, "gloss": app.jinja_env.globals["gloss_url"]((rules or {}).get("cid")), "changed": a.screen_changed(rules)})

    @app.route("/screen/trap", methods=["GET", "POST"])
    @a.admin_required
    def screen_trap():
        """Окно карточки: GET — поля, POST — сохранить (rev — что было открыто, all — для всех кампаний, force — заменить чужую правку)."""
        camp, rules, cid, c = card()
        if request.method == "GET":
            party = app.jinja_env.globals["party_level"](cid) if cid else 0
            return render_template("_screen_trap_dlg.html", c=c, d=c["d"], camp=camp, levels=LEVELS, advice={k: advice(k, party) for k in LEVELS}, dtypes=CR.DTYPE_RU)
        d, error = clean(request.form, c["kind"])
        if error:
            return jsonify({"error": error}), 422
        if request.form.get("rev", "") != c["rev"] and not request.form.get("force"):
            return jsonify({"late": True}), 409
        db, uid, now = get_db(), a.current_user()["id"], a.now()
        to, text = 0 if request.form.get("all") or not cid else cid, json.dumps(d, ensure_ascii=False)
        if c["key"] == "new":
            db.execute("INSERT INTO screen_traps (cid, kind, data, rev, updated_by, updated_at) VALUES (?, ?, ?, 1, ?, ?)", (to, c["kind"], text, uid, now))
        elif c["own"]:
            db.execute("UPDATE screen_traps SET cid = ?, data = ?, rev = rev + 1, updated_by = ?, updated_at = ? WHERE id = ?", (to, text, uid, now, int(c["key"][4:])))
        else:
            common = next((r for r in _layers(c["key"], 0) if r["data"]), None)
            under = _data(common) if to and common else {k: SITE[c["key"]][k] for k in EMPTY}      # что показывалось бы без этой правки
            _write(db, c["key"], to, uid, now, data="" if d == under else text)
            if cid and not to:
                _write(db, c["key"], cid, uid, now, data="")
        return saved(db, rules)

    @app.post("/screen/trap/act")
    @a.admin_required
    def screen_trap_act():
        """hide — скрыть готовую, show — вернуть, reset — как на сайте, drop — удалить свою. cid — чью правку снять (из «Что изменено»)."""
        db, uid, now, act = get_db(), a.current_user()["id"], a.now(), request.form.get("act")
        lost = request.form.get("id") or ""
        if act == "reset" and lost not in SITE:              # правка карточки, которой на сайте больше нет
            _camp, rules = a.screen_camp()
            if not db.execute("DELETE FROM screen_traps WHERE base = ? AND base <> '' AND cid IN (0, ?)", (lost, (rules or {}).get("cid") or 0)).rowcount:
                abort(404)
            return saved(db, rules)
        _camp, rules, cid, c = card()
        rows = [] if c["own"] else _layers(c["key"], cid)
        if act == "drop" and c["own"] and c["key"] != "new":
            db.execute("DELETE FROM screen_traps WHERE id = ?", (int(c["key"][4:]),))
        elif act == "hide" and not c["own"]:
            _write(db, c["key"], 0 if request.form.get("all") or not cid else cid, uid, now, hidden=1)
        elif act == "show" and c["hidden"]:
            for r in rows:
                _write(db, c["key"], r["cid"], uid, now, hidden=0)
        elif act == "reset" and c["scope"]:
            asked = request.form.get("cid", type=int)
            _write(db, c["key"], asked if asked in (0, cid) else cid if c["scope"] == "camp" else 0, uid, now, data="")
        else:
            abort(404)
        return saved(db, rules)

    def go(camp):
        """Куда ведут «В сцену» и «На поле»: «Отряд», поля кампании и то, что открыто сейчас (бой или телевизор)."""
        if not camp:
            return None
        rows = get_db().execute("SELECT id, title FROM campaign_maps WHERE campaign_id = ? AND kind = 'field' ORDER BY title COLLATE NOCASE, id", (camp["id"],)).fetchall()
        return {"c": camp["id"], "party": url_for("party", cid=camp["id"]), "now": app.jinja_env.globals["field_for_user"](camp["id"]) or 0,
                "lib": url_for("campaign_map", cid=camp["id"], tab="fields"),
                "fields": [{"id": r["id"], "t": r["title"] or "Без названия", "u": url_for("campaign_map", cid=camp["id"], f=r["id"])} for r in rows]}

    app.jinja_env.globals["trap_go"] = go
