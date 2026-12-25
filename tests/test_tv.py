"""Режим наблюдателя (экран на телевизоре): права, вход по коду, пульт и — главное — что ничего тайного не утекает."""
import io
import json
import os
import re
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара, НПС «Гоблин-проводник» и «Старый мудрец»)
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}

# ---------- наблюдатель создаётся в «Участниках» ----------
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvuser", "password": "secret12", "role": "spectator"})
ok(r.status_code == 302 and q("SELECT role, is_admin FROM users WHERE username='tvuser'")[0] == {"role": "spectator", "is_admin": 0},
   "создан аккаунт-наблюдатель")
tvid = q("SELECT id FROM users WHERE username='tvuser'")[0]["id"]
gm.post("/admin", data={"csrf_token": gm.t, "action": "members", "m": [f"{cid}:{uid['pl']}", f"{cid}:{uid['pl2']}", f"{cid}:{tvid}"]})
ok(not q("SELECT 1 FROM campaign_members WHERE user_id=?", (tvid,)), "наблюдателя нельзя записать в кампанию")
gm.post("/admin", data={"csrf_token": gm.t, "action": "toggle_admin", "uid": tvid})
ok(not q("SELECT is_admin FROM users WHERE id=?", (tvid,))[0]["is_admin"], "наблюдателя нельзя сделать Мастером")
tv = A.app.test_client()          # client() из common.py берёт CSRF со страницы аккаунта — наблюдателю она закрыта
r = tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvuser", "password": "secret12"})
ok(r.status_code == 302, "наблюдатель вошёл")
tv.t = tok(tv.get("/tv").get_data(as_text=True))

# ---------- всё, кроме экрана, закрыто ----------
for path in ("/", f"/campaign/{cid}/party", "/live", "/wiki", "/characters/my", "/chat/api", "/messages", "/notes"):
    r = tv.get(path)
    ok(r.status_code == 302 and r.headers["Location"].endswith("/tv"), f"наблюдателю {path} — на экран телевизора")
ok(tv.post(f"/campaign/{cid}/note", data={"csrf_token": tv.t, "text": "привет"}).status_code == 403, "менять ничего нельзя (403)")
ok(tv.post("/chat/api", data={"csrf_token": tv.t, "text": "привет"}).status_code == 403, "и писать в чат — тоже")
ok(pl.get("/tv").status_code == 403 and pl.get("/tv/state").status_code == 403, "игроку экран телевизора не открыть")
ok(pl.get("/tv/remote").status_code == 403, "и пульт — только Мастеру")
ok(tv.get("/tv/remote").status_code == 302, "наблюдателю пульт не открыть")
with A.app.test_request_context():
    ok(all(p["id"] != tvid for p in A.campaign_players(cid)), "наблюдатель — не игрок: материалы и послания ему не адресуются")

# ---------- тайное и общее ----------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
with A.app.test_request_context():
    db = A.get_db()
    ts = A.now()
    for text, gm_only, priv in (("Общая строка лога", 0, None), ("Тайная строка для Мастера", 1, None),
                                ("Личная строка Торина: ячейка 2 круга", 0, uid["pl"])):
        db.execute("INSERT INTO log_entries (campaign_id, session_number, ts, sort, kind, text, gm_only, private_to)"
                   " VALUES (?, 1, ?, (SELECT COALESCE(MAX(sort), 0) + 1 FROM log_entries), 'info', ?, ?, ?)", (cid, ts, text, gm_only, priv))
    db.commit()
goblin = q("SELECT id FROM npcs WHERE name='Гоблин-проводник'")[0]["id"]
sage = q("SELECT id FROM npcs WHERE name='Старый мудрец'")[0]["id"]
x("UPDATE npcs SET in_scene = 1, data = ? WHERE id = ?",
  (json.dumps({"hp": "7", "race": "Гоблин", "occupation": "Шпион барона", "gm_notes": "Предаст в третьей главе"}, ensure_ascii=False), goblin))
x("UPDATE npcs SET in_scene = 1, listed = 0 WHERE id = ?", (sage,))
x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, in_scene, created_at, updated_at) VALUES (?, 'Тайный Лич', '{}', '[]', 1, 1, ?, ?)",
  (cid, A.now(), A.now()))
H = tv.get("/tv").get_data(as_text=True)
ok("Торин" in H and "Элара" in H, "на экране — герои отряда")
ok("Общая строка лога" in H, "в ленте — общие записи")
ok("Тайная строка для Мастера" not in H, "записи «только Мастеру» на экране нет")
ok("Личная строка Торина" not in H, "личных строк героя (ячейки, ресурсы) на экране нет")
ok("Гоблин-проводник" in H and "Гоблин" in H, "НПС в сцене — с открытыми полями")
ok("Шпион барона" not in H and "Предаст" not in H, "закрытые поля НПС и заметки Мастера не видны")
ok("Старый мудрец" not in H, "НПС, о котором игроки не знают, не показан")
ok("Тайный Лич" not in H and "???" in H, "НПС с закрытым именем — «???»")
ok("tv-view-scene" in H and '<div class="tv-npc-sub">Гоблин</div>' in H, "НПС в сцене — крупно, под именем открытая раса")
G = gm.get("/tv").get_data(as_text=True)
ok("Тайная строка для Мастера" not in G and "Шпион барона" not in G and "Старый мудрец" not in G,
   "у Мастера экран телевизора — тоже глазами игроков (предпросмотр)")

# ---------- бой: хиты врагов скрыты ----------
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
enemies = json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": enemies})
x("UPDATE combatants SET hp = 137, hp_max = 173 WHERE kind = 'enemy'")
F = tv.get("/tv/frame").get_json()
ok("Бой" in F["html"] and "Гоблин" in F["html"], "на экране — трекер боя")
import re as _re
_html = _re.sub(r"\?v=\d+", "", F["html"])      # номера версий файлов (по времени изменения) могут случайно содержать 137 или 173
ok("137" not in _html and "173" not in _html, "хиты врагов на экране не видны")
S = tv.get("/tv/state").get_json()
ok(S["combat_start"] and S["combat_start"][0]["key"].startswith("cb-"), "телевизор получает заставку начала боя")
ok(S["v"] is not None and S["screen"]["page"] == "party", "версия кампании и текущая страница")
ok("tv-view-combat" in F["html"] and 'class="tv-scene"' not in F["html"], "в бою экран отдан строю: НПС в сцене не показываются")
x("UPDATE npcs SET companion = 1, in_scene = 0 WHERE id = ?", (goblin,))
F2 = tv.get("/tv/frame").get_json()["html"]
ok("Гоблин · спутник" in F2 and "НПС-спутник" not in F2, "НПС в отряде — карточка как у героя, подпись из открытой расы: «Гоблин · спутник»")
ok("\u00a0ур." in F2, "«3 ур.» у героя не разрывается")
x("UPDATE npcs SET companion = 0, in_scene = 1 WHERE id = ?", (goblin,))

# ---------- материалы: только показанные всем ----------
png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")
gm.post(f"/campaign/{cid}/handouts", data={"csrf_token": gm.t, "title": "Карта пещер", "session_number": "1",
                                          "file": (io.BytesIO(png), "map.png")}, content_type="multipart/form-data")
hid = q("SELECT id FROM handouts WHERE title='Карта пещер'")[0]["id"]
gm.post(f"/handout/{hid}/show", data={"csrf_token": gm.t, "audience": "some", "uid": str(uid["pl"]), "seconds": "30", "countdown": "1"})
ok(tv.get("/tv/state").get_json()["handout"] is None, "показанное части игроков на экран не попадает")
ok(tv.get(f"/tv/handout/{hid}/file").status_code == 403, "и файл не отдаётся")
gm.post(f"/handout/{hid}/show", data={"csrf_token": gm.t, "audience": "all", "seconds": "30", "countdown": "1"})
L = tv.get("/tv/state").get_json()["handout"]
ok(L and L["title"] == "Карта пещер" and L["src"] and 28 <= L["left"] <= 30, "показанное всем — на весь экран, с отсчётом")
ok(tv.get(L["src"]).status_code == 200, "файл материала телевизору доступен, пока идёт показ")
ok(pl.get(L["src"]).status_code == 403, "игроку этот адрес не нужен и закрыт")
sid = q("SELECT id FROM handout_shows ORDER BY id DESC LIMIT 1")[0]["id"]
gm.post(f"/handout/show/{sid}/end", data={"csrf_token": gm.t})
ok(tv.get("/tv/state").get_json()["handout"] is None and tv.get(L["src"]).status_code == 403, "показ закрыт — материала нет")

# ---------- пульт ----------
with A.app.test_request_context():
    db = A.get_db()
    for title, content, secret in (("Брод", "Городок у реки. %% тут логово культа %%\n\nМост старый.", 0), ("Тайна барона", "Барон — вампир", 1)):
        db.execute("INSERT INTO articles (title, title_key, content, is_secret, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                   (title, A.key_of(title), content, secret, A.now(), A.now()))
    db.commit()
def remote(**data):
    return gm.post("/tv/remote", data=dict(csrf_token=gm.t, **data), headers={"X-Requested-With": "fetch"})
r = remote(action="page", page="wiki", arg="Тайна барона")
ok(r.status_code == 400 and "скрыта" in r.get_json()["error"], "скрытую статью на телевизор не вывести")
ok(pl.post("/tv/remote", data={"csrf_token": pl.t, "action": "page", "page": "campaigns"}).status_code == 403, "игрок пультом не управляет")
r = remote(action="page", page="wiki", arg="брод")
ok(r.status_code == 200 and r.get_json()["screen"]["page"] == "wiki" and r.get_json()["screen"]["arg"] == "Брод", "статья — на экран")
S = tv.get("/tv/state").get_json()
ok(S["screen"]["key"].endswith("|wiki|Брод"), "телевизор узнаёт о переключении")
F = tv.get("/tv/frame").get_json()["html"]
ok("Мост старый" in F and "логово культа" not in F, "статья без тайных кусков")
ok('data-fx-key="tv-pc-' in F and "<div hidden>" in F, "и на статье есть скрытые снимки героев — гибель и воскрешение покажутся сценой")
remote(action="zoom", dir="in"); remote(action="zoom", dir="in")
remote(action="scroll", dir="down"); remote(action="scroll", dir="down"); remote(action="scroll", dir="up")
ok(remote(action="layout", layout="scene").status_code == 400, "раскладки на пульте нет: вид «Отряда» телевизор выбирает сам")
s = tv.get("/tv/state").get_json()["screen"]
ok(s["zoom"] == 120 and s["scroll"] == 1 and "layout" not in s, "масштаб и прокрутка — с пульта")
for _ in range(20):
    remote(action="zoom", dir="in")
ok(tv.get("/tv/state").get_json()["screen"]["zoom"] == 180, "масштаб ограничен")
r = remote(action="page", page="recap", arg="1")
ok(r.get_json()["screen"]["page"] == "recap" and r.get_json()["screen"]["scroll"] == 0, "рекап сессии; прокрутка сбрасывается")
x("UPDATE tv_screen SET updated_at = datetime('now', 'localtime', '-6 minutes')")
ok(tv.get("/tv/state").get_json()["screen"]["page"] == "party", "через 5 минут без пульта — снова «Отряд»")
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "wiki", "arg": "Брод", "next": "/wiki/Брод"})
ok(r.status_code == 302 and "/wiki/" in r.headers["Location"], "кнопка «Показать на ТВ» со статьи возвращает к статье")
ok("Показать на ТВ" in gm.get("/wiki/Брод").get_data(as_text=True), "на странице статьи у Мастера — «Показать на ТВ»")

# ---------- новый уровень: сцена на телевизоре без имени героя ----------
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/levelup", data={"csrf_token": gm.t, "pc": [str(torin)]})
lv = [e for e in tv.get("/tv/state").get_json()["fx"] if e["kind"] == "tv-level"]
ok(len(lv) == 1 and "name" not in lv[0]["data"] and lv[0]["data"]["to"] == lv[0]["data"]["from"] + 1, "повышение уровня — сцена на телевизоре, без имени")
ok(not [e for e in pl.get("/live").get_json()["fx"] if e["kind"].startswith("tv-")], "игрокам событие телевизора не приходит (у владельца — своя сцена)")

# ---------- вход по одноразовому коду ----------
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "tv_code", "uid": tvid})
code = q("SELECT code FROM tv_keys WHERE user_id = ?", (tvid,))[0]["code"]
ok(re.fullmatch(r"[A-Z0-9]{6}", code), "Мастер получил код для телевизора")
ok(gm.post("/admin", data={"csrf_token": gm.t, "action": "tv_code", "uid": uid["pl"]}).status_code == 400, "код — только для наблюдателя")
fresh = A.app.test_client()
r = fresh.get(f"/tv/k/{code.lower()}")
ok(r.status_code == 302 and r.headers["Location"].endswith("/tv") and fresh.get("/tv").status_code == 200, "телевизор вошёл по коду")
ok(A.app.test_client().get(f"/tv/k/{code}").status_code == 400, "второй раз код не подходит")
gm.post("/admin", data={"csrf_token": gm.t, "action": "tv_code", "uid": tvid})
x("UPDATE tv_keys SET expires_at = datetime('now', 'localtime', '-1 minutes')")
code2 = q("SELECT code FROM tv_keys")[0]["code"]
ok(A.app.test_client().get(f"/tv/k?code={code2}").status_code == 400, "просроченный код не подходит")
x("UPDATE combats SET started_at = datetime('now', 'localtime', '-1 hour')")
r = remote(action="page", page="show", arg=str(hid))
ok(r.status_code == 200, "материал выбран для показа")
x("UPDATE tv_screen SET updated_at = datetime('now', 'localtime', '-6 minutes')")
s = tv.get("/tv/state").get_json()
ok(s["screen"]["page"] == "show" and s["handout"]["left"] is None, "показ без таймера")
ok(tv.get(s["handout"]["src"]).status_code == 200, "выбранный файл доступен ТВ")
remote(action="page", page="party")
ok(tv.get(s["handout"]["src"]).status_code == 403, "после показа файл закрыт")
ok(remote(action="page", page="show", arg="999999").status_code == 400, "несуществующий материал отклонён")
ok(not pl.get("/live").get_json()["common_sound_only"], "по умолчанию общие звуки на всех устройствах")
r = remote(action="sound", enabled="1")
ok(r.get_json()["screen"]["common_sound_only"] == 1, "Мастер включает общие звуки только на ТВ")
ok(pl.get("/live").get_json()["common_sound_only"], "игрок узнаёт настройку без перезагрузки")
ok('common_sound_only: true' in pl.get("/").get_data(as_text=True), "настройка доступна до первого опроса")
ok(pl.post("/tv/remote", data={"csrf_token": pl.t, "action": "sound", "enabled": "0"}).status_code == 403, "игрок не меняет общую настройку звука")
remote(action="page", page="campaigns")
ok(tv.get("/tv/state").get_json()["screen"]["common_sound_only"] == 1, "смена страницы сохраняет звук")
remote(action="sound", enabled="0")
ok(not pl.get("/live").get_json()["common_sound_only"], "звук возвращается на устройства")

# ---------- архив текущей сессии, тема и экранные кнопки ----------
x("UPDATE sessions SET started_at = datetime('now', 'localtime', '-45 minutes') WHERE campaign_id = ? AND status = 'running'", (cid,))
sn = q("SELECT number FROM sessions WHERE campaign_id = ? AND status = 'running'", (cid,))[0]["number"]
for number, text, secret in ((sn, "Старое событие этой сессии", 0), (sn - 1, "Событие прошлой сессии", 0),
                             (sn, "Скрытое старое событие", 1)):
    x("INSERT INTO log_entries (campaign_id, session_number, ts, sort, kind, text, gm_only)"
      " VALUES (?, ?, datetime('now', 'localtime', '-20 minutes'), (SELECT COALESCE(MAX(sort), 0) + 1 FROM log_entries), 'info', ?, ?)",
      (cid, number, text, secret))
x("INSERT INTO log_entries (campaign_id, session_number, ts, sort, kind, text)"
  " VALUES (?, ?, datetime('now', 'localtime', '-25 minutes'), (SELECT COALESCE(MAX(sort), 0) + 1 FROM log_entries), 'info', 'Самое раннее событие')", (cid, sn))
remote(action="page", page="party")
html = tv.get("/tv/frame").get_json()["html"]
ok('class="tv-log tv-log-old"' in html and "Старое событие этой сессии" in html, "старое событие доступно в скрытом списке")
ok("Событие прошлой сессии" not in html and "Скрытое старое событие" not in html, "архив не содержит другие сессии и тайные события")
recent_html = html.split('class="tv-log tv-log-recent"')[1].split('</ul>', 1)[0]
ok("Старое событие этой сессии" not in recent_html, "старое событие не показано среди последних")
ok(html.index("Общая строка лога") < html.index("Старое событие этой сессии") < html.index("Самое раннее событие"),
   "лента идёт по времени: новые события сверху")
ok('id="tv-theme-trigger"' in tv.get("/tv").get_data(as_text=True), "выбор темы есть на экране")
# стиль и тема ТВ: с пульта Мастера, одни на все экраны ТВ, не зависят от оформления учётных записей
tv_html = tv.get("/tv").get_data(as_text=True)
ok('data-style="sukno" data-theme="tavern"' in tv_html and 'id="tv-style-css"' in tv_html, "по умолчанию ТВ — «Сукно и свечи», «Таверна»")
r = tv.post("/tv/theme", data={"csrf_token": tv.t, "theme": "crypt"})
ok(r.status_code == 200 and r.get_json()["look"]["theme"] == "crypt" and 'data-theme="crypt"' in tv.get("/tv").get_data(as_text=True), "кнопка «Тема» на ТВ меняет тему экрана")
ok(tv.post("/tv/theme", data={"csrf_token": tv.t, "theme": "city"}).status_code == 400, "тема другого стиля с экрана ТВ отклонена")
remote = lambda **kw: gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "look", **kw}, headers={"X-Requested-With": "fetch"})
r = remote(style="neon")
look = r.get_json()["screen"]["look"]
ok(r.status_code == 200 and (look["style"], look["theme"], look["font"]) == ("neon", "city", "russo") and "/static/styles/neon.css" in look["css"], "пульт: новый стиль — с его первой темой и шрифтом")
r = remote(theme="synth")
ok(r.status_code == 200 and r.get_json()["screen"]["look"]["theme"] == "synth", "пульт: тема внутри стиля")
ok(remote(theme="tavern").status_code == 400 and remote(style="nope").status_code == 400, "пульт: чужая тема и неизвестный стиль отклонены")
tv_html = tv.get("/tv").get_data(as_text=True)
ok('data-style="neon" data-theme="synth" data-font="russo"' in tv_html and "/static/styles/neon.css" in tv_html, "ТВ показывает стиль и тему с пульта")
ok(tv.get("/tv/state").get_json()["screen"]["look"]["theme"] == "synth", "опрос ТВ сообщает стиль и тему — меняются на лету")
pl.post("/appearance", data={"csrf_token": pl.t, "style": "paper"})
tv.post("/appearance", data={"csrf_token": tv.t, "style": "arcade"})
ok('data-style="neon" data-theme="synth"' in tv.get("/tv").get_data(as_text=True), "оформление игрока и наблюдателя не меняет ТВ")
ok(pl.post("/tv/remote", data={"csrf_token": pl.t, "action": "look", "style": "paper"}).status_code in (302, 403), "игрок не меняет стиль телевизора")
ok(pl.post("/tv/theme", data={"csrf_token": pl.t, "theme": "synth"}).status_code == 403, "игрок не меняет тему телевизора")
remote(style="sukno")
# заставка перерыва и простоя: по умолчанию сюжеты сменяются сами, Мастер на пульте может выбрать один
ok(tv.get("/tv/state").get_json()["screen"]["look"]["saver"] == "mix", "заставка по умолчанию — сюжеты сменяются")
r = remote(action="saver", saver="winter")
ok(r.status_code == 200 and r.get_json()["screen"]["look"]["saver"] == "winter" and tv.get("/tv/state").get_json()["screen"]["look"]["saver"] == "winter",
   "пульт: заставка «Зимние сцены» доходит до ТВ опросом")
ok(remote(action="saver", saver="nope").status_code == 400 and tv.get("/tv/state").get_json()["screen"]["look"]["saver"] == "winter", "пульт: неизвестная заставка отклонена")
ok(remote(theme="tavern").status_code == 200 and tv.get("/tv/state").get_json()["screen"]["look"]["saver"] == "winter", "смена темы заставку не сбрасывает")
ok(pl.post("/tv/remote", data={"csrf_token": pl.t, "action": "saver", "saver": "scenes"}).status_code in (302, 403), "игрок заставку не меняет")
remote_html = gm.get("/tv/remote").get_data(as_text=True)
ok('data-look-saver="winter" aria-pressed="true"' in remote_html and remote_html.count("data-look-saver=") == len(A.TV_SAVERS), "на пульте — все заставки, выбранная отмечена")
ok(all(os.path.isfile(os.path.join(A.BASE_DIR, "static", "img", "savers", sid + ".webp")) for sid, _ in A.TV_SAVERS), "у каждой заставки на пульте есть картинка")
scenes_js = open(os.path.join(A.BASE_DIR, "static", "scenes-savers.js"), encoding="utf-8").read()
turn = open(os.path.join(A.BASE_DIR, "static", "tv-scenes.js"), encoding="utf-8").read().split("var ART = [", 1)[1].split("]", 1)[0]
ok(all(f"S('{sid}'" in scenes_js and f"'{sid}'" in turn for sid, _ in A.TV_SAVERS if sid not in ("mix", "fire", "scenes", "winter")), "каждый сюжет нарисован и стоит в смене")
ok(remote(action="saver", saver="whale").get_json()["screen"]["look"]["saver"] == "whale", "пульт: один выбранный сюжет")
tv_html = tv.get("/tv").get_data(as_text=True)
ok("/static/tv-scenes.js" in tv_html and "/static/tv-scenes.css" in tv_html, "ТВ подключает сцены заставки")
remote(action="saver", saver="fire")
ok(tv.get("/tv/state").get_json()["screen"]["look"]["saver"] == "fire", "пульт: вернуть костёр")
ok(tv.post("/tv/theme", data={"csrf_token": tv.t, "theme": "invalid"}).status_code == 400, "неизвестная тема отклонена")
before_nav = q("SELECT COALESCE(MAX(id), 0) AS id FROM tv_nav_commands")[0]["id"]
remote(action="nav", dir="down")
remote(action="nav", dir="press")
commands = [c for c in tv.get("/tv/state").get_json()["nav_commands"] if c["id"] > before_nav]
ok([c["direction"] for c in commands] == ["down", "press"], "быстрые команды пульта приходят в порядке нажатий")
# переход между страницами на телевизор браузер обрывал с ошибкой в консоли — сайт пропускает его сам (static/motion.js)
motion = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "motion.js"), encoding="utf-8").read()
ok("addEventListener('pageswap'" in motion and "pathname !== '/tv'" in motion and "vt.skipTransition()" in motion
   and "p.catch(function () {})" in motion and "/static/motion.js" in tv_html,
   "переход на /tv пропускается, его отмена обработана — без ошибки «Transition was aborted … opt-in disabled»")
# новая разметка обрывает идущую анимацию карточки: телевизор, как и сайт, ждёт её конца (но не при смене экрана Мастером)
tv_js = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "tv.js"), encoding="utf-8").read()
ok("if (!keyChanged && window.FX && FX.cardsBusy && FX.cardsBusy())" in tv_js.split("function refresh(keyChanged)")[1].split("fetch(")[0], "телевизор не перерисовывается, пока играет эффект карточки")
print("ALL OK")

