"""Обучение: главы по механикам сайта и полный туториал из этих же глав.

Каждая глава самостоятельна: у неё своя выдуманная кампания, которую видит только тот, кто учится. Начали главу — сайт
собирает её мир (герой, сессия, враги, добыча), закончили — убирает его целиком. Поэтому главы можно проходить в любом
порядке и сколько угодно раз.

  * страница «Обучение» (/learn) — все главы роли: любую можно пройти отдельно;
  * полный туториал — те же главы подряд. После Ритуала сбора он начинается сам, отказаться можно кнопкой «Пропустить».

Главы описаны в learn_player.py и learn_gm.py, учебный мир — в learn_world.py. Появилась на сайте новая механика —
добавьте для неё главу: она сразу окажется и на странице, и в полном туториале.

Состояние человека: users.tutorial_on (идёт ли), users.tutorial_step (шаг внутри главы, 0 — вступление) и users.learn —
JSON: ch — глава, run — one | all, t — начало прохождения, log0 — с какой записи лога мира считать, acted — какие
действия «за Мастера» уже сделаны, done — пройденные главы.

Подключение: install(модуль app) в конце app.py, после остальных разделов.
"""
import json
import os
import re
import time

from flask import abort, g, redirect, render_template, request, url_for

from turntables import learn_gm, learn_player
from turntables.learn_world import World

SKIP_AFTER = 7.5        # через сколько секунд после появления окошка показывается «Пропустить»
PLAYER, GM = learn_player.CHAPTERS, learn_gm.CHAPTERS


def upgrade(db):
    """users.learn. Прежний туториал был одной длинной цепочкой: его место внутри новых глав не имеет смысла, поэтому
    начатый туториал останавливается, а игрок, которого обновление застало на обучении после ритуала, начнёт его заново."""
    if "learn" in {row[1] for row in db.execute("PRAGMA table_info(users)")}:
        return
    db.execute("ALTER TABLE users ADD COLUMN learn TEXT NOT NULL DEFAULT ''")
    db.execute("UPDATE users SET tutorial_on = 0, tutorial_step = 0")
    if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'ritual_seat'").fetchone():
        db.execute("UPDATE ritual_seat SET stage = 'wait' WHERE stage = 'learning'")


def steps_of(ch):
    """Шаги главы вместе со вступлением и окончанием. Вступление — история выдуманной кампании."""
    intro = {"key": ch["key"] + ".intro", "kind": "intro", "title": ch["title"], "text": ch["story"], "page": "",
             "doing": ch["doing"]}
    outro = {"key": ch["key"] + ".outro", "kind": "outro", "title": "Глава пройдена", "text": ch["recap"], "page": "",
             "doing": ch["doing"]}
    own = [dict(s, key=f"{ch['key']}.{s['key']}", kind="step", doing=s.get("doing") or ch["doing"]) for s in ch["steps"]]
    return [dict({"target": "", "check": None, "event": None, "act": None, "again": False}, chapter=ch["key"], **s)
            for s in [intro] + own + [outro]]


FLAT = {False: [s for ch in PLAYER for s in steps_of(ch)], True: [s for ch in GM for s in steps_of(ch)]}
START = {gm: {} for gm in (False, True)}
for _gm, _list in ((False, PLAYER), (True, GM)):
    _n = 0
    for _ch in _list:
        START[_gm][_ch["key"]] = _n
        _n += len(steps_of(_ch))


def info_of(user):
    try:
        out = json.loads(user["learn"] or "{}")
    except (KeyError, IndexError, TypeError, ValueError):
        out = {}
    return out if isinstance(out, dict) else {}


def position(user, gm=False):
    """Сквозной номер шага в полном туториале — для доли пройденного на телевизоре."""
    return START[gm].get(info_of(user).get("ch"), 0) + max(0, int(user["tutorial_step"] or 0))


def install(a):
    from turntables import campaign_sign          # здесь, а не наверху: он сам зависит от ritual_live, а тот — от этого модуля
    app, get_db = a.app, a.get_db

    def chapters():
        return GM if a.is_admin() else PLAYER

    def chapter(key):
        return next((c for c in chapters() if c["key"] == key), None)

    def store(info, step=None, on=None):
        u = a.current_user()
        get_db().execute("UPDATE users SET learn = ?, tutorial_step = ?, tutorial_on = ?, tutorial_seen = 1 WHERE id = ?",
                         (json.dumps(info, ensure_ascii=False), u["tutorial_step"] if step is None else step,
                          u["tutorial_on"] if on is None else on, u["id"]))
        get_db().commit()
        g.pop("user", None)

    # ---------------- учебный мир ----------------
    def world_id(uid=None):
        row = get_db().execute("SELECT id FROM campaigns WHERE sandbox_user = ? ORDER BY id DESC LIMIT 1",
                               (uid or a.current_user()["id"],)).fetchone()
        return row["id"] if row else None

    def drop(path):
        try:
            os.remove(path)
        except OSError:
            pass

    def delete_world(cid):
        """Убирает учебную кампанию со всем, что в ней было, — и строки, и файлы."""
        db = get_db()
        c = db.execute("SELECT sandbox_user, created_at FROM campaigns WHERE id = ? AND sandbox_user IS NOT NULL", (cid,)).fetchone()
        if c is None:
            return
        # уведомления главы («Итоги боя готовы») ведут в кампанию, которой сейчас не станет
        db.execute("DELETE FROM toasts WHERE user_id = ? AND created_at >= ?", (c["sandbox_user"], c["created_at"]))
        for ch in db.execute("SELECT id, portrait FROM characters WHERE campaign_id = ?", (cid,)).fetchall():
            db.execute("DELETE FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],))
            db.execute("DELETE FROM notes WHERE target_kind = 'character' AND target_id = ?", (ch["id"],))
            if ch["portrait"]:
                a.remove_portrait_file(ch["portrait"])
        for n in db.execute("SELECT id FROM npcs WHERE campaign_id = ?", (cid,)).fetchall():
            db.execute("DELETE FROM notes WHERE target_kind = 'npc' AND target_id = ?", (n["id"],))
        for h in db.execute("SELECT file FROM handouts WHERE campaign_id = ? AND file != ''", (cid,)).fetchall():
            drop(os.path.join(a.HANDOUT_DIR, h["file"]))
        for m in db.execute("SELECT * FROM campaign_maps WHERE campaign_id = ?", (cid,)).fetchall():
            a.vtt_drop_files(m)
        for f in db.execute("SELECT f.file FROM session_files f JOIN sessions s ON s.id = f.session_id WHERE s.campaign_id = ?",
                            (cid,)).fetchall():
            drop(os.path.join(a.SESSION_FILE_DIR, f["file"]))
        db.execute("DELETE FROM characters WHERE campaign_id = ?", (cid,))
        db.execute("DELETE FROM campaigns WHERE id = ?", (cid,))

    def delete_worlds(uid):
        for row in get_db().execute("SELECT id FROM campaigns WHERE sandbox_user = ?", (uid,)).fetchall():
            delete_world(row["id"])

    def world():
        cid = world_id()
        return World(a, cid, info_of(a.current_user())) if cid else None

    def hushed(w):
        """Сборка мира проходит без уведомлений и заставок. Возвращает последнюю запись лога: всё, что после неё, сделал человек."""
        db = get_db()
        db.execute("DELETE FROM toasts WHERE user_id = ? AND created_at >= ?", (a.current_user()["id"], w.born))
        db.execute("DELETE FROM fx_events WHERE campaign_id = ?", (w.cid,))
        return db.execute("SELECT COALESCE(MAX(id), 0) FROM log_entries WHERE campaign_id = ?", (w.cid,)).fetchone()[0]

    def enter(ch, info):
        """Начать главу: прежний учебный мир убран, новый собран, человек на вступлении."""
        db, u = get_db(), a.current_user()
        delete_worlds(u["id"])
        cid = db.execute("INSERT INTO campaigns (number, name, status, summary, created_at, sandbox_user, players_act, sign)"
                         " VALUES (0, ?, 'current', ?, ?, ?, 1, ?)",
                         (ch["camp"], "Учебная кампания. Её видите только вы, и после главы она исчезнет.", a.now(), u["id"], ch["sign"])).lastrowid
        db.execute("INSERT OR IGNORE INTO campaign_members (campaign_id, user_id) VALUES (?, ?)", (cid, u["id"]))
        # мир собирается «не на ходу»: пока туториал помечен как идущий с этой главой, опрос из другой вкладки его не увидит
        w = World(a, cid, {})
        if ch["setup"]:
            ch["setup"](w)
        store(dict(info, ch=ch["key"], log0=hushed(w), acted=[], **w.keep), 0, 1)

    # ---------------- страницы ----------------
    def page_url(w, page):
        maker = PAGES.get(page)
        return maker[0](w) if maker else ""

    def fixed(endpoint, **kw):
        return lambda w: url_for(endpoint, **kw)

    def camp(endpoint, tail="", **kw):
        return lambda w: url_for(endpoint, cid=w.cid, **kw) + tail

    def hero(endpoint, **kw):
        return lambda w: url_for(endpoint, cid=w.hero, **kw) if w.hero else url_for("index")

    def field_url(w):
        return url_for("campaign_map", cid=w.cid, f=w.field_id) if w.field_id else url_for("campaign_map", cid=w.cid, tab="fields")

    # страница шага: ссылка и узнавание по адресу (путь вместе с «?…»)
    PAGES = {
        "home": (lambda w: url_for("index") + "#sandbox", r"^/(\?|$)"),
        "party": (camp("party"), r"^/campaign/\d+/party(\?|$)"),
        "sheet": (hero("character_view"), r"^/character/\d+(\?|$)"),
        "edit": (lambda w: url_for("character_edit", campaign=w.cid), r"^/character/(new|\d+/edit)"),
        "prepare": (hero("character_prepare"), r"^/character/\d+/prepare"),
        "mine": (fixed("my_characters"), r"^/characters/my"),
        "action": (lambda w: url_for("action", cid=w.cid, actor=f"pc:{w.hero}"), r"^/campaign/\d+/action"),
        "levelup": (lambda w: url_for("levelup", lid=w.levelup_id) if w.levelup_id else url_for("party", cid=w.cid), r"^/levelup/\d+"),
        "rest": (lambda w: url_for("rest_dice", rid=w.rest_id, chid=w.hero) if w.rest_id else url_for("party", cid=w.cid), r"^/rest/\d+"),
        "shape": (lambda w: url_for("character_shape", chid=w.hero), r"^/character/\d+/shape"),
        "journal": (camp("journal"), r"^/campaign/\d+/journal"),
        "calendar": (camp("calendar_page"), r"^/campaign/\d+/calendar"),
        "map": (camp("campaign_map"), r"^/campaign/\d+/map(\?(?!.*\b(f=|tab=fields))|$)"),
        "fields": (camp("campaign_map", tab="fields"), r"^/campaign/\d+/map\?.*tab=fields"),
        "field": (field_url, r"^/campaign/\d+/map\?.*\bf=\d+"),
        "stats": (camp("campaign_stats"), r"^/campaign/\d+/stats"),
        "combats": (camp("combat_reports"), r"^/(campaign/\d+/combats|combat-report/\d+)"),
        "rate": (lambda w: url_for("session_rate", sid=w.session_id) if w.session_id else url_for("index"), r"^/session/\d+/rate"),
        "messages": (fixed("my_messages"), r"^/messages"),
        "notes": (fixed("notes_page"), r"^/notes"),
        "wiki": (fixed("wiki_home"), r"^/wiki(\?|$)"),
        "article": (fixed("wiki_home"), r"^/wiki/(?!publish)."),
        "ref": (fixed("ref_home"), r"^/ref(\?|$)"),
        "refsec": (fixed("ref_section", sec="spells"), r"^/ref/."),
        "models": (fixed("models3d_gallery"), r"^/models"),
        "account": (fixed("account"), r"^/account"),
        "appearance": (fixed("appearance"), r"^/appearance"),
        "search": (fixed("search", q="щит"), r"^/search"),
        # страницы Мастера
        "camp_edit": (camp("campaign_edit"), r"^/campaign/\d+/edit"),
        "npcs": (fixed("npc_list"), r"^/npcs"),
        "npc_new": (lambda w: url_for("npc_edit", campaign=w.cid), r"^/npc/(new|\d+/edit)"),
        "npc": (lambda w: url_for("npc_view", nid=w.npc_id) if w.npc_id else url_for("npc_list"), r"^/npc/\d+(\?|$)"),
        "bestiary": (fixed("bestiary_list"), r"^/bestiary(\?|$)"),
        "monster": (fixed("bestiary_view", ref="srd:goblin"), r"^/bestiary/(m/|new|my/)"),
        "prep": (camp("session_prep_next"), r"^/campaign/\d+/(session/\d+/)?prep"),
        "session_edit": (lambda w: url_for("session_edit", cid=w.cid, sid=w.session_id) if w.session_id else url_for("index"),
                         r"^/campaign/\d+/session/(\d+|new)(\?|$)"),
        "rolls": (camp("gm_rolls"), r"^/campaign/\d+/rolls"),
        "gm_messages": (camp("gm_messages"), r"^/campaign/\d+/messages"),
        "log": (camp("log_view"), r"^/campaign/\d+/log"),
        "tables": (camp("rtables"), r"^/campaign/\d+/tables"),
        "generators": (camp("generators"), r"^/campaign/\d+/generators"),
        "encounter": (camp("campaign_encounter"), r"^/campaign/\d+/encounter"),
        "xp": (camp("xp_give"), r"^/campaign/\d+/xp"),
        "ratings": (camp("session_ratings"), r"^/campaign/\d+/ratings"),
        "rulings": (fixed("rulings_page"), r"^/rulings"),
        "history": (hero("character_history"), r"^/character/\d+/history"),
        "music": (fixed("music_page"), r"^/music"),
        "tv_remote": (fixed("tv_remote"), r"^/tv/remote"),
        "publish": (fixed("publish"), r"^/wiki/publish"),
        "numbers": (fixed("spell_numbers_list"), r"^/spells?/"),
        "ritual": (fixed("ritual_admin"), r"^/admin/ritual"),
        "admin": (fixed("admin"), r"^/admin(\?|$)"),
    }
    a.LEARN_PAGES = PAGES

    def here(page, path):
        return page in PAGES and bool(re.search(PAGES[page][1], path or ""))

    # ---------------- состояние ----------------
    def current():
        """(глава, её шаги, состояние, мир) идущего обучения или None."""
        u = a.current_user()
        if not u["tutorial_on"]:
            return None
        info = info_of(u)
        ch, w = chapter(info.get("ch")), world()
        if ch is None or w is None:         # кампанию удалили руками или главу убрали с сайта
            store({k: v for k, v in info.items() if k == "done"}, 0, 0)
            return None
        return ch, steps_of(ch), info, w

    def next_chapter(ch, info):
        """Следующая непройденная глава полного туториала."""
        lst = chapters()
        rest = lst[lst.index(ch) + 1:]
        return next((c for c in rest if c["key"] not in info.get("done", [])), None) if info.get("run") == "all" else None

    def tutorial_state():
        """Текущий шаг (с засчитыванием уже выполненных) — для окошка туториала."""
        cur = current()
        if cur is None:
            return {"on": False}
        ch, steps, info, w = cur
        step = a.current_user()["tutorial_step"]
        w.path = request.values.get("path", "")
        i = max(0, min(step, len(steps) - 1))
        while i < len(steps) - 1 and steps[i]["check"] and steps[i]["check"](w):
            i += 1
        if i != step:
            store(info, i)
        s, lst = steps[i], chapters()
        after = next_chapter(ch, info)
        acted = s["key"] in info.get("acted", []) and not s["again"]
        page = s["page"]
        out = {"on": True, "i": i, "total": len(steps), "key": s["key"], "kind": s["kind"], "title": s["title"], "text": s["text"],
               "target": s["target"], "event": s["event"], "manual": s["kind"] == "step" and not s["check"],
               "act": s["act"][0] if s["act"] and not acted else None, "page": page, "url": page_url(w, page) if page else "",
               "at": PAGES[page][1] if page in PAGES else "", "run": info.get("run", "one"), "started": info.get("t", 0),
               "chapter": ch["title"], "camp": ch["camp"], "n": lst.index(ch) + 1, "chapters": len(lst),
               "last": s["kind"] == "outro" and after is None, "next": after["title"] if after else "", "cid": w.cid}
        if s["kind"] == "intro":
            out["sign"] = str(app.jinja_env.globals["camp_sign"](w.cid))
        return out

    def begin(ch, info):
        """Войти в главу и вернуть адрес, где она начинается."""
        enter(ch, info)
        return page_url(world(), ch["start"])

    def leave(info, done=False, seat=False):
        """Обучение закончено или пропущено: окошко убрано, учебного мира больше нет."""
        u = a.current_user()
        delete_worlds(u["id"])
        if seat:
            get_db().execute("UPDATE ritual_seat SET stage = 'password' WHERE uid = ? AND alias != ''"
                             " AND rid IN (SELECT id FROM ritual_run WHERE phase != 'done')", (u["id"],))
        store({"done": info.get("done", [])}, 0, 0)

    def sign(ch):
        return campaign_sign.svg(campaign_sign.mark_of(get_db(), ch["sign"]))

    def finished(info, ch):
        done = [k for k in info.get("done", []) if k != ch["key"]]
        return dict(info, done=done + [ch["key"]])

    @app.route("/learn")
    @a.login_required
    def learn_page():
        """Страница «Обучение»: все главы роли по разделам."""
        if a.ritual_novice_seat():
            return redirect(url_for("index"))
        u, lst = a.current_user(), chapters()
        info = info_of(u)
        done = [c["key"] for c in lst if c["key"] in info.get("done", [])]
        now_key = info.get("ch") if world_id() else None
        groups = []
        for c in lst:
            if not groups or groups[-1][0] != c["group"]:
                groups.append((c["group"], []))
            groups[-1][1].append(dict(c, done=c["key"] in done, mark=sign(c)))
        left = chapter(now_key)
        return render_template("learn.html", groups=groups, total=len(lst), done=len(done), now=left, now_sign=sign(left) if left else "",
                               first=next((c for c in lst if c["key"] not in done), lst[0]), running=u["tutorial_on"])

    @app.route("/tutorial/leave", methods=["POST"])
    @a.login_required
    def tutorial_leave():
        """Закончить начатую и отложенную главу: учебная кампания убирается с главной."""
        if a.ritual_novice_seat():
            abort(409)
        leave(info_of(a.current_user()))
        return redirect(url_for("learn_page"))

    @app.route("/tutorial/start", methods=["POST"])
    @a.login_required
    def tutorial_start():
        """Начать: ch — одна глава; без неё — полный туториал (с первой непройденной, restart=1 — с самого начала).
        resume=1 — продолжить с того же места. После ритуала всегда полный и с начала."""
        f, u = request.form, a.current_user()
        info, seat = info_of(u), a.ritual_novice_seat()
        # за столом ритуала повторное «Начать» (две вкладки, «назад» в браузере) продолжает, а не сбрасывает пройденное
        if (u["tutorial_on"] if seat else f.get("resume")) and world_id() and chapter(info.get("ch")):
            store(info, None, 1)
            cur = current()
            s = cur[1][max(0, min(a.current_user()["tutorial_step"], len(cur[1]) - 1))]
            return redirect(page_url(cur[3], s["page"] or cur[0]["start"]))
        done = [] if seat or f.get("restart") else info.get("done", [])
        stamp = int(time.time() * 1000)
        if f.get("ch") and not seat:
            ch = chapter(f.get("ch"))
            if ch is None:
                abort(404)
            return redirect(begin(ch, {"run": "one", "t": stamp, "done": done}))
        lst = chapters()
        if all(c["key"] in done for c in lst):
            done = []
        first = next(c for c in lst if c["key"] not in done)
        return redirect(begin(first, {"run": "all", "t": stamp, "done": done}))

    @app.route("/tutorial/state")
    @a.login_required
    def tutorial_state_view():
        return tutorial_state()

    @app.route("/tutorial/step", methods=["POST"])
    @a.login_required
    def tutorial_step():
        """next — «Дальше» и нажатие на подсвеченное; act — действие «за Мастера»; pause — прерваться; finish — закончить;
        skip — пропустить (what: chapter — эту главу, all — всё обучение)."""
        st = tutorial_state()
        if not st["on"]:
            return {"on": False}
        ch, steps, info, w = current()
        s, action, same = steps[st["i"]], request.form.get("action"), request.form.get("key") == st["key"]
        seat = a.ritual_novice_seat()
        after = next_chapter(ch, info)
        if action == "next" and same:
            if s["kind"] == "outro" and after:
                return {"on": True, "go": begin(after, finished(info, ch))}
            if s["kind"] == "intro" and ch.get("scene"):
                ch["scene"](w)
                store(dict(info, log0=hushed(w), **w.keep), 1)
                return {"on": True, "go": page_url(w, ch["start"])}
            # Шаг с проверкой засчитывается сам, когда нужное действительно случилось в учебном мире: запросами его не прощёлкать
            if s["kind"] != "outro" and not s["check"]:
                store(info, st["i"] + 1)
        elif action == "act" and same and s["act"] and (s["again"] or s["key"] not in info.get("acted", [])):
            s["act"][1](w)
            get_db().commit()
            store(dict(info, acted=info.get("acted", []) + [s["key"]], **w.keep))
        elif action == "pause":
            store(info, None, 0)
        elif action == "finish":
            if not st["last"]:
                abort(409)
            leave(finished(info, ch), seat=bool(seat))
            return {"on": False, "go": url_for("ritual_player") if seat else url_for("learn_page")}
        elif action == "skip":
            if request.form.get("what") == "chapter" and after:
                return {"on": True, "go": begin(after, info)}
            leave(info, seat=bool(seat))
            return {"on": False, "go": url_for("ritual_player") if seat else url_for("learn_page")}
        return tutorial_state()

    a.tutorial_start, a.tutorial_state, a.tutorial_delete, a.tutorial_cid = tutorial_start, tutorial_state, delete_world, world_id
    a.TUTORIAL_PLAYER, a.TUTORIAL_GM = FLAT[False], FLAT[True]
    a.learn_here = here
    app.jinja_env.globals["learn_count"] = lambda: len(chapters())
    app.jinja_env.globals["LEARN_SKIP_AFTER"] = SKIP_AFTER
