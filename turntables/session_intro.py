"""Подготовка сессии и вступление перед игрой: заставка начала сессии, хайлайт (катсцена) и песня.

Мастер заранее задаёт порядок блоков и их настройки (prep). По «Начать сессию» из них собирается
таймлайн (run): у каждого шага — начало t0 и длительность dur в секундах от старта вступления.
Сервер хранит только момент старта и паузу; телевизор и планшеты сами считают, где они сейчас,
поэтому показ идёт синхронно, а переподключившийся экран продолжает с того же места.

Песня в режиме «фоном» занимает в таймлайне 0 секунд показа, но звучит до aend — под следующими блоками.
"""
import copy
import secrets

BLOCKS = ("splash", "highlight", "song")
BLOCK_NAMES = {"splash": "Заставка начала сессии", "highlight": "Хайлайт", "song": "Песня"}
WHERE = ("tv", "players", "all")
WHERE_NAMES = {"tv": "Телевизор", "players": "Игроки", "all": "Телевизор и игроки"}
SPLASH_SEC = 6.4                 # столько идёт сцена session-start («Новая глава») в static/fx-moments.js
SONG_DEFAULT_SEC = 180.0         # если длину файла ещё не узнали
FRAME_DEFAULT_SEC = 6.0
MAX_FRAMES = 40
MAX_FRAME_SOUNDS = 4


def _num(v, d, lo, hi):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return d
    if x != x:                       # NaN
        return d
    return max(lo, min(hi, x))


def _id(v):
    try:
        x = int(v)
    except (TypeError, ValueError):
        return None
    return x if x > 0 else None


def _where(v, d):
    return v if v in WHERE else d


def _text(v, n):
    return " ".join(str(v or "").split())[:n]


def clean_sound(raw):
    r = raw if isinstance(raw, dict) else {}
    return {"file": _id(r.get("file")), "at": round(_num(r.get("at"), 0, 0, 600), 2),
            "vol": round(_num(r.get("vol"), 1, 0, 1), 2), "loop": bool(r.get("loop"))}


def clean_frame(raw):
    r = raw if isinstance(raw, dict) else {}
    return {"file": _id(r.get("file")), "text": str(r.get("text") or "").replace("\r\n", "\n").strip()[:600],
            "dur": round(_num(r.get("dur"), FRAME_DEFAULT_SEC, 1, 120), 2),
            "sounds": [clean_sound(s) for s in (r.get("sounds") or [])[:MAX_FRAME_SOUNDS] if isinstance(s, dict)]}


def clean(raw):
    """Подготовка сессии из базы или формы — всегда полный словарь с допустимыми значениями."""
    r = raw if isinstance(raw, dict) else {}
    order = [b for b in (r.get("order") or []) if b in BLOCKS]
    order = list(dict.fromkeys(order)) + [b for b in BLOCKS if b not in order]
    on_raw = r.get("on") if isinstance(r.get("on"), dict) else {}
    on = {b: bool(on_raw.get(b, True)) for b in BLOCKS}
    sp = r.get("splash") if isinstance(r.get("splash"), dict) else {}
    so = r.get("song") if isinstance(r.get("song"), dict) else {}
    hl = r.get("highlight") if isinstance(r.get("highlight"), dict) else {}
    return {
        "ready": bool(r.get("ready")),
        "epigraph": _text(r.get("epigraph"), 300),
        "order": order,
        "on": on,
        "splash": {"screen": _where(sp.get("screen"), "all")},
        "song": {"file": _id(so.get("file")), "cover": _id(so.get("cover")),
                 "title": _text(so.get("title"), 120), "artist": _text(so.get("artist"), 120),
                 "start": round(_num(so.get("start"), 0, 0, 3600), 2),
                 "fade_in": round(_num(so.get("fade_in"), 2, 0, 30), 2),
                 "fade_out": round(_num(so.get("fade_out"), 3, 0, 30), 2),
                 "mode": so.get("mode") if so.get("mode") in ("full", "under") else "full",
                 "screen": _where(so.get("screen"), "tv"), "sound": _where(so.get("sound"), "tv")},
        "highlight": {"frames": [clean_frame(f) for f in (hl.get("frames") or [])[:MAX_FRAMES] if isinstance(f, dict)],
                      "screen": _where(hl.get("screen"), "tv"), "sound": _where(hl.get("sound"), "tv"),
                      "bars": bool(hl.get("bars", True))},
    }


def song_length(prep, files):
    so = prep["song"]
    f = files.get(so["file"])
    if not f or f["kind"] != "audio":
        return None
    dur = (f.get("meta") or {}).get("duration")
    dur = float(dur) if isinstance(dur, (int, float)) and dur > 0 else SONG_DEFAULT_SEC
    return max(1.0, dur - so["start"])


def highlight_frames(prep, files):
    """Кадры хайлайта, у которых есть картинка, видео или текст."""
    out = []
    for fr in prep["highlight"]["frames"]:
        f = files.get(fr["file"])
        if f and f["kind"] not in ("image", "video"):
            f = None
        if not f and not fr["text"]:
            continue
        out.append({"file": fr["file"] if f else None, "kind": f["kind"] if f else "", "text": fr["text"], "dur": fr["dur"],
                    "sounds": [s for s in fr["sounds"] if (files.get(s["file"]) or {}).get("kind") == "audio"]})
    return out


def blocks_state(prep, files):
    """Что войдёт во вступление: [{type, name, on, usable, why, dur}] в порядке Мастера."""
    out = []
    for b in prep["order"]:
        usable, why, dur = True, "", 0.0
        if b == "splash":
            dur = SPLASH_SEC
        elif b == "song":
            n = song_length(prep, files)
            usable, why = n is not None, "" if n is not None else "не выбран файл песни"
            dur = 0.0 if (n is None or prep["song"]["mode"] == "under") else n
        elif b == "highlight":
            fr = highlight_frames(prep, files)
            usable, why = bool(fr), "" if fr else "нет кадров"
            dur = sum(f["dur"] for f in fr)
        out.append({"type": b, "name": BLOCK_NAMES[b], "on": prep["on"][b], "usable": usable, "why": why, "dur": round(dur, 1)})
    return out


def timeline(prep, files, title="", number=None, splash=None):
    """Шаги вступления. files: {id: {"kind", "meta"}} — файлы этой сессии.
    splash — данные сцены «Новая глава» для заставки (turntables/chapter.py): глава, название, дата в мире, эпиграф."""
    steps, t = [], 0.0
    for b in prep["order"]:
        if not prep["on"][b]:
            continue
        if b == "splash":
            steps.append({"type": "splash", "t0": t, "dur": SPLASH_SEC, "screen": prep["splash"]["screen"],
                          "sound": prep["splash"]["screen"], "number": number,
                          "sub": title or prep["epigraph"] or "Начинаем!", **(splash or {})})
            t += SPLASH_SEC
        elif b == "song":
            n = song_length(prep, files)
            if n is None:
                continue
            so = prep["song"]
            meta = files[so["file"]].get("meta") or {}
            cover = so["cover"] if (files.get(so["cover"]) or {}).get("kind") == "image" else _id(meta.get("cover"))
            if cover and (files.get(cover) or {}).get("kind") != "image":
                cover = None
            full = so["mode"] == "full"
            steps.append({"type": "song", "t0": t, "dur": n if full else 0.0, "aend": t + n, "file": so["file"],
                          "cover": cover, "title": so["title"] or _text(meta.get("title"), 120) or "Без названия",
                          "artist": so["artist"] or _text(meta.get("artist"), 120),
                          "peaks": [round(float(p), 3) for p in (meta.get("peaks") or [])[:400] if isinstance(p, (int, float))],
                          "start": so["start"], "fade_in": so["fade_in"], "fade_out": so["fade_out"],
                          "length": n, "mode": so["mode"], "screen": so["screen"], "sound": so["sound"]})
            if full:
                t += n
        elif b == "highlight":
            frames = highlight_frames(prep, files)
            if not frames:
                continue
            dur, at = 0.0, 0.0
            for fr in frames:
                fr["t0"] = round(at, 2)
                at += fr["dur"]
            dur = at
            hl = prep["highlight"]
            steps.append({"type": "highlight", "t0": t, "dur": dur, "frames": frames, "bars": hl["bars"],
                          "screen": hl["screen"], "sound": hl["sound"]})
            t += dur
    return steps


def files_of(steps):
    """Файлы, которые нужны вступлению: им разрешается отдача игрокам и телевизору после старта."""
    ids = set()
    for s in steps:
        for k in ("file", "cover"):
            if s.get(k):
                ids.add(s[k])
        for fr in s.get("frames") or []:
            if fr.get("file"):
                ids.add(fr["file"])
            ids.update(x["file"] for x in fr.get("sounds") or [] if x.get("file"))
    return sorted(ids)


def end_of(steps):
    return max([s["t0"] + s["dur"] for s in steps] + [s.get("aend", 0) for s in steps] + [0.0])


# ---------- показ ----------

def new_run(steps, now):
    return {"id": secrets.token_hex(6), "t": now, "paused": None, "steps": steps, "orig": copy.deepcopy(steps),
            "files": files_of(steps), "stopped": False}


def replay_steps(run):
    """Шаги для пересмотра — как задумал Мастер, без его пропусков во время показа."""
    return copy.deepcopy(run.get("orig") or run["steps"])


def elapsed(run, now):
    return run["paused"] if run.get("paused") is not None else max(0.0, now - run["t"])


def finished(run, now):
    return bool(run.get("stopped")) or elapsed(run, now) >= end_of(run["steps"])


def current(run, now):
    """Шаг, который сейчас на экране (песня «фоном» экран не занимает)."""
    e = elapsed(run, now)
    for i, s in enumerate(run["steps"]):
        if s["dur"] > 0 and s["t0"] <= e < s["t0"] + s["dur"]:
            return i
    return None


def control(run, action, now):
    """pause | resume | skip | music_off | stop. Возвращает изменённый run."""
    e = elapsed(run, now)
    if action == "pause" and run.get("paused") is None:
        run["paused"] = e
    elif action == "resume" and run.get("paused") is not None:
        run["t"] = now - run["paused"]
        run["paused"] = None
    elif action == "skip":
        i = current(run, now)
        if i is None:                        # на экране ничего — гасим песню, звучащую фоном
            return control(run, "music_off", now)
        s = run["steps"][i]
        old_end, cut = s["t0"] + s["dur"], s["t0"] + s["dur"] - e
        s["dur"] = e - s["t0"]
        if "aend" in s and s["mode"] == "full":
            s["aend"] = e
        for x in run["steps"]:
            if x is not s and x["t0"] >= old_end - 1e-6:
                x["t0"] -= cut
                if "aend" in x:
                    x["aend"] -= cut
    elif action == "music_off":
        for s in run["steps"]:
            if s["type"] == "song" and s["t0"] <= e < s["aend"]:
                s["aend"] = e
                if s["mode"] == "full":
                    s["dur"] = max(0.0, e - s["t0"])
    elif action == "stop":
        run["stopped"] = True
    return run
