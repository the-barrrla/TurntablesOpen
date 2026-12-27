"""Поле: видео-карта — вода течёт, огонь горит.

Видео (mp4, webm, до 150 МБ) ложится поверх картинки поля и идёт по кругу без звука (static/vtt-video.js). Картинка у поля
остаётся всегда: у нового поля это первый кадр видео. По ней работают сетка, миниатюры, стены по картинке, приложение
игрока и всё остальное, поэтому видео можно добавить и к готовому полю со стенами.

Под туманом видео целиком выдало бы закрытые комнаты, поэтому игрокам его не отдаём: у них неподвижная картинка плитками
(turntables/vtt_tiles.py). Телевизор — экран Мастера, на нём видео идёт и под туманом: туман рисуется раньше видео.

Файл лежит в data/maps/<поле>/, имя — в campaign_maps.files: video и video_info. Подключается из turntables/vtt.py."""
import json
import os
import shutil
import uuid

from flask import abort, request, send_from_directory, url_for

EXT = ("mp4", "m4v", "webm")
MIME = {"mp4": "video/mp4", "m4v": "video/mp4", "webm": "video/webm"}
MAX_BYTES, MAX_SIDE = 150 * 1024 * 1024, 8192
PLAYS = {"h264", "avc1", "avc3", "vp80", "vp08", "vp90", "vp09", "av01"}       # что показывают браузеры
NAMES = {"hevc": "H.265", "hvc1": "H.265", "hev1": "H.265", "fmp4": "MPEG-4", "mp4v": "MPEG-4"}
DARK = 10            # первый кадр темнее этого — ролик начинается с затемнения, берём кадр посветлее


def look(path):
    """Первый кадр и сведения о видео. → ({jpg, w, h, sec}, None) или (None, текст ошибки)"""
    try:
        import cv2
    except ImportError:
        return None, "Для видео-карт нужна библиотека OpenCV: поставьте зависимости сайта из requirements.txt."
    cap = cv2.VideoCapture(path)
    try:
        if not cap.isOpened():
            return None, "Не получилось прочитать видео."
        n = int(cap.get(cv2.CAP_PROP_FOURCC)) & 0xFFFFFFFF
        code = "".join(chr(n >> 8 * i & 255) for i in range(4)).strip("\0 ").lower()
        if code not in PLAYS:
            return None, f"Браузеры не показывают видео {NAMES.get(code, 'в этом кодеке')}. Пересохраните карту в H.264 (mp4) или VP9 (webm)."
        ok, frame = cap.read()
        if not ok:
            return None, "Не получилось прочитать видео."
        first = frame
        for _ in range(60):
            if frame.mean() >= DARK:
                break
            ok, frame = cap.read()
            if not ok:
                break
        frame = frame if ok and frame.mean() >= DARK else first
        h, w = frame.shape[:2]
        if max(w, h) > MAX_SIDE:
            return None, "Видео слишком большое: не больше 8192 px по стороне."
        fps, count = cap.get(cv2.CAP_PROP_FPS) or 0, cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        done, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 94])
        if not done:
            return None, "Не получилось прочитать видео."
        return {"jpg": jpg.tobytes(), "w": w, "h": h, "sec": round(count / fps, 1) if fps > 0 and count > 0 else 0}, None
    finally:
        cap.release()


def install(a, K):
    app, jload = a.app, K.jload

    def ext_of(name):
        return name.rsplit(".", 1)[-1].lower() if name and "." in name else ""

    def base_of(m):
        return os.path.splitext(m["file"])[0]

    def full(name):
        return os.path.join(a.MAP_DIR, name)

    def row(mid):
        return a.get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()

    def set_files(mid, files):
        a.get_db().execute("UPDATE campaign_maps SET files = ? WHERE id = ?", (json.dumps(files, ensure_ascii=False), mid))

    def take(up, ext):
        """Кладёт загруженное видео во временный файл и смотрит, что в нём. → (путь, сведения, None) или (None, None, ошибка)"""
        tmp = full(f"_video-{uuid.uuid4().hex}.{ext}")
        up.save(tmp)
        size = os.path.getsize(tmp)
        info, err = (None, "Видео больше 150 МБ. Сожмите его или уменьшите размер кадра.") if size > MAX_BYTES else look(tmp)
        if err:
            os.remove(tmp)
            return None, None, err
        info.update(size=size, name=os.path.basename(up.filename or "")[:100])
        return tmp, info, None

    def put(mid, tmp, info):
        """Видео из временного файла — на место: в папку поля; прежнее видео убираем."""
        m = row(mid)
        files = jload(m["files"])
        old = files.get("video")
        os.makedirs(full(base_of(m)), exist_ok=True)
        files["video"] = f"{base_of(m)}/video-{uuid.uuid4().hex[:8]}.{ext_of(tmp)}"
        files["video_info"] = {k: info[k] for k in ("name", "size", "w", "h", "sec")}
        os.replace(tmp, full(files["video"]))
        set_files(mid, files)
        drop(old)

    def drop(name):
        if name:
            try:
                os.remove(full(name))
            except OSError:           # файл сейчас отдаётся экрану (Windows) — уйдёт вместе с папкой поля
                pass

    def new_field(cid, title, up, ext):
        """Новое поле из видео: картинка поля — первый кадр. → (номер поля, None) или (None, ошибка)"""
        tmp, info, err = take(up, ext)
        if err:
            return None, err
        try:
            mid = K.save_field(cid, title, info["jpg"], "jpg", filename=up.filename, find_grid=True)
            put(mid, tmp, info)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        return mid, None

    def copy(src, mid):
        files = jload(src["files"])
        if files.get("video") and os.path.isfile(full(files["video"])):
            tmp = full(f"_video-{uuid.uuid4().hex}.{ext_of(files['video'])}")
            shutil.copyfile(full(files["video"]), tmp)
            put(mid, tmp, files.get("video_info") or {"name": "", "size": os.path.getsize(tmp), "w": 0, "h": 0, "sec": 0})

    def allowed(m, role):
        return role in ("gm", "tv") or not K.tiles_protected(m)

    def view(m, role, d):
        """Адрес видео — в блок поля; Мастеру ещё и сведения о файле для окна «Видео поля»."""
        files = jload(m["files"])
        if not files.get("video"):
            return
        if allowed(m, role):
            d["src"]["video"] = url_for("vtt_video", mid=m["id"], v=files["video"].rsplit("-", 1)[-1].split(".")[0])
        if role == "gm":
            d["video"] = files.get("video_info") or {}

    K.video_ext, K.video_field, K.video_copy, K.video_view = EXT, new_field, copy, view

    @app.route("/map/<int:mid>/video", methods=["GET", "POST"])
    @a.login_required
    def vtt_video(mid):
        m, c, role = K.get_field(mid)
        files = jload(m["files"])
        if request.method == "GET":
            if not files.get("video") or not allowed(m, role) or not os.path.isfile(full(files["video"])):
                abort(404)
            resp = send_from_directory(a.MAP_DIR, files["video"], conditional=True, mimetype=MIME.get(ext_of(files["video"])))
            resp.headers["Cache-Control"] = "private, max-age=86400"
            return resp
        if role != "gm":
            abort(403)
        since = request.form.get("since", type=int)
        if request.form.get("off") == "1":
            if not files.get("video"):
                return K.fail("У поля нет видео.", 409, "gone")
            old = files.pop("video")
            files.pop("video_info", None)
            set_files(mid, files)
            drop(old)
            K.write_op(m, "field", [], label="Видео поля убрано")
            return K.done(m, c, since)
        up = request.files.get("file")
        if not up or ext_of(up.filename) not in EXT:
            return K.fail("Выберите видео: mp4 или webm.")
        tmp, info, err = take(up, ext_of(up.filename))
        if err:
            return K.fail(err)
        if abs(info["w"] / info["h"] - m["w"] / m["h"]) > .02 * m["w"] / m["h"]:
            os.remove(tmp)
            return K.fail(f"Видео {info['w']} × {info['h']} другой формы, чем картинка поля {m['w']} × {m['h']}: стены и сетка с ним не совпадут. "
                          "Загрузите его как новое поле.", 409, "shape")
        put(mid, tmp, info)
        K.write_op(m, "field", [], label="Видео поля добавлено")
        return K.done(m, c, since)
