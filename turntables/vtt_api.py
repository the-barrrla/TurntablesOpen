"""Поле, фаза 14: запросы поля для нативного приложения игрока (clients/android-player).

Приложение работает теми же cookie и CSRF, что и сайт, и получает ровно то, что видит игрок на странице поля:
- GET  /api/player/campaigns/<кампания>/field — какое поле сейчас у игрока (где стоит его герой и что показал Мастер),
  адреса картинки и состояния;
- GET  /api/player/fields/<поле>/state — состояние поля глазами игрока (тот же ответ и те же ревизии, что у сайта);
- GET  /api/player/fields/<поле>/image.jpg — картинка поля; под туманом закрытые плитки на ней закрашены (фаза 13);
- GET  /api/player/fields/<поле>/fog.png — туман готовой картинкой (чёрное — закрыто): ручной, «по зрению» или оба;
  приложению не нужно повторять сборку тумана из операций; без тумана — пустой ответ 204;
- POST /api/player/fields/<поле>/token — команды из белого списка: ход своей фишкой и действия хода (рывок, отход,
  встать, упасть), вход в стартовую зону; всё проходит через общие обработчики сайта с их проверкой прав;
- POST /api/player/fields/<поле>/ping — указка.
Мастеру и телевизору эти адреса закрыты. Рисование, области, двери и метки — пока только на сайте.

Подключается из turntables/vtt.py: install(a, K).
"""
import io

from flask import Response, request, url_for
from PIL import Image, ImageChops

TOKEN_ACTIONS = ("move", "dash", "disengage", "stand", "prone", "enter")
NEED_LOGIN = ({"error": "Войдите как игрок."}, 401)


def install(a, K):
    app, get_db = a.app, a.get_db

    def user():
        return a.player_api_user()

    def view(name, mid):
        return app.view_functions[name](mid)

    @app.route("/api/player/campaigns/<int:cid>/field")
    def player_api_field(cid):
        if not user():
            return NEED_LOGIN
        a.my_campaign(cid)
        fid = app.jinja_env.globals["field_for_user"](cid)
        if not fid:
            return {"field": None}
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = 'field' AND published = 1", (fid, cid)).fetchone()
        if m is None:
            return {"field": None}
        return {"field": {"id": m["id"], "title": a.map_name(m), "w": m["w"], "h": m["h"],              # без ревизии: ответ не меняется, пока поле то же — приложение не перестраивает экран
                          "image": url_for("player_api_field_image", mid=m["id"]), "masked": K.tiles_protected(m),      # под туманом закрытые плитки закрашены
                          "state": url_for("player_api_field_state", mid=m["id"]), "token": url_for("player_api_field_token", mid=m["id"]),
                          "ping": url_for("player_api_field_ping", mid=m["id"]), "fog": url_for("player_api_field_fog", mid=m["id"]),
                          "actions": list(TOKEN_ACTIONS)}}

    @app.route("/api/player/fields/<int:mid>/state")
    def player_api_field_state(mid):
        if not user():
            return NEED_LOGIN
        return view("vtt_state", mid)

    @app.route("/api/player/fields/<int:mid>/image.jpg")
    def player_api_field_image(mid):
        if not user():
            return NEED_LOGIN
        m, c, role = K.get_field(mid)
        return Response(K.tiles_composite(m, c, role), mimetype="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.route("/api/player/fields/<int:mid>/fog.png")
    def player_api_field_fog(mid):
        if not user():
            return NEED_LOGIN
        m, c, role = K.get_field(mid)
        mode = K.fog_mode(m)
        if mode == "none":
            return "", 204
        if mode != "manual":
            return view("vtt_vision", mid)              # «по зрению» и «оба» — та же картинка, что у сайта
        mp, mw, mh = K.mask_scale(m)
        alpha = ImageChops.invert(K.manual_mask(m, (mw, mh), mp))      # открытое Мастером — прозрачно
        out = Image.new("RGBA", (mw, mh), (7, 6, 10, 255))
        out.putalpha(alpha)
        buf = io.BytesIO()
        out.save(buf, "PNG")
        return Response(buf.getvalue(), mimetype="image/png", headers={"Cache-Control": "no-store"})

    @app.route("/api/player/fields/<int:mid>/token", methods=["POST"])
    def player_api_field_token(mid):
        if not user():
            return NEED_LOGIN
        if request.form.get("action") not in TOKEN_ACTIONS:
            return {"ok": False, "code": "bad", "error": "Эта команда доступна только на сайте."}, 400
        return view("vtt_token", mid)

    @app.route("/api/player/fields/<int:mid>/ping", methods=["POST"])
    def player_api_field_ping(mid):
        if not user():
            return NEED_LOGIN
        if request.form.get("kind") == "look":
            return {"ok": False, "code": "bad", "error": "«Смотрите сюда» доступно только Мастеру."}, 400
        return view("vtt_ping", mid)
