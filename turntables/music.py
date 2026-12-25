"""Плеер фоновой музыки Мастера: медиатека (музыка, фон, разовые звуки), плейлисты с метками, звук на ТВ, у Мастера, у игроков.

Расписание и переходы — turntables/music_core.py; звук и пульт — static/music.js; медиатека — templates/music.html,
окно плеера — templates/music_window.html. Состояние одно на сайт (как экран телевизора): Мастер один.
Опросы /live (Мастер, игроки) и /tv/state (телевизор) получают music_payload(); окно плеера спрашивает /music/state."""
import json
import os
import shutil
import time
import uuid

from flask import abort, flash, redirect, render_template, request, send_from_directory, url_for

from turntables import music_core as C

SCHEMA = """
CREATE TABLE IF NOT EXISTS music_tracks (      -- медиатека плеера: музыка, фон (дождь, костёр), разовые звуки
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL DEFAULT 'music',     -- music | ambient | sfx
    name        TEXT NOT NULL DEFAULT '',
    artist      TEXT NOT NULL DEFAULT '',
    file        TEXT NOT NULL,                     -- в data/music; «static:имя» — встроенный файл из static/
    size        INTEGER NOT NULL DEFAULT 0,
    duration    REAL,                              -- секунды; узнаёт браузер (NULL — ещё не знаем)
    gain        INTEGER NOT NULL DEFAULT 100,      -- громкость трека, % (выравнивает тихие и громкие файлы)
    tin         REAL NOT NULL DEFAULT 0,           -- обрезка: с какой секунды играть
    tout        REAL NOT NULL DEFAULT 0,           --          до какой (0 — до конца)
    tags        TEXT NOT NULL DEFAULT '',          -- метки через запятую: по ним трек попадает в плейлисты
    pack        TEXT NOT NULL DEFAULT '',          -- встроенный звук из static/sounds/player/pack.json: его ключ
    takes       TEXT NOT NULL DEFAULT '[]',        --   его версии [{f, gain, dur}]
    take        INTEGER NOT NULL DEFAULT 0,        --   какая версия звучит
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS music_pack_seen (   -- встроенные звуки, уже добавленные в медиатеку: удалённый Мастером сам не вернётся
    key     TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS music_playlists (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    icon        TEXT NOT NULL DEFAULT 'u-bell',
    tags        TEXT NOT NULL DEFAULT '',          -- треки с любой из этих меток входят сами
    tracks      TEXT NOT NULL DEFAULT '[]',        -- добавленные вручную, по порядку
    xfade       REAL NOT NULL DEFAULT 4,           -- плавный переход между треками, секунды
    shuffle     INTEGER NOT NULL DEFAULT 0,
    repeat      TEXT NOT NULL DEFAULT 'all',       -- all | one | none
    ambient     TEXT NOT NULL DEFAULT '[]',        -- свой фон: [{t, v}] — включается вместе с плейлистом
    maps        TEXT NOT NULL DEFAULT '',          -- карты, на которых предложить этот плейлист: id через запятую
    pos         INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS music_state (       -- что звучит сейчас; одна строка
    id      INTEGER PRIMARY KEY CHECK (id = 1),
    data    TEXT NOT NULL DEFAULT '{}',
    rev     INTEGER NOT NULL DEFAULT 0,            -- версия состояния (запись только поверх той, что прочли)
    lib     INTEGER NOT NULL DEFAULT 0             -- версия медиатеки: пульт перечитывает её, когда она меняется
);
"""
FILE_MAX_BYTES = 150 * 1024 * 1024
HOLD_TTL = 8          # секунд без вестей с экрана — считаем, что материал со звуком доиграл
HOLD_TAIL = 6         # столько секунд после конца состояние ещё несёт «звук смолк»: музыка возвращается плавно
EXT = {"mp3", "ogg", "oga", "m4a", "wav", "flac", "opus", "aac", "webm"}
KINDS = {"music": "Музыка", "ambient": "Фон", "sfx": "Разовые звуки"}
ICONS = [("u-potion", "Таверна"), ("u-home", "Город"), ("u-compass", "Дорога"), ("u-leaf", "Лес"), ("u-torch", "Подземелье"),
         ("u-combat", "Бой"), ("u-crown", "Босс"), ("u-hourglass", "Напряжение"), ("u-heart", "Грусть"), ("u-celebrate", "Победа"),
         ("u-skull", "Ужас"), ("u-magic", "Магия"), ("u-gem", "Сокровищница"), ("u-map", "Путешествие"), ("u-sun", "Утро"),
         ("u-bell", "Другое")]
ICON_IDS = {i for i, _ in ICONS}
DEFAULT_PLAYLISTS = [("Таверна", "u-potion"), ("Город", "u-home"), ("Дорога", "u-compass"), ("Лес", "u-leaf"),
                     ("Подземелье", "u-torch"), ("Бой", "u-combat"), ("Босс", "u-crown"), ("Напряжение", "u-hourglass"),
                     ("Грусть", "u-heart"), ("Победа", "u-celebrate")]
# громкость костра 275 %: при ползунке 60 — как фоны вкладки «Звуки плеера» (запись тихая, −43 LUFS, и с пиками треска: выше нельзя)
BUILTIN = [("ambient", "Костёр", "static:campfire.ogg", "таверна, лагерь, ночь", 275)]
GAIN_MAX = 1000                 # громкость трека, %: тихим встроенным записям нужно больше 200
PACK_DIR = "sounds/player"      # static/sounds/player: встроенные фоны и разовые звуки с версиями


def upgrade(db):
    """Столбцы встроенных звуков в базе прежней версии."""
    cols = {r[1] for r in db.execute("PRAGMA table_info(music_tracks)")}
    for col, decl in (("pack", "TEXT NOT NULL DEFAULT ''"), ("takes", "TEXT NOT NULL DEFAULT '[]'"), ("take", "INTEGER NOT NULL DEFAULT 0")):
        if col not in cols:
            db.execute(f"ALTER TABLE music_tracks ADD COLUMN {col} {decl}")
    db.execute("CREATE TABLE IF NOT EXISTS music_pack_seen (key TEXT PRIMARY KEY)")


def take_cols(k):
    """Версия встроенного звука → файл, громкость трека (%), длина."""
    return "static:" + PACK_DIR + "/" + k["f"], int(C.clamp(k.get("gain"), 0, GAIN_MAX, 100)), k.get("dur")


def jload(s, d):
    try:
        v = json.loads(s or "")
    except (TypeError, ValueError):
        return d
    return v if isinstance(v, type(d)) else d


def norm_tags(s):
    """«Бой, эпичное ,бой» → «бой, эпичное»: строчные, без повторов."""
    out = []
    for t in (s or "").replace(";", ",").split(","):
        t = " ".join(t.split()).casefold()[:30]
        if t and t not in out:
            out.append(t)
    return ", ".join(out[:20])


def tag_list(s):
    return [t for t in (s or "").split(", ") if t]


def install(a):
    app, get_db, now = a.app, a.get_db, a.now
    FILE_DIR = os.path.join(a.DATA_DIR, "music")
    os.makedirs(FILE_DIR, exist_ok=True)
    PACK_FILE = os.path.join(a.BASE_DIR, "static", *PACK_DIR.split("/"), "pack.json")
    synced = set()
    seen = {}                       # когда телевизор последний раз спрашивал звук (/tv/state раз в 1,5 с): открыт ли он
    a.TV_OPEN_ENDPOINTS.update({"music_file", "music_track_meta", "music_state", "music_hold"})

    # ---------------- данные ----------------
    def seed(db):
        st = C.default_state()
        if not db.execute("INSERT OR IGNORE INTO music_state (id, data) VALUES (1, ?)", (json.dumps(st),)).rowcount:
            return              # строка уже есть: её создал другой запрос, пришедший в ту же секунду
        if not db.execute("SELECT 1 FROM music_playlists").fetchone():
            for i, (name, icon) in enumerate(DEFAULT_PLAYLISTS):
                db.execute("INSERT INTO music_playlists (name, icon, tags, pos, created_at) VALUES (?, ?, ?, ?, ?)",
                           (name, icon, name.casefold(), i, now()))
        for kind, name, file, tags, gain in BUILTIN:
            if os.path.isfile(os.path.join(a.BASE_DIR, "static", file.split(":", 1)[1])):
                db.execute("INSERT INTO music_tracks (kind, name, file, tags, gain, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                           (kind, name, file, tags, gain, now()))
        battle = db.execute("SELECT id FROM music_playlists WHERE name = 'Бой'").fetchone()
        if battle:
            st["battle"]["pl"] = battle["id"]
            db.execute("UPDATE music_state SET data = ? WHERE id = 1", (json.dumps(st),))

    def ready():
        """Столбцы встроенных звуков и сами звуки: один раз на базу и на версию pack.json."""
        try:
            key = (a.DB_PATH, os.path.getmtime(PACK_FILE))
        except OSError:
            key = (a.DB_PATH, None)
        if key in synced:
            return
        db = get_db()
        upgrade(db)
        if db.execute("INSERT OR IGNORE INTO music_pack_seen (key) VALUES ('fix:builtin-gain')").rowcount:   # один раз: костёр был еле слышен
            for _, _, file, _, gain in BUILTIN:
                db.execute("UPDATE music_tracks SET gain = ? WHERE file = ? AND gain = 100", (gain, file))
        if key[1] is not None:
            sync_pack(db)
        if db.execute("INSERT OR IGNORE INTO music_pack_seen (key) VALUES ('fix:pack-gain-1000')").rowcount:
            # один раз: сайт, сверивший новый список версий ещё прежним кодом, срезал громкость тихих фонов до 200 %
            for r in db.execute("SELECT id, takes, take FROM music_tracks WHERE pack != ''").fetchall():
                ks = jload(r["takes"], [])
                if ks:
                    db.execute("UPDATE music_tracks SET gain = ? WHERE id = ?", (take_cols(ks[min(max(r["take"], 0), len(ks) - 1)])[1], r["id"]))
        db.commit()
        synced.add(key)

    def sync_pack(db):
        """Новые встроенные звуки — в медиатеку; у прежних — свежий список версий (выбранная версия остаётся)."""
        try:
            with open(PACK_FILE, encoding="utf-8") as fh:
                sounds = json.load(fh).get("sounds", [])
        except (OSError, ValueError, AttributeError):
            return
        have = {r["pack"]: r for r in db.execute("SELECT id, pack, takes, take FROM music_tracks WHERE pack != ''")}
        changed = False
        for s in sounds:
            takes = [k for k in s.get("takes", []) if isinstance(k, dict) and k.get("f")]
            if not takes or s.get("kind") not in KINDS or not s.get("key"):
                continue
            tj = json.dumps(takes, ensure_ascii=False)
            r = have.get(s["key"])
            if r is not None:
                if r["takes"] != tj:
                    i = min(max(r["take"], 0), len(takes) - 1)
                    db.execute("UPDATE music_tracks SET takes = ?, take = ?, file = ?, gain = ?, duration = ? WHERE id = ?",
                               (tj, i, *take_cols(takes[i]), r["id"]))
                    changed = True
            elif db.execute("INSERT OR IGNORE INTO music_pack_seen (key) VALUES (?)", (s["key"],)).rowcount:
                db.execute("INSERT INTO music_tracks (kind, name, file, gain, duration, tags, pack, takes, created_at)"
                           " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (s["kind"], str(s.get("name") or s["key"])[:120], *take_cols(takes[0]), norm_tags(s.get("tags", "")),
                            s["key"], tj, now()))
                changed = True
        if changed:
            db.execute("UPDATE music_state SET lib = lib + 1 WHERE id = 1")

    def rows():
        ready()
        return {r["id"]: dict(r) for r in get_db().execute("SELECT * FROM music_tracks")}

    def core(tr):
        return {tid: {"id": tid, "dur": r["duration"], "tin": r["tin"], "tout": r["tout"]} for tid, r in tr.items()}

    def playlists():
        return [dict(r) for r in get_db().execute("SELECT * FROM music_playlists ORDER BY pos, id")]

    def playlist(pid):
        r = get_db().execute("SELECT * FROM music_playlists WHERE id = ?", (pid,)).fetchone()
        return dict(r) if r else None

    def order_of(pl, tr):
        """Треки плейлиста: сначала добавленные вручную (по порядку), потом подходящие по меткам (по названию)."""
        music = {tid: r for tid, r in tr.items() if r["kind"] == "music"}
        if pl is None:              # «Вся музыка»
            return sorted(music, key=lambda t: (music[t]["name"].casefold(), t))
        out = [t for t in jload(pl["tracks"], []) if t in music]
        want = set(tag_list(pl["tags"]))
        if want:
            out += sorted((t for t, r in music.items() if t not in out and want & set(tag_list(r["tags"]))),
                          key=lambda t: (music[t]["name"].casefold(), t))
        return out

    def combat_now():
        r = get_db().execute("SELECT c.id FROM combats c JOIN campaigns k ON k.id = c.campaign_id"
                             " WHERE k.sandbox_user IS NULL ORDER BY c.id DESC LIMIT 1").fetchone()
        return r["id"] if r else None

    def play_playlist(st, t, tr, pid, track=None, fade=None):
        pl = playlist(pid) if pid else None
        if pid and pl is None:
            return False
        order = order_of(pl, tr)
        ok = C.start(st, t, core(tr), order, pl=pid or None, track=track, repeat=pl["repeat"] if pl else "all",
                     shuffle=bool(pl["shuffle"]) if pl else False, xf=pl["xfade"] if pl else 4.0, fade=fade)
        amb = [w for w in jload(pl["ambient"], []) if isinstance(w, dict) and w.get("t") in tr] if pl else []
        if ok and amb:
            C.set_layers(st, t, amb)
        return ok

    def tick(st, t, tr):
        """Ход времени плюс бой: начался — свой плейлист, кончился — вернуть то, что играло."""
        changed = C.resolve(st, t, core(tr))
        b = st["battle"]
        if b["auto"] and b["pl"]:
            cb = combat_now()
            if cb and b["combat"] != cb:
                c = st["cur"] or st["paused"]
                b["back"] = None if c and c.get("pl") == b["pl"] else C.snapshot(st, t)
                if not (st["cur"] and st["cur"].get("pl") == b["pl"]):
                    play_playlist(st, t, tr, b["pl"])
                b["combat"] = cb
                changed = True
            elif not cb and b["combat"]:
                c = st["cur"] or st["paused"]
                if b["back"] is not None and c and c.get("pl") == b["pl"]:     # Мастер не переключал музыку сам
                    C.restore(st, t, b["back"], core(tr))
                b["combat"], b["back"] = None, None
                changed = True
        return changed

    def load():
        ready()
        db = get_db()
        r = db.execute("SELECT * FROM music_state WHERE id = 1").fetchone()
        if r is None:
            seed(db)
            db.commit()
            r = db.execute("SELECT * FROM music_state WHERE id = 1").fetchone()
        return C.clean(jload(r["data"], {})), r["rev"], r["lib"]

    def save(st, rev):
        cur = get_db().execute("UPDATE music_state SET data = ?, rev = rev + 1 WHERE id = 1 AND rev = ?",
                               (json.dumps(st, ensure_ascii=False), rev))
        return cur.rowcount == 1

    def change(fn=None):
        """Прочесть, сдвинуть ко времени, применить fn(st, t, tracks), сохранить. Если запись опередили — ещё раз."""
        for _ in range(5):
            st, rev, lib = load()
            t, tr = time.time(), rows()
            changed = tick(st, t, tr)
            res = fn(st, t, tr) if fn else None
            if fn and res is False and not changed:
                return st, False, lib
            if not (changed or fn) or save(st, rev):
                get_db().commit()
                return st, res, lib
        return st, False, lib

    def bump_lib():
        get_db().execute("UPDATE music_state SET lib = lib + 1 WHERE id = 1")

    def src(r):
        if r["file"].startswith("static:"):
            return url_for("static", filename=r["file"].split(":", 1)[1])
        return url_for("music_file", tid=r["id"], v=r["file"][:8])

    def audible(st):
        ids = {v["t"] for v in st["voices"]} | {l["t"] for l in st["layers"]} | {s["t"] for s in st["sfx"]}
        if st["cur"] and st["cur"].get("next"):
            ids.add(st["cur"]["next"])
        return ids | a.vtt_heard()           # и звук мест на поле (turntables/vtt_sound.py)

    def gain(r):
        return round(max(0, min(GAIN_MAX, r["gain"])) / 100, 2)

    def hold_state(t):
        """У материала Мастера на экране идёт свой звук (видео, запись): музыка отходит на задний план на всех устройствах.
        Экран подтверждает это каждые несколько секунд (/music/hold); замолчал — музыка возвращается сама."""
        h = seen.get("hold")
        if not h:
            return None
        if not h["end"] and t - h["beat"] >= HOLD_TTL:
            h["end"] = h["beat"] + HOLD_TTL
        if not h["end"]:
            return {"on": True, "at": round(h["at"], 3)}
        return {"on": False, "at": round(h["end"], 3)} if t - h["end"] < HOLD_TAIL else None

    def payload(role, st=None, lib=None, tr=None):
        """Для экрана: role — gm (Мастер: пульт и окно плеера), tv, pl (игроки)."""
        if st is None:
            st, _, lib = change()
        tr = rows() if tr is None else tr
        t = time.time()
        if role == "tv":
            seen["tv"] = t
        on = st["out"]["gm" if role == "gm" else role]
        out = {"now": round(t, 3), "on": bool(on), "vol": st["vol"], "sfx_vol": st["sfx_vol"], "duck": st["duck"]}
        held = hold_state(t)
        if held:
            out["hold"] = held
        tid = C.current_track(st, t)
        if st["nowline"] and st["cur"] and tid in tr:
            out["line"] = {"title": tr[tid]["name"], "artist": tr[tid]["artist"]}
        if on or role == "gm":
            out["voices"] = [{"id": v["id"], "src": src(tr[v["t"]]), "at": v["at"], "off": v["off"], "end": v["end"], "fin": v["fin"],
                              "oat": v["oat"], "fout": v["fout"], "g": gain(tr[v["t"]]), "t": v["t"]} for v in st["voices"] if v["t"] in tr]
            out["layers"] = [{"t": l["t"], "src": src(tr[l["t"]]), "v": l["v"], "on": l["on"], "at": l["at"], "g": gain(tr[l["t"]])}
                             for l in st["layers"] if l["t"] in tr]
            out["sfx"] = [{"id": s["id"], "src": src(tr[s["t"]]), "at": s["at"], "v": s["v"], "g": gain(tr[s["t"]])}
                          for s in st["sfx"] if s["t"] in tr]
            out["places"] = [{"id": p["id"], "src": src(tr[p["t"]]), "v": p["v"], "g": gain(tr[p["t"]])} for p in a.vtt_places() if p["t"] in tr]
            nxt = st["cur"].get("next") if st["cur"] else None
            out["next"] = src(tr[nxt]) if nxt in tr else ""
        if role != "gm":
            return out
        c = st["cur"] or st["paused"]
        out.update(lib=lib, out=st["out"], nowline=st["nowline"], fade=st["fade"], tv_live=t - seen.get("tv", 0) < 10,
                   battle={k: st["battle"][k] for k in ("pl", "auto")} | {"active": bool(st["battle"]["combat"])})
        if c and tid in tr:
            r, (tin, end) = tr[tid], C.bounds(core(tr)[tid])
            _, v, idx = C.now_playing(st, t) if st["cur"] else (None, None, c["idx"])
            order = c.get("porder") or c["order"] if st["cur"] and v and v["id"] != st["cur"]["vid"] else c["order"]
            pl = playlist(c["pl"]) if c.get("pl") else None
            out["track"] = {"t": tid, "title": r["name"], "artist": r["artist"], "tin": tin, "end": end, "dur": r["duration"],
                            "playing": st["cur"] is not None, "pos": round(C.position(st, t), 2),
                            "at": v["at"] if v else None, "off": v["off"] if v else None,
                            "pl": c.get("pl"), "pl_name": pl["name"] if pl else "Вся музыка", "pl_icon": pl["icon"] if pl else "u-bell",
                            "idx": idx, "order": order, "repeat": c["repeat"], "shuffle": c["shuffle"]}
        sug = suggestion(st)
        if sug:
            out["suggest"] = sug
        return out

    def suggestion(st):
        """На телевизоре открыта карта, к которой привязан плейлист, — предложить его (молча не включаем)."""
        scr = get_db().execute("SELECT page, arg FROM tv_screen WHERE id = 1").fetchone()
        if not scr or scr["page"] != "map" or not scr["arg"].isdigit():
            return None
        playing = (st["cur"] or {}).get("pl")
        for pl in playlists():
            if scr["arg"] in pl["maps"].split(",") and pl["id"] != playing:
                m = get_db().execute("SELECT title FROM campaign_maps WHERE id = ?", (int(scr["arg"]),)).fetchone()
                return {"pl": pl["id"], "name": pl["name"], "icon": pl["icon"], "map": int(scr["arg"]),
                        "map_title": m["title"] if m else ""}
        return None

    a.music_payload = payload
    a.music_play = lambda pid: change(lambda st, t, tr: play_playlist(st, t, tr, pid))          # плейлист фазы босса (turntables/boss_phases.py)
    a.music_tv_live = lambda: time.time() - seen.get("tv", 0) < 10

    def library():
        tr = rows()
        tracks = sorted(tr.values(), key=lambda r: (r["kind"] != "music", r["name"].casefold(), r["id"]))
        pls = []
        for pl in playlists():
            ids = order_of(pl, tr)
            pls.append({"id": pl["id"], "name": pl["name"], "icon": pl["icon"], "tags": tag_list(pl["tags"]),
                        "tracks": jload(pl["tracks"], []), "ids": ids, "xfade": pl["xfade"], "shuffle": bool(pl["shuffle"]),
                        "repeat": pl["repeat"], "ambient": jload(pl["ambient"], []),
                        "maps": [int(x) for x in pl["maps"].split(",") if x.isdigit()],
                        "length": round(sum(tr[t]["duration"] or 0 for t in ids))})
        tags = sorted({t for r in tr.values() for t in tag_list(r["tags"])} | {t for p in pls for t in p["tags"]})
        return {"tracks": [{"id": r["id"], "kind": r["kind"], "name": r["name"], "artist": r["artist"], "tags": tag_list(r["tags"]),
                            "dur": r["duration"], "gain": r["gain"], "tin": r["tin"], "tout": r["tout"], "src": src(r),
                            "builtin": r["file"].startswith("static:"), "size": r["size"],
                            "vers": len(jload(r["takes"], [])), "take": r["take"]} for r in tracks],
                "playlists": pls, "tags": tags, "all": order_of(None, tr)}

    # ---------------- пульт ----------------
    def num(name, default=None):
        try:
            return float(request.form.get(name, ""))
        except ValueError:
            return default

    def flag(name):
        v = request.form.get(name)
        return None if v is None else v == "1"

    @app.route("/music/state")
    @a.login_required
    def music_state():
        u = a.current_user()
        role = "gm" if u["is_admin"] else "tv" if a.is_spectator() else "pl"
        return payload(role)

    @app.route("/music/control", methods=["POST"])
    @a.admin_required
    def music_control():
        f, act = request.form, request.form.get("action", "")
        tid = f.get("t", type=int)

        def run(st, t, tr):
            ct = core(tr)
            if act == "play":
                pid = f.get("pl", type=int)
                return play_playlist(st, t, tr, pid, track=tid if tid in tr else None)
            if act == "toggle":
                if st["cur"]:
                    return C.pause(st, t)
                if st["paused"]:
                    return C.resume(st, t, ct)
                return play_playlist(st, t, tr, None)
            if act == "pause":
                return C.pause(st, t)
            if act == "resume":
                return C.resume(st, t, ct)
            if act == "stop":
                return C.stop(st, t)
            if act in ("next", "prev"):
                return C.skip(st, t, ct, back=act == "prev")
            if act == "seek":
                return C.seek(st, t, ct, num("pos", 0))
            if act == "jump":
                return C.jump(st, t, ct, f.get("idx", -1, type=int))
            if act == "repeat":
                return C.set_repeat(st, f.get("mode", ""), t)
            if act == "shuffle":
                return C.set_shuffle(st, flag("on"), t)
            if act == "vol":
                st["vol"] = int(C.clamp(num("v"), 0, 100, st["vol"]))
                return True
            if act == "sfx_vol":
                st["sfx_vol"] = int(C.clamp(num("v"), 0, 100, st["sfx_vol"]))
                return True
            if act == "duck":
                return C.duck(st, t, flag("on"), num("lvl"))
            if act == "layer":
                if tid not in tr or tr[tid]["kind"] == "sfx":
                    return False
                return C.layer(st, t, tid, flag("on"), num("v"))
            if act == "layers_off":
                return C.set_layers(st, t, [])
            if act == "sfx":
                return tid in tr and C.sfx(st, t, tid, num("v"))
            if act == "out":
                key = f.get("key", "")
                if key not in st["out"]:
                    return False
                st["out"][key] = bool(flag("on"))
                return True
            if act == "nowline":
                st["nowline"] = bool(flag("on"))
                return True
            if act == "fade":
                st["fade"] = C.clamp(num("v"), 0, C.XFADE_MAX, st["fade"])
                return True
            if act == "battle":
                b = st["battle"]
                if "pl" in f:
                    pid = f.get("pl", type=int)
                    b["pl"] = pid if pid and playlist(pid) else None
                if flag("auto") is not None:
                    b["auto"] = bool(flag("auto"))
                    b["combat"], b["back"] = (combat_now(), None) if b["auto"] else (None, None)   # идущий бой не трогаем
                return True
            return False
        st, res, lib = change(run)
        if res is False:
            return {"ok": False, "error": "Не получилось: нечего играть или команда устарела.", "music": payload("gm", st, lib)}, 400
        return {"ok": True, "music": payload("gm", st, lib)}

    # ---------------- медиатека ----------------
    @app.route("/music")
    @a.admin_required
    def music_page():
        load()
        maps = [dict(r) for r in get_db().execute(
            "SELECT m.id, m.title, k.name AS camp FROM campaign_maps m JOIN campaigns k ON k.id = m.campaign_id"
            " WHERE k.sandbox_user IS NULL ORDER BY k.status = 'finished', k.number DESC, m.title COLLATE NOCASE")]
        sfiles = [dict(r) for r in get_db().execute(
            "SELECT f.id, f.name, s.number, k.name AS camp FROM session_files f JOIN sessions s ON s.id = f.session_id"
            " JOIN campaigns k ON k.id = f.campaign_id WHERE f.kind = 'audio' ORDER BY f.id DESC LIMIT 60")]
        return render_template("music.html", lib=library(), kinds=KINDS, icons=ICONS, maps=maps, session_files=sfiles,
                               max_mb=FILE_MAX_BYTES // (1024 * 1024), accept=",".join("." + e for e in sorted(EXT)))

    @app.route("/music/window")
    @a.admin_required
    def music_window():
        """Окно плеера: открывается кнопкой с нотой и не закрывается при переходах по сайту — звук у Мастера идёт отсюда."""
        load()
        return render_template("music_window.html")

    @app.route("/music/lib")
    @a.admin_required
    def music_lib():
        return library()

    def done(msg=None):
        bump_lib()
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True, "lib": library()}
        if msg:
            flash(msg, "ok")
        return redirect(safe_back())

    def safe_back():
        return a.safe_next(request.form.get("next")) if request.form.get("next") else url_for("music_page")

    @app.route("/music/upload", methods=["POST"])
    @a.admin_required
    def music_upload():
        load()
        kind = request.form.get("kind", "music")
        kind = kind if kind in KINDS else "music"
        tags = norm_tags(request.form.get("tags", ""))
        added, errors = [], []
        for up in request.files.getlist("file"):
            if not up or not up.filename:
                continue
            ext = up.filename.rsplit(".", 1)[-1].lower() if "." in up.filename else ""
            if ext not in EXT:
                errors.append(f"«{up.filename}»: это не звуковой файл.")
                continue
            up.stream.seek(0, os.SEEK_END)
            size = up.stream.tell()
            up.stream.seek(0)
            if size > FILE_MAX_BYTES:
                errors.append(f"«{up.filename}» больше {FILE_MAX_BYTES // (1024 * 1024)} МБ.")
                continue
            name = f"{uuid.uuid4().hex}.{ext}"
            up.save(os.path.join(FILE_DIR, name))
            title = " ".join(os.path.splitext(os.path.basename(up.filename))[0].replace("_", " ").split())[:120] or "Трек"
            added.append(get_db().execute(
                "INSERT INTO music_tracks (kind, name, file, size, tags, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (kind, title, name, size, tags, now())).lastrowid)
        bump_lib()
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": not errors, "errors": errors, "added": added, "lib": library()}
        for e in errors:
            flash(e, "error")
        if added:
            flash(f"Загружено файлов: {len(added)}.", "ok")
        return redirect(url_for("music_page", kind=kind))

    @app.route("/music/import", methods=["POST"])
    @a.admin_required
    def music_import():
        """Звук из «Файлов сессии» (например, песня вступления) — копией в медиатеку."""
        load()
        kind = request.form.get("kind", "music")
        kind = kind if kind in KINDS else "music"
        n = 0
        for fid in request.form.getlist("fid", type=int):
            r = get_db().execute("SELECT * FROM session_files WHERE id = ? AND kind = 'audio'", (fid,)).fetchone()
            if r is None:
                continue
            path = os.path.join(a.SESSION_FILE_DIR, r["file"])
            if not os.path.isfile(path):
                continue
            name = f"{uuid.uuid4().hex}.{r['file'].rsplit('.', 1)[-1]}"
            shutil.copyfile(path, os.path.join(FILE_DIR, name))
            meta = jload(r["meta"], {})
            dur = meta.get("duration") if isinstance(meta.get("duration"), (int, float)) else None
            get_db().execute("INSERT INTO music_tracks (kind, name, artist, file, size, duration, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (kind, (meta.get("title") or r["name"])[:120], (meta.get("artist") or "")[:120], name, r["size"], dur, now()))
            n += 1
        return done(f"Добавлено из файлов сессий: {n}." if n else None)

    def get_track(tid):
        r = get_db().execute("SELECT * FROM music_tracks WHERE id = ?", (tid,)).fetchone()
        if r is None:
            abort(404)
        return r

    @app.route("/music/track/<int:tid>", methods=["POST"])
    @a.admin_required
    def music_track_edit(tid):
        load()
        r, f = get_track(tid), request.form
        name = " ".join(f.get("name", r["name"]).split())[:120] or r["name"]
        kind = f.get("kind", r["kind"])
        file, gain, dur, take = r["file"], int(C.clamp(f.get("gain", r["gain"]), 0, GAIN_MAX, r["gain"])), r["duration"], r["take"]
        takes, i = jload(r["takes"], []), f.get("take", type=int)
        if i is not None and i != take and 0 <= i < len(takes):
            (file, gain, dur), take = take_cols(takes[i]), i          # другая версия встроенного звука — со своей громкостью
        get_db().execute("UPDATE music_tracks SET name = ?, artist = ?, kind = ?, tags = ?, gain = ?, tin = ?, tout = ?,"
                         " file = ?, duration = ?, take = ? WHERE id = ?",
                         (name, " ".join(f.get("artist", r["artist"]).split())[:120], kind if kind in KINDS else r["kind"],
                          norm_tags(f.get("tags", r["tags"])), gain,
                          round(C.clamp(f.get("tin", r["tin"]), 0, 36000, 0), 2), round(C.clamp(f.get("tout", r["tout"]), 0, 36000, 0), 2),
                          file, dur, take, tid))
        return done("Сохранено.")

    @app.route("/music/track/<int:tid>/take", methods=["POST"])
    @a.admin_required
    def music_track_take(tid):
        """Версия встроенного звука (кнопки 1, 2, 3 в меню плеера): звучащий слой фона сам переходит на неё."""
        load()
        r = get_track(tid)
        takes, i = jload(r["takes"], []), request.form.get("i", -1, type=int)
        if not 0 <= i < len(takes):
            return {"ok": False, "error": "У этого звука нет такой версии."}, 400
        get_db().execute("UPDATE music_tracks SET take = ?, file = ?, gain = ?, duration = ? WHERE id = ?", (i, *take_cols(takes[i]), tid))
        bump_lib()
        get_db().commit()
        st, _, lib = change()
        return {"ok": True, "lib": library(), "music": payload("gm", st, lib)}

    @app.route("/music/track/<int:tid>/delete", methods=["POST"])
    @a.admin_required
    def music_track_delete(tid):
        r = get_track(tid)
        get_db().execute("DELETE FROM music_tracks WHERE id = ?", (tid,))
        for pl in playlists():
            ids = [t for t in jload(pl["tracks"], []) if t != tid]
            amb = [w for w in jload(pl["ambient"], []) if isinstance(w, dict) and w.get("t") != tid]
            get_db().execute("UPDATE music_playlists SET tracks = ?, ambient = ? WHERE id = ?", (json.dumps(ids), json.dumps(amb), pl["id"]))
        if not r["file"].startswith("static:"):
            try:
                os.remove(os.path.join(FILE_DIR, r["file"]))
            except OSError:
                pass
        change()                 # играющий трек уйдёт, плейлист продолжится со следующего
        return done(f"«{r['name']}» удалён.")

    @app.route("/music/hold", methods=["POST"])
    @a.login_required
    def music_hold():
        """Экран сообщает: у материала пошёл звук (on=1, повторяет, пока он идёт) или он смолк (on=0)."""
        if not (a.current_user()["is_admin"] or a.is_spectator()):
            abort(403)
        t, h = time.time(), seen.get("hold")
        if request.form.get("on") == "1":
            if h and not h["end"] and t - h["beat"] < HOLD_TTL:
                h["beat"] = t
            else:
                seen["hold"] = {"at": t, "beat": t, "end": 0}
        elif h and not h["end"]:
            h["end"] = t
        return {"ok": True}

    @app.route("/music/track/<int:tid>/meta", methods=["POST"])
    @a.login_required
    def music_track_meta(tid):
        """Длину файла узнаёт браузер (Мастера при загрузке или телевизора при первом проигрывании)."""
        if not (a.current_user()["is_admin"] or a.is_spectator()):
            abort(403)
        r = get_track(tid)
        d = num("duration")
        if d is None or not 0.2 < d < 6 * 3600:
            return {"ok": False}, 400
        if r["duration"] is None or abs(r["duration"] - d) > .5:
            get_db().execute("UPDATE music_tracks SET duration = ? WHERE id = ?", (round(d, 2), tid))
            bump_lib()
            get_db().commit()
        return {"ok": True}

    @app.route("/music/file/<int:tid>")
    @a.login_required
    def music_file(tid):
        """Файл: Мастеру — всегда; телевизору и игрокам — только звучащий сейчас (и следующий), если звук идёт к ним."""
        r = get_track(tid)
        u = a.current_user()
        if not u["is_admin"]:
            st, _, _ = change()
            role = "tv" if a.is_spectator() else "pl"
            if not st["out"][role] or tid not in audible(st):
                abort(403)
        resp = send_from_directory(FILE_DIR, r["file"], conditional=True)
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp

    # ---------------- плейлисты ----------------
    @app.route("/music/playlist", methods=["POST"])
    @app.route("/music/playlist/<int:pid>", methods=["POST"])
    @a.admin_required
    def music_playlist_edit(pid=None):
        load()
        f, db = request.form, get_db()
        old = playlist(pid) if pid else None
        if pid and old is None:
            abort(404)
        name = " ".join(f.get("name", old["name"] if old else "").split())[:60]
        if not name:
            if request.headers.get("X-Requested-With") == "fetch":
                return {"ok": False, "error": "Назовите плейлист."}, 400
            flash("Назовите плейлист.", "error")
            return redirect(safe_back())
        tr = rows()
        icon = f.get("icon", old["icon"] if old else "u-bell")
        tracks = jload(f.get("tracks"), []) if "tracks" in f else jload(old["tracks"], []) if old else []
        tracks = [t for t in dict.fromkeys(tracks or []) if isinstance(t, int) and t in tr]
        amb = jload(f.get("ambient"), []) if "ambient" in f else jload(old["ambient"], []) if old else []
        amb = [{"t": w["t"], "v": int(C.clamp(w.get("v"), 0, 100, 60))} for w in (amb or [])
               if isinstance(w, dict) and w.get("t") in tr and tr[w["t"]]["kind"] == "ambient"][:C.LAYERS_MAX]
        tags = norm_tags(", ".join(f.getlist("tags"))) if "tags" in f or "tags_sent" in f else old["tags"] if old else ""
        maps = ",".join(str(m) for m in dict.fromkeys(f.getlist("maps", type=int))) if "maps" in f or "maps_sent" in f \
            else old["maps"] if old else ""
        rep = f.get("repeat", old["repeat"] if old else "all")
        vals = (name, icon if icon in ICON_IDS else "u-bell", tags, json.dumps(tracks),
                C.clamp(f.get("xfade", old["xfade"] if old else 4), 0, C.XFADE_MAX, 4),
                int(f.get("shuffle") == "1") if "shuffle" in f or "shuffle_sent" in f else old["shuffle"] if old else 0,
                rep if rep in C.REPEATS else "all", json.dumps(amb), maps)
        cols = "name = ?, icon = ?, tags = ?, tracks = ?, xfade = ?, shuffle = ?, repeat = ?, ambient = ?, maps = ?"
        if old:
            db.execute(f"UPDATE music_playlists SET {cols} WHERE id = ?", (*vals, pid))
        else:
            top = db.execute("SELECT COALESCE(MAX(pos), 0) + 1 FROM music_playlists").fetchone()[0]
            pid = db.execute("INSERT INTO music_playlists (name, icon, tags, tracks, xfade, shuffle, repeat, ambient, maps, pos, created_at)"
                             " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (*vals, top, now())).lastrowid
        return done("Плейлист сохранён.")

    @app.route("/music/playlist/<int:pid>/delete", methods=["POST"])
    @a.admin_required
    def music_playlist_delete(pid):
        pl = playlist(pid)
        if pl is None:
            abort(404)
        get_db().execute("DELETE FROM music_playlists WHERE id = ?", (pid,))

        def unlink(st, t, tr):
            for c in (st["cur"], st["paused"]):
                if c and c.get("pl") == pid:
                    c["pl"] = None          # играть дальше, как «свой» порядок
            if st["battle"]["pl"] == pid:
                st["battle"]["pl"] = None
            return True
        change(unlink)
        return done(f"Плейлист «{pl['name']}» удалён. Треки остались в медиатеке.")

    @app.route("/music/playlists/order", methods=["POST"])
    @a.admin_required
    def music_playlists_order():
        for i, pid in enumerate(request.form.getlist("id", type=int)):
            get_db().execute("UPDATE music_playlists SET pos = ? WHERE id = ?", (i, pid))
        return done()
