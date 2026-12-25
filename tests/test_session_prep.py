"""Подготовка сессии и вступление: файлы сессии, порядок блоков, таймлайн, тайна до показа, показ на ТВ и у игроков, пульт."""
import io
import json
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import session_intro as I

# ---------- таймлайн ----------
files = {1: {"kind": "audio", "meta": {"duration": 200, "title": "Маяк", "artist": "Бард", "peaks": [0.5] * 50}},
         2: {"kind": "image", "meta": {}}, 3: {"kind": "audio", "meta": {"duration": 4}}, 4: {"kind": "video", "meta": {}}}
p = I.clean({"order": ["song", "splash", "highlight"], "song": {"file": 1, "start": 20, "mode": "full"},
             "highlight": {"frames": [{"file": 2, "text": "Ночь.\nМаяк погас.", "dur": 5, "sounds": [{"file": 3, "at": 1}]},
                                      {"file": None, "text": "", "dur": 4}, {"file": 4, "dur": 3}]}})
steps = I.timeline(p, files, "Огни гавани", 7)
ok([s["type"] for s in steps] == ["song", "splash", "highlight"], "блоки идут в порядке Мастера")
ok(steps[0]["dur"] == 180 and steps[0]["title"] == "Маяк" and steps[0]["artist"] == "Бард", "песня: длина без первых 20 секунд, теги из файла")
ok(steps[1]["t0"] == 180 and steps[1]["sub"] == "Огни гавани" and steps[1]["number"] == 7, "заставка — после песни, с названием сессии")
hl = steps[2]
ok(len(hl["frames"]) == 2 and hl["dur"] == 8 and hl["frames"][1]["t0"] == 5, "пустой кадр пропущен, кадры идут друг за другом")
ok(I.end_of(steps) == 180 + I.SPLASH_SEC + 8 and sorted(I.files_of(steps)) == [1, 2, 3, 4], "длина вступления и нужные ему файлы")
p2 = I.clean(dict(p, song=dict(p["song"], mode="under"), on={"splash": False}))
st2 = I.timeline(p2, files)
ok(st2[0]["dur"] == 0 and st2[0]["aend"] == 180 and st2[1]["type"] == "highlight" and st2[1]["t0"] == 0,
   "песня «фоном»: не занимает экран, звучит под хайлайтом; выключенная заставка пропущена")
ok(I.timeline(I.clean({"song": {"file": 2}, "on": {"splash": False}}), files) == [], "картинка вместо песни — блок не собирается")
bs = {b["type"]: b for b in I.blocks_state(I.clean({}), files)}
ok(not bs["song"]["usable"] and "не выбран" in bs["song"]["why"] and not bs["highlight"]["usable"], "что пропустится — видно заранее")
ok(I.clean({"order": ["x", "song"], "song": {"screen": "everywhere", "start": -5}})["order"] == ["song", "splash", "highlight"]
   and I.clean({"song": {"screen": "everywhere"}})["song"]["screen"] == "tv", "мусор в подготовке заменяется допустимым")

run = I.new_run(I.timeline(p, files, "", 1), 1000.0)
ok(I.current(run, 1010) == 0, "через 10 секунд на экране песня")
I.control(run, "skip", 1010)
ok(run["steps"][0]["dur"] == 10 and run["steps"][1]["t0"] == 10 and I.current(run, 1010.1) == 1, "«Пропустить» — сразу следующий блок")
I.control(run, "pause", 1012)
ok(I.elapsed(run, 1100) == 12, "на паузе время стоит")
I.control(run, "resume", 1100)
ok(abs(I.elapsed(run, 1101) - 13) < 1e-6, "после паузы — с того же места")
ok(I.replay_steps(run)[0]["dur"] == 180, "пересмотр — без пропусков Мастера")
run_u = I.new_run(st2, 0.0)
I.control(run_u, "skip", 2)
ok(run_u["steps"][0]["aend"] == 180, "пропуск кадров хайлайта не обрывает песню, звучащую фоном")
I.control(run_u, "music_off", 3)
ok(run_u["steps"][0]["aend"] == 3, "«Без музыки» гасит песню")

# ---------- страница подготовки ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
stranger = client("stranger")
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
r = gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t})
ses = q("SELECT * FROM sessions WHERE campaign_id = ? AND status = 'planned'", (cid,))
ok(r.status_code == 302 and len(ses) == 1 and ses[0]["number"] == 1, "«Подготовка сессии» создаёт следующую сессию")
sid = ses[0]["id"]
ok(gm.get(f"/campaign/{cid}/prep").headers["Location"].endswith(f"/session/{sid}/prep"), "и потом открывает её же")
page = gm.get(f"/campaign/{cid}/session/{sid}/prep").get_data(as_text=True)
ok("Файлы сессии" in page and "Вступление" in page and "Заставка начала сессии" in page, "страница подготовки")
ok(pl.get(f"/campaign/{cid}/session/{sid}/prep").status_code in (302, 403), "игроку подготовка закрыта")

up = gm.post(f"/campaign/{cid}/session/{sid}/files", headers={"X-Requested-With": "fetch"}, content_type="multipart/form-data",
             data={"csrf_token": gm.t, "file": [(io.BytesIO(b"ID3fake-mp3"), "Маяк.mp3"), (io.BytesIO(b"\x89PNG..."), "ночь.png"),
                                                 (io.BytesIO(b"GIF89a"), "волны.gif"), (io.BytesIO(b"x"), "вирус.exe")]}).get_json()
ok(len(up["files"]) == 3 and up["errors"] and "вирус.exe" in up["errors"][0], "загружаются картинки, гифки и звуки; чужие форматы — нет")
fid = {f["name"]: f["id"] for f in up["files"]}
ok({f["kind"] for f in up["files"]} == {"audio", "image"}, "вид файла — по расширению")
meta = gm.post(f"/session-file/{fid['Маяк']}/meta", data={"csrf_token": gm.t, "data": json.dumps(
    {"duration": 95.5, "peaks": [0.1, 0.9, 2], "title": "Песнь маяка", "artist": "Бард", "cover": fid["ночь"]})}).get_json()
ok(meta["meta"]["duration"] == 95.5 and meta["meta"]["peaks"] == [0.1, 0.9, 1.0] and meta["meta"]["cover"] == fid["ночь"],
   "браузер Мастера сообщает длину, волну, теги и обложку")
ok(pl.get(f"/session-file/{fid['Маяк']}").status_code == 403, "до игры игрок файл сессии не получит")

# «Из файлов сессий» в материалах и на картах: файлы этой сессии — первыми
from PIL import Image
png = io.BytesIO()
Image.new("RGB", (40, 30), (20, 40, 60)).save(png, "PNG")
png.seek(0)
up2 = gm.post(f"/campaign/{cid}/session/{sid}/files", headers={"X-Requested-With": "fetch"}, content_type="multipart/form-data",
              data={"csrf_token": gm.t, "file": [(png, "Карта гавани.png")]}).get_json()
fid["Карта гавани"] = up2["files"][0]["id"]
other = x("INSERT INTO sessions (campaign_id, number, updated_at, status) VALUES (?, 0, ?, 'finished')", (cid, A.now()))
x("INSERT INTO session_files (campaign_id, session_id, kind, name, file, size, created_at) VALUES (?, ?, 'image', 'Старый эскиз', 'nope.png', 1, ?)",
  (cid, other, A.now()))
pick = gm.get(f"/campaign/{cid}/session-files/pick?kinds=image").get_json()
ok(pick["groups"][0]["current"] and pick["groups"][0]["title"].startswith("Файлы этой сессии")
   and {f["name"] for f in pick["groups"][0]["files"]} == {"ночь", "волны", "Карта гавани"}, "сверху — «Файлы этой сессии», только картинки")
ok(len(pick["groups"]) == 2 and pick["groups"][1]["files"][0]["name"] == "Старый эскиз", "ниже — другие сессии кампании")
ok(pl.get(f"/campaign/{cid}/session-files/pick").status_code in (302, 403), "игроку список файлов сессий закрыт")
ok("data-sfile=" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "в окне материала — кнопка «Из файлов сессий»")
gm.post(f"/campaign/{cid}/handouts", data={"csrf_token": gm.t, "title": "", "body": "", "session_file": str(fid["ночь"])})
ho = q("SELECT * FROM handouts WHERE campaign_id = ? ORDER BY id DESC LIMIT 1", (cid,))
ok(ho and ho[0]["kind"] == "image" and ho[0]["title"] == "ночь" and ho[0]["file"], "материал из файла сессии — без повторной загрузки")
import os as _os
ok(_os.path.exists(_os.path.join(A.HANDOUT_DIR, ho[0]["file"])), "файл материала — своя копия")
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Гавань", "session_file": str(fid["Карта гавани"])})
ok(q("SELECT w, h FROM campaign_maps WHERE campaign_id = ? AND title = 'Гавань'", (cid,)) == [{"w": 40, "h": 30}], "карта кампании из файла сессии")
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Звук-карта", "session_file": str(fid["Маяк"])})
ok(not q("SELECT 1 FROM campaign_maps WHERE title = 'Звук-карта'"), "звук картой не станет")
r = gm.post(f"/campaign/{cid}/fields", headers={"X-Requested-With": "fetch"},
            data={"csrf_token": gm.t, "mode": "image", "title": "Причал", "session_file": str(fid["Карта гавани"])})
ok(r.get_json().get("ok") and q("SELECT 1 FROM campaign_maps WHERE kind = 'field' AND title = 'Причал'"), "поле из файла сессии")

frames = [{"file": fid["ночь"], "text": "Тем временем у маяка…", "dur": 5},
          {"file": fid["волны"], "text": "", "dur": 4, "sounds": [{"file": fid["Маяк"], "at": 0, "vol": 0.5}]}]
r = gm.post(f"/campaign/{cid}/session/{sid}/prep", data={
    "csrf_token": gm.t, "number": "1", "title": "Огни Серой гавани", "date": "", "epigraph": "Ранее…", "ready": "1",
    "order": "highlight,song,splash", "on_splash": "1", "on_highlight": "1", "on_song": "1", "splash_screen": "all",
    "song_file": str(fid["Маяк"]), "song_cover": "", "song_title": "", "song_artist": "", "song_start": "0",
    "song_fade_in": "2", "song_fade_out": "3", "song_mode": "full", "song_screen": "tv", "song_sound": "tv",
    "frames": json.dumps(frames + [{"file": 99999, "text": "чужой файл", "dur": 2}]), "hl_screen": "all", "hl_sound": "tv", "hl_bars": "1"})
prep = json.loads(q("SELECT prep FROM sessions WHERE id = ?", (sid,))[0]["prep"])
ok(r.status_code == 302 and prep["ready"] and prep["order"] == ["highlight", "song", "splash"], "подготовка сохранена: порядок и «готова»")
ok(prep["highlight"]["frames"][2]["file"] is None, "ссылка на файл другой сессии отбрасывается")
party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Подготовлена: <b>сессия 1 «Огни Серой гавани»</b>" in party and "хайлайт → песня → заставка" in party, "окно «Начать сессию» знает о подготовке")
home = gm.get("/").get_data(as_text=True)
ok("подготовлена, со вступлением" in home, "плитка «Начать сессию» — тоже")
ok("Огни Серой гавани" in home and "Огни Серой гавани" not in pl.get("/").get_data(as_text=True),
   "название подготовленной, но не сыгранной сессии в «Сюжете» видит только Мастер")

# предпросмотр: здесь — только Мастеру; на телевизоре — только телевизору
j = gm.post(f"/campaign/{cid}/session/{sid}/preview", data=dict(csrf_token=gm.t, where="here", order="song", on_song="1",
                                                                 song_file=str(fid["Маяк"]), song_mode="full")).get_json()
ok(j["ok"] and j["run"]["steps"][0]["type"] == "song" and j["run"]["steps"][0]["cover_src"], "предпросмотр без сохранения")
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvuser", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvuser", "password": "secret12"})
j = gm.post(f"/campaign/{cid}/session/{sid}/preview", data=dict(csrf_token=gm.t, where="tv", order="song", on_song="1",
                                                                 song_file=str(fid["Маяк"]))).get_json()
st = tv.get("/tv/state").get_json()
ok(j["tv"] and st["intro"] and st["intro"]["preview"], "предпросмотр на телевизоре")
ok(tv.get(st["intro"]["steps"][0]["src"]).status_code == 200, "телевизор получает файл предпросмотра")
ok(pl.get("/live").get_json()["intro"] is None and pl.get(f"/session-file/{fid['Маяк']}").status_code == 403,
   "игроки предпросмотр не видят и файл не получают")
gm.post(f"/campaign/{cid}/intro", data={"csrf_token": gm.t, "action": "stop"})
ok(tv.get("/tv/state").get_json()["intro"] is None, "Мастер остановил предпросмотр")

# ---------- начать сессию: вступление ----------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
row = q("SELECT status, intro_run FROM sessions WHERE id = ?", (sid,))[0]
run = json.loads(row["intro_run"])
ok(row["status"] == "running" and [s["type"] for s in run["steps"]] == ["highlight", "song", "splash"], "сессия началась со вступлением")
ok(not q("SELECT 1 FROM fx_events WHERE kind = 'session-start'"), "отдельной заставки нет — её покажет вступление в своё время")
ok(any("Вступление: хайлайт → песня → заставка" in r["text"] for r in q("SELECT text FROM log_entries")), "в логе — порядок вступления")
li = pl.get("/live").get_json()["intro"]
ok(li and li["role"] == "pl" and li["steps"][1]["title"] == "Песнь маяка" and li["steps"][1]["screen"] == "tv", "игрок получает вступление и настройки экранов")
ok(li["steps"][0]["frames"][0]["src"] and li["steps"][1]["cover_src"] and "now" in li and li["control"] == "", "адреса файлов и время сервера; пульта у игрока нет")
ok(pl.get(li["steps"][0]["frames"][0]["src"]).status_code == 200, "после старта игрок получает файлы вступления")
ok(stranger.get(li["steps"][0]["frames"][0]["src"]).status_code == 403, "чужой человек — нет")
ok(tv.get("/tv/state").get_json()["intro"]["role"] == "tv", "телевизор получает вступление")
g = gm.get("/live").get_json()["intro"]
ok(g["role"] == "gm" and g["control"], "у Мастера — пульт")
ok(pl.post(f"/campaign/{cid}/intro", data={"csrf_token": pl.t, "action": "stop"}).status_code in (302, 403), "игрок вступлением не управляет")
j = gm.post(f"/campaign/{cid}/intro", data={"csrf_token": gm.t, "action": "pause"}).get_json()
ok(j["ok"] and j["intro"]["paused"] is not None, "пауза")
j = gm.post(f"/campaign/{cid}/intro", data={"csrf_token": gm.t, "action": "resume"}).get_json()
ok(j["intro"]["paused"] is None, "продолжить")
j = gm.post(f"/campaign/{cid}/intro", data={"csrf_token": gm.t, "action": "skip"}).get_json()
ok(j["intro"]["steps"][1]["t0"] < 11, "пропустить хайлайт")
j = gm.post(f"/campaign/{cid}/intro", data={"csrf_token": gm.t, "action": "stop"}).get_json()
ok(j["ok"] and pl.get("/live").get_json()["intro"] is None, "остановить — у всех пропадает")
rp = pl.get(f"/campaign/{cid}/session/{sid}/replay").get_json()
ok(rp["ok"] and rp["run"]["steps"][0]["dur"] == 11, "после показа вступление можно пересмотреть — целиком")
ok(stranger.get(f"/campaign/{cid}/session/{sid}/replay").status_code == 403, "чужому — нет")
ok("Пересмотреть показанное" in gm.get(f"/campaign/{cid}/session/{sid}/prep").get_data(as_text=True), "кнопка пересмотра на странице подготовки")
home_pl = pl.get("/").get_data(as_text=True)
ok("Огни Серой гавани" in home_pl and f'data-intro-replay="/campaign/{cid}/session/{sid}/replay"' in home_pl,
   "в «Сюжете» у сыгранной сессии — «▶ Пересмотреть вступление»")
import re as _re
song_src = _re.search(r'data-song="([^"]+)"', home_pl)
ok("Песни кампании" in home_pl and "Песнь маяка" in home_pl and song_src and pl.get(song_src.group(1).replace("&amp;", "&")).status_code == 200,
   "«Песни кампании»: песня показанного вступления, файл игроку отдаётся")

# без вступления и без подготовки — прежняя заставка
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t})
sid2 = q("SELECT id FROM sessions WHERE campaign_id = ? AND number = 2", (cid,))[0]["id"]
gm.post(f"/campaign/{cid}/session/{sid2}/prep", data={"csrf_token": gm.t, "number": "2", "order": "splash,song,highlight",
                                                      "on_splash": "1", "ready": "1", "frames": "[]"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "2", "no_intro": "1"})
ok(not q("SELECT intro_run FROM sessions WHERE id = ?", (sid2,))[0]["intro_run"] and q("SELECT 1 FROM fx_events WHERE kind = 'session-start'"),
   "«Начать без вступления» — обычная заставка")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "3"})
ok(len(q("SELECT 1 FROM fx_events WHERE kind = 'session-start'")) == 2, "сессия без подготовки — тоже обычная заставка")

# удаление сессии убирает и её файлы
path = A.SESSION_FILE_DIR
name = q("SELECT file FROM session_files WHERE id = ?", (fid["ночь"],))[0]["file"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
gm.post(f"/campaign/{cid}/session/{sid}", data={"csrf_token": gm.t, "action": "delete", "confirm_number": "1"})
import os
ok(not q("SELECT 1 FROM session_files WHERE session_id = ?", (sid,)) and not os.path.exists(os.path.join(path, name)), "файлы удалённой сессии стёрты")
print("ALL OK")
