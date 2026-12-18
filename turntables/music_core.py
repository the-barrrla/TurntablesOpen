"""Ядро плеера фоновой музыки: расписание «голосов» без Flask и базы (проверки — tests/test_music.py).

Голос — один файл, который звучит с момента `at` (секунды сервера, time.time()) с секунды файла `off`,
плавно входит за `fin` секунд и затухает с момента `oat` за `fout` секунд; `end` — когда файл кончится сам.
Экраны (static/music.js) сами считают по голосам, что играть сейчас, поэтому телевизор, окно Мастера
и планшеты звучат вместе, а переподключившийся экран продолжает с того же места.

Трек для ядра — словарь {id, dur (секунды или None, пока длина не известна), tin, tout (обрезка: начало и конец, 0 — до конца)}.
Состояние — словарь из default_state(); resolve() сдвигает его ко времени `now`: начинает следующий трек плейлиста
заранее (за LOOKAHEAD секунд), чтобы экраны успели подгрузить файл и сделать плавный переход."""
import random

SWITCH_FADE = 3.0        # смена плейлиста: старый затихает, новый входит
PAUSE_FADE = 1.2         # пауза затихает, а не обрывается
RESUME_FADE = 0.8
SKIP_FADE = 1.0          # «следующий» и «предыдущий»
SEEK_FADE = 0.25
STOP_FADE = 2.0
LOOKAHEAD = 10.0         # следующий трек ставится в расписание заранее
XFADE_MAX = 12
SFX_TTL = 8.0            # разовый звук, нажатый раньше, уже не играет
LAYERS_MAX = 4
LAYER_FADE = 2.0
REPEATS = ("all", "one", "none")
DUCK_LEVELS = (10, 15, 20, 25, 35, 50)


def default_state():
    return {"voices": [], "cur": None, "paused": None, "vol": 70, "sfx_vol": 80,
            "duck": {"on": False, "at": 0.0, "lvl": 25},
            "layers": [], "sfx": [], "out": {"tv": True, "gm": False, "pl": False}, "nowline": True,
            "battle": {"pl": None, "auto": False, "combat": None, "back": None},
            "fade": SWITCH_FADE, "nid": 0}


def clamp(v, lo, hi, default):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def clean(st):
    """Состояние из базы: недостающие поля — по умолчанию, лишние типы — исправить."""
    base = default_state()
    if not isinstance(st, dict):
        return base
    for k, v in base.items():
        st.setdefault(k, v)
    for k in ("cur", "paused"):
        if not isinstance(st[k], dict) or not isinstance(st[k].get("order"), list):
            st[k] = None
    if not isinstance(st["nowline"], bool):
        st["nowline"] = bool(st["nowline"])
    for k in ("duck", "out", "battle"):
        if not isinstance(st.get(k), dict):
            st[k] = base[k]
        for kk, vv in base[k].items():
            st[k].setdefault(kk, vv)
    for k in ("voices", "layers", "sfx"):
        if not isinstance(st.get(k), list):
            st[k] = []
    st["vol"] = int(clamp(st["vol"], 0, 100, 70))
    st["sfx_vol"] = int(clamp(st["sfx_vol"], 0, 100, 80))
    st["fade"] = clamp(st["fade"], 0, XFADE_MAX, SWITCH_FADE)
    st["nid"] = int(clamp(st["nid"], 0, 1e12, 0))
    return st


# ---------------- треки и голоса ----------------
def bounds(tr):
    """(начало, конец) звучащей части трека; конец None — длина ещё не известна."""
    dur = tr.get("dur") or None
    tin = max(0.0, float(tr.get("tin") or 0))
    tout = float(tr.get("tout") or 0)
    end = tout if tout > tin and (dur is None or tout <= dur) else dur
    if end is not None and end - tin < 1:      # обрезка съела весь трек — играем целиком
        tin, end = 0.0, dur
    return tin, end


def length(tr):
    tin, end = bounds(tr)
    return None if end is None else end - tin


def new_voice(st, tr, at, off=None, fin=0.0):
    st["nid"] += 1
    tin, end = bounds(tr)
    off = tin if off is None else max(tin, float(off))
    if end is not None and off >= end - .5:
        off = tin
    v = {"id": st["nid"], "t": tr["id"], "at": round(at, 3), "off": round(off, 3), "fin": round(fin, 2),
         "oat": None, "fout": 0.0, "end": None}
    if end is not None:
        v["end"] = round(at + (end - off), 3)
    return v


def fade_out(v, at, secs):
    """Затухание с момента at за secs секунд (раньше уже назначенное, если оно быстрее, остаётся)."""
    if v["oat"] is not None and v["oat"] + v["fout"] <= at + secs:
        return
    v["oat"], v["fout"] = round(at, 3), round(max(0.0, secs), 2)


def gone(v, now):
    if v["oat"] is not None and now >= v["oat"] + v["fout"]:
        return True
    return v["end"] is not None and now >= v["end"]


def voice(st, vid):
    return next((v for v in st["voices"] if v["id"] == vid), None)


def now_playing(st, now):
    """(трек, голос, индекс) того, что слышно сейчас. Следующий трек ставится в расписание заранее —
    пока он не начался, слышен и показывается прежний."""
    c = st["cur"]
    if not c:
        return None, None, None
    v = voice(st, c["vid"])
    if v and v["at"] > now and c.get("pvid") is not None:
        pv = voice(st, c["pvid"])
        if pv:
            order = c.get("porder") or c["order"]
            return pv["t"], pv, c["pidx"] if c["pidx"] < len(order) else c["idx"]
    return (v["t"] if v else c["order"][c["idx"]]), v, c["idx"]


def position(st, now):
    """Секунда файла, которая звучит сейчас (или на которой пауза)."""
    if st["paused"]:
        return st["paused"]["pos"]
    _, v, _ = now_playing(st, now)
    if not v:
        return 0.0
    p = v["off"] + max(0.0, now - v["at"])
    return min(p, v["off"] + (v["end"] - v["at"])) if v["end"] is not None else p


def current_track(st, now=None):
    if st["cur"] and now is not None:
        return now_playing(st, now)[0]
    c = st["cur"] or st["paused"]
    if not c or not c["order"]:
        return None
    return c["order"][max(0, min(len(c["order"]) - 1, c["idx"]))]


def settle(st, now):
    """Отменить заранее поставленный следующий трек (перед командой Мастера): команда — про то, что слышно сейчас."""
    c = st["cur"]
    if not c or c.get("pvid") is None:
        return
    v, pv = voice(st, c["vid"]), voice(st, c["pvid"])
    if v and v["at"] > now and pv:
        st["voices"].remove(v)
        pv["oat"], pv["fout"] = None, 0.0
        c["vid"], c["idx"] = pv["id"], c["pidx"]
        if c.get("porder"):
            c["order"] = c["porder"]
    for k in ("pvid", "pidx", "porder"):
        c.pop(k, None)


# ---------------- порядок плейлиста ----------------
def shuffled(ids, avoid=None):
    """Перемешать; первым не ставить avoid (тот, что только что играл), если есть из чего выбрать."""
    out = list(ids)
    random.shuffle(out)
    if avoid is not None and len(out) > 1 and out[0] == avoid:
        j = random.randrange(1, len(out))
        out[0], out[j] = out[j], out[0]
    return out


def next_index(c, forced=False):
    """Индекс следующего трека; None — плейлист кончился. forced — нажали «Следующий» (повтор трека не держит)."""
    n = len(c["order"])
    if not n:
        return None
    if c["repeat"] == "one" and not forced:
        return c["idx"]
    if c["idx"] + 1 < n:
        return c["idx"] + 1
    if c["repeat"] == "all" or forced and c["repeat"] == "one":
        return 0
    return None


def wrap(c):
    """Плейлист пошёл по кругу: с перемешиванием — новый порядок."""
    if c["shuffle"] and len(c["order"]) > 1:
        c["order"] = shuffled(c["order"], avoid=c["order"][c["idx"]])


def peek_next(c):
    """Какой трек будет следующим (экраны заранее подгружают его файл)."""
    if not c:
        return None
    ni = next_index(c)
    if ni is None:
        return None
    if ni == 0 and c["idx"] != 0 and c["shuffle"]:
        return None              # круг перемешается заново — заранее не знаем
    return c["order"][ni]


def fit_order(c, tracks):
    """Убрать из порядка удалённые треки, сохранив текущий."""
    cur_id = c["order"][c["idx"]] if c["order"] and 0 <= c["idx"] < len(c["order"]) else None
    order = [t for t in c["order"] if t in tracks]
    base = [t for t in c.get("base", order) if t in tracks]
    changed = order != c["order"] or base != c.get("base")
    c["order"], c["base"] = order, base
    if cur_id in order:
        c["idx"] = order.index(cur_id)
    else:
        c["idx"] = min(c["idx"], len(order) - 1) if order else 0
        c["gone"] = True          # играющий трек удалили
    return changed


# ---------------- ход времени ----------------
def resolve(st, now, tracks):
    """Сдвинуть расписание ко времени now. Возвращает True, если состояние изменилось (его нужно сохранить)."""
    changed = False
    for v in st["voices"]:
        if v["end"] is None and v["t"] in tracks:
            tin, end = bounds(tracks[v["t"]])
            if end is not None:           # экран узнал длину файла
                v["end"] = round(v["at"] + max(0.0, end - v["off"]), 3)
                changed = True
    for key in ("cur", "paused"):
        c = st[key]
        if c and fit_order(c, tracks):
            changed = True
        if c and not c["order"]:
            st[key] = None
            if key == "cur":
                fade_all(st, now, SKIP_FADE)
            changed = True
    if st["paused"] and st["paused"].pop("gone", False):
        st["paused"]["pos"] = bounds(tracks[st["paused"]["order"][st["paused"]["idx"]]])[0]
    c = st["cur"]
    if c and c.pop("gone", False):
        v = voice(st, c["vid"])
        if v:
            fade_out(v, now, SKIP_FADE)
        nv = new_voice(st, tracks[c["order"][c["idx"]]], now, fin=SKIP_FADE)
        st["voices"].append(nv)
        c["vid"] = nv["id"]
        changed = True
    for _ in range(300):
        c = st["cur"]
        if not c:
            break
        v = voice(st, c["vid"])
        if v is None:                                # голос пропал (старое состояние) — продолжить с текущего трека
            nv = new_voice(st, tracks[c["order"][c["idx"]]], now, fin=RESUME_FADE)
            st["voices"].append(nv)
            c["vid"] = nv["id"]
            changed = True
            continue
        if v["end"] is None:
            break
        xf = min(c["xf"], max(0.0, (v["end"] - v["at"]) / 3))
        start = v["end"] - xf
        if now < start - LOOKAHEAD:
            break
        ni = next_index(c)
        if ni is None:
            if now >= v["end"]:
                st["cur"] = None                     # плейлист доиграл до конца
                changed = True
            break
        c["pvid"], c["pidx"], c["porder"] = v["id"], c["idx"], None
        if ni == 0 and c["idx"] != 0:
            c["porder"] = list(c["order"])
            wrap(c)
        c["idx"] = ni
        nv = new_voice(st, tracks[c["order"][ni]], start, fin=xf)
        fade_out(v, start, xf)
        st["voices"].append(nv)
        c["vid"] = nv["id"]
        changed = True
    c = st["cur"]
    v = voice(st, c["vid"]) if c else None
    if v and v["end"] is not None and v["end"] < now:       # сервер долго молчал — продолжаем с текущего места круга
        nv = new_voice(st, tracks[c["order"][c["idx"]]], now, fin=RESUME_FADE)
        st["voices"].append(nv)
        c["vid"] = nv["id"]
        changed = True
    keep = [v for v in st["voices"] if not gone(v, now) or v["at"] > now]
    if len(keep) != len(st["voices"]):
        st["voices"] = keep
        changed = True
    if c is not None:
        nxt = peek_next(st["cur"]) if st["cur"] else None
        if st["cur"] and st["cur"].get("next") != nxt:
            st["cur"]["next"] = nxt
            changed = True
    layers = [l for l in st["layers"] if l["on"] or now - l["at"] < LAYER_FADE + 3]
    layers = [l for l in layers if l["t"] in tracks]
    if len(layers) != len(st["layers"]):
        st["layers"] = layers
        changed = True
    sfx = [s for s in st["sfx"] if now - s["at"] < SFX_TTL]
    if len(sfx) != len(st["sfx"]):
        st["sfx"] = sfx
        changed = True
    return changed


# ---------------- действия ----------------
def fade_all(st, now, secs):
    for v in st["voices"]:
        fade_out(v, now, secs)


def start(st, now, tracks, order, pl=None, track=None, offset=None, repeat="all", shuffle=False, xf=4.0, fade=None):
    """Включить плейлист (или трек из него). Всё, что играло, плавно уходит за `fade` секунд."""
    order = [t for t in order if t in tracks]
    if not order:
        return False
    base = list(order)
    if shuffle:
        order = shuffled(order)
        if track in order:
            order.remove(track)
            order.insert(0, track)
    idx = order.index(track) if track in order else 0
    playing = any(not gone(v, now) for v in st["voices"])
    fade = st["fade"] if fade is None else fade
    fade_all(st, now, fade)
    nv = new_voice(st, tracks[order[idx]], now, off=offset, fin=fade if playing else RESUME_FADE)
    st["voices"].append(nv)
    st["cur"] = {"pl": pl, "order": order, "base": base, "idx": idx, "vid": nv["id"],
                 "repeat": repeat if repeat in REPEATS else "all", "shuffle": bool(shuffle),
                 "xf": clamp(xf, 0, XFADE_MAX, 4.0), "next": None}
    st["paused"] = None
    resolve(st, now, tracks)
    return True


def pause(st, now):
    settle(st, now)
    c = st["cur"]
    if not c:
        return False
    pos = position(st, now)
    fade_all(st, now, PAUSE_FADE)
    p = {k: c[k] for k in c if k not in ("vid", "next")}
    p["pos"] = round(pos, 2)
    st["paused"], st["cur"] = p, None
    return True


def resume(st, now, tracks):
    p = st["paused"]
    if not p or not p["order"] or p["order"][p["idx"]] not in tracks:
        return False
    nv = new_voice(st, tracks[p["order"][p["idx"]]], now, off=p["pos"], fin=RESUME_FADE)
    st["voices"].append(nv)
    c = {k: p[k] for k in p if k != "pos"}
    c["vid"], c["next"] = nv["id"], None
    st["cur"], st["paused"] = c, None
    resolve(st, now, tracks)
    return True


def stop(st, now):
    fade_all(st, now, STOP_FADE)
    st["cur"] = st["paused"] = None
    return True


def jump(st, now, tracks, idx, offset=None, fade=SKIP_FADE):
    """Перейти к треку №idx текущего порядка (играющего или на паузе)."""
    settle(st, now)
    c = st["cur"] or st["paused"]
    if not c or not 0 <= idx < len(c["order"]):
        return False
    if st["paused"]:
        tin, _ = bounds(tracks[c["order"][idx]])
        c["idx"], c["pos"] = idx, tin if offset is None else offset
        return True
    v = voice(st, c["vid"])
    fade_all(st, now, fade)
    c["idx"] = idx
    nv = new_voice(st, tracks[c["order"][idx]], now, off=offset, fin=fade if v else 0)
    st["voices"].append(nv)
    c["vid"] = nv["id"]
    resolve(st, now, tracks)
    return True


def skip(st, now, tracks, back=False):
    settle(st, now)
    c = st["cur"] or st["paused"]
    if not c:
        return False
    if back:
        tid = c["order"][c["idx"]]
        if position(st, now) - bounds(tracks[tid])[0] > 4:
            return jump(st, now, tracks, c["idx"])       # «назад» в середине трека — к его началу
        n = len(c["order"])
        idx = c["idx"] - 1 if c["idx"] > 0 else (n - 1 if c["repeat"] != "none" else 0)
        return jump(st, now, tracks, idx)
    ni = next_index(c, forced=True)
    if ni is None:
        return stop(st, now)
    if ni == 0 and c["idx"] != 0:
        wrap(c)
    return jump(st, now, tracks, ni)


def seek(st, now, tracks, pos):
    settle(st, now)
    c = st["cur"] or st["paused"]
    if not c:
        return False
    return jump(st, now, tracks, c["idx"], offset=max(0.0, float(pos)), fade=SEEK_FADE)


def set_repeat(st, mode, now=None):
    if now is not None:
        settle(st, now)
    c = st["cur"] or st["paused"]
    if not c or mode not in REPEATS:
        return False
    c["repeat"] = mode
    return True


def set_shuffle(st, on, now=None):
    """Перемешивание: текущий трек остаётся, остальные — в новом порядке; выключили — исходный порядок."""
    if now is not None:
        settle(st, now)
    c = st["cur"] or st["paused"]
    if not c:
        return False
    tid = c["order"][c["idx"]]
    if on:
        rest = [t for t in c["base"] if t != tid]
        c["order"], c["idx"] = [tid] + shuffled(rest), 0
    else:
        c["order"] = list(c["base"])
        c["idx"] = c["order"].index(tid) if tid in c["order"] else 0
    c["shuffle"] = bool(on)
    return True


def duck(st, now, on=None, lvl=None):
    """«Тише»: музыка плавно опускается до lvl% на время рассказа и так же возвращается."""
    d = st["duck"]
    if lvl is not None:
        d["lvl"] = int(clamp(lvl, 0, 90, 25))
    if on is None:
        on = not d["on"]
    if bool(on) != d["on"]:
        d["on"], d["at"] = bool(on), round(now, 3)
    return True


def layer(st, now, tid, on=None, vol=None):
    """Слой фона (дождь, костёр): включить, выключить, громкость. Одновременно — до LAYERS_MAX."""
    lay = next((l for l in st["layers"] if l["t"] == tid), None)
    if lay is None:
        if on is False:
            return False
        lay = {"t": tid, "v": 60, "on": False, "at": 0.0}
        st["layers"].append(lay)
    if vol is not None:
        lay["v"] = int(clamp(vol, 0, 100, 60))
    if on is None and vol is None:
        on = not lay["on"]
    if on is not None and bool(on) != lay["on"]:
        if on and sum(1 for l in st["layers"] if l["on"]) >= LAYERS_MAX:
            return False
        lay["on"], lay["at"] = bool(on), round(now, 3)
    return True


def set_layers(st, now, wanted):
    """Набор фона целиком (фон плейлиста): [{t, v}] — нужные включить, остальные выключить."""
    want = {w["t"]: w for w in wanted[:LAYERS_MAX]}
    for l in st["layers"]:
        if l["t"] not in want and l["on"]:
            l["on"], l["at"] = False, round(now, 3)
    for tid, w in want.items():
        layer(st, now, tid, on=True, vol=w.get("v", 60))
    return True


def sfx(st, now, tid, vol=None):
    st["nid"] += 1
    st["sfx"].append({"id": st["nid"], "t": tid, "at": round(now, 3), "v": int(clamp(vol, 0, 100, 100)) if vol is not None else 100})
    st["sfx"] = st["sfx"][-12:]
    return True


# ---------------- бой: запомнить, что играло, и вернуть ----------------
def snapshot(st, now):
    settle(st, now)
    c = st["cur"] or st["paused"]
    snap = {"layers": [{"t": l["t"], "v": l["v"]} for l in st["layers"] if l["on"]], "play": None}
    if c:
        keep = {k: c[k] for k in c if k not in ("vid", "next", "pos")}
        keep["pos"] = round(position(st, now), 2)
        keep["playing"] = st["cur"] is not None
        snap["play"] = keep
    return snap


def restore(st, now, snap, tracks):
    """Вернуть музыку, которая играла до боя, с того же места."""
    p = (snap or {}).get("play")
    set_layers(st, now, [w for w in (snap or {}).get("layers", []) if w["t"] in tracks])
    if not p or not [t for t in p["order"] if t in tracks]:
        return stop(st, now)
    fade_all(st, now, st["fade"])
    paused = {k: p[k] for k in p if k != "playing"}
    st["cur"], st["paused"] = None, paused
    fit_order(paused, tracks)
    paused.pop("gone", None)
    if not p.get("playing"):
        return True
    ok = resume(st, now, tracks)
    if ok:
        v = voice(st, st["cur"]["vid"])
        v["fin"] = round(st["fade"], 2)
    return ok
