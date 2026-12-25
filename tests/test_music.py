"""Плеер фоновой музыки: расписание и переходы (ядро), медиатека и плейлисты с метками, звук на ТВ и у игроков,
доступ к файлам, «Тише», фон и разовые звуки, бой со своим плейлистом, предложение плейлиста к карте."""
import io
import json
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2)
from turntables import music as MU
from turntables import music_core as C
import sqlite3

# ---------- ядро: расписание ----------
T = {i: {"id": i, "dur": 100.0, "tin": 0, "tout": 0} for i in (1, 2, 3)}
st = C.default_state()
C.start(st, 1000.0, T, [1, 2, 3], pl=7, xf=4)
ok(len(st["voices"]) == 1 and st["voices"][0]["end"] == 1100 and st["cur"]["next"] == 2, "плейлист начался с первого трека, следующий известен заранее")
C.resolve(st, 1080.0, T)
ok(len(st["voices"]) == 1, "за 20 секунд до конца следующий трек ещё не поставлен")
C.resolve(st, 1090.0, T)
v1, v2 = st["voices"]
ok(v2["t"] == 2 and v2["at"] == 1096 and v2["fin"] == 4 and v1["oat"] == 1096 and v1["fout"] == 4,
   "следующий трек поставлен заранее: плавный переход 4 секунды до конца первого")
ok(C.current_track(st, 1090.0) == 1 and abs(C.position(st, 1090.0) - 90) < 1e-6 and C.now_playing(st, 1090.0)[2] == 0,
   "пока следующий трек не начался, слышен и показывается прежний")
ok(C.current_track(st, 1097.0) == 2 and abs(C.position(st, 1097.0) - 1) < 1e-6, "переход начался — показывается новый трек")
st2 = json.loads(json.dumps(st))
C.seek(st2, 1091.0, T, 50)
ok(C.current_track(st2, 1092.0) == 1 and abs(C.position(st2, 1092.0) - 51) < 1e-6 and all(v["at"] <= 1092 for v in st2["voices"]),
   "перемотка до перехода — по звучащему треку; заранее поставленный следующий отменён")
st2 = json.loads(json.dumps(st))
C.set_repeat(st2, "one", 1091.0)
C.resolve(st2, 1091.0, T)
ok([v["t"] for v in st2["voices"]] == [1, 1], "сменили повтор перед переходом — следующий пересчитан")
C.resolve(st, 1101.0, T)
ok([v["t"] for v in st["voices"]] == [2] and st["cur"]["idx"] == 1, "доигравший трек убран из расписания")
C.resolve(st, 1000.0 + 96 * 7 + 10, T)
ok(st["cur"]["order"][st["cur"]["idx"]] == 2 and len(st["voices"]) <= 2, "сервер долго молчал — круг посчитан, играет нужный трек")

st = C.default_state()
C.start(st, 0.0, T, [1, 2], repeat="none", xf=0)
C.resolve(st, 150.0, T)
C.resolve(st, 260.0, T)
ok(st["cur"] is None and st["voices"] == [], "без повтора плейлист доигрывает и останавливается")
st = C.default_state()
C.start(st, 0.0, T, [1, 2], repeat="one", xf=2)
C.resolve(st, 95.0, T)
ok([v["t"] for v in st["voices"]] == [1, 1] and st["voices"][1]["at"] == 98, "повтор трека — сам с собой, через плавный переход")

st = C.default_state()
C.start(st, 0.0, T, [1, 2, 3])
C.pause(st, 30.0)
ok(st["cur"] is None and st["paused"]["pos"] == 30 and st["voices"][0]["oat"] == 30, "пауза запоминает место и затихает")
C.resume(st, 500.0, T)
v = C.voice(st, st["cur"]["vid"])
ok(v["off"] == 30 and v["at"] == 500 and abs(C.position(st, 510) - 40) < 1e-6, "продолжить — с того же места")
C.seek(st, 510.0, T, 70)
ok(abs(C.position(st, 511) - 71) < 1e-6, "перемотка")
C.skip(st, 512.0, T)
ok(C.current_track(st) == 2, "«Следующий»")
C.skip(st, 520.0, T, back=True)
ok(C.current_track(st) == 2 and abs(C.position(st, 520) - 0) < 1e-6, "«Назад» в середине трека — к его началу")
C.skip(st, 521.0, T, back=True)
ok(C.current_track(st) == 1, "«Назад» в начале трека — к предыдущему")
C.set_shuffle(st, True)
ok(C.current_track(st) == 1 and sorted(st["cur"]["order"]) == [1, 2, 3], "перемешивание не прерывает текущий трек")
C.set_shuffle(st, False)
ok(st["cur"]["order"] == [1, 2, 3] and st["cur"]["idx"] == 0, "без перемешивания — исходный порядок")

U = {1: {"id": 1, "dur": None, "tin": 0, "tout": 0}, 2: T[2]}
st = C.default_state()
C.start(st, 0.0, U, [1, 2])
ok(st["voices"][0]["end"] is None, "длина файла ещё не известна — следующий не ставится")
U[1]["dur"] = 50.0
C.resolve(st, 40.0, U)
ok(st["voices"][0]["end"] == 50 and len(st["voices"]) == 2, "экран сообщил длину — расписание продолжилось")
trim = {"id": 9, "dur": 100.0, "tin": 10, "tout": 40}
ok(C.bounds(trim) == (10, 40) and C.length(trim) == 30 and C.bounds(dict(trim, tout=200)) == (10, 100), "обрезка начала и конца трека")
st = C.default_state()
C.start(st, 0.0, T, [1, 2, 3])
C.resolve(st, 5.0, {2: T[2], 3: T[3]})
ok(C.current_track(st) == 2 and st["voices"][-1]["t"] == 2, "играющий трек удалили — плейлист продолжается со следующего")

st = C.default_state()
for t in range(1, 7):
    C.layer(st, 0.0, t, on=True)
ok(sum(l["on"] for l in st["layers"]) == C.LAYERS_MAX, "фон: одновременно не больше четырёх слоёв")
C.set_layers(st, 10.0, [{"t": 1, "v": 30}])
ok([(l["t"], l["v"]) for l in st["layers"] if l["on"]] == [(1, 30)], "набор фона плейлиста заменяет включённые слои")
C.sfx(st, 0.0, 5)
C.resolve(st, 20.0, {i: T[1] for i in range(1, 7)})
ok(st["sfx"] == [] and [l["t"] for l in st["layers"]] == [1], "старые разовые звуки и выключенные слои убираются")
C.duck(st, 3.0)
ok(st["duck"]["on"] and st["duck"]["at"] == 3, "«Тише» включается и помнит момент (для плавности)")

st = C.default_state()
C.start(st, 0.0, T, [1, 2], pl=1)
C.layer(st, 0.0, 3, on=True, vol=40)
snap = C.snapshot(st, 30.0)
C.start(st, 30.0, T, [3], pl=2)
C.set_layers(st, 30.0, [])
C.restore(st, 90.0, snap, T)
ok(st["cur"]["pl"] == 1 and abs(C.position(st, 90) - 30) < 1e-6 and [l["t"] for l in st["layers"] if l["on"]] == [3],
   "после боя — та же музыка с того же места и тот же фон")
ok(C.clean({"vol": "x", "out": "?", "cur": {"x": 1}})["vol"] == 70 and C.clean({"cur": {"x": 1}})["cur"] is None,
   "мусор в состоянии заменяется допустимым")

# ---------- сайт ----------
gm = seed.gm
tv = client("tvuser")
x("UPDATE users SET role = 'spectator' WHERE username = 'tvuser'")
pl = client("pl", create=False)
r = gm.get("/music")
html = r.get_data(as_text=True)
ok(r.status_code == 200 and "Музыка и звуки" in html and "Таверна" in html, "страница медиатеки открывается у Мастера")
ok(pl.get("/music").status_code == 403 and pl.post("/music/control", data={"csrf_token": pl.t, "action": "stop"}).status_code == 403,
   "игроку медиатека и пульт закрыты")
pls = {r["name"]: r["id"] for r in q("SELECT id, name FROM music_playlists")}
ok({"Таверна", "Бой", "Лес"} <= set(pls), "готовые плейлисты по настроению")
fire = q("SELECT id, kind FROM music_tracks WHERE file = 'static:campfire.ogg'")
ok(fire and fire[0]["kind"] == "ambient", "встроенный фон «Костёр»")
ok(q("SELECT gain FROM music_tracks WHERE file = 'static:campfire.ogg'")[0]["gain"] == 275, "костёр громче прежнего: запись тихая")
PACK = os.path.join(A.BASE_DIR, "static", "sounds", "player", "pack.json")
manifest = json.load(open(PACK, encoding="utf-8"))["sounds"]
meadow = q("SELECT id, kind, file, takes FROM music_tracks WHERE pack = 'meadow'")
ok(meadow and meadow[0]["kind"] == "ambient" and meadow[0]["file"] == "static:sounds/player/meadow-1.mp3" and len(json.loads(meadow[0]["takes"])) == 4,
   "встроенные звуки плеера в медиатеке: «Поле» — фон с четырьмя версиями")
meadow = meadow[0]["id"]
ok(q("SELECT COUNT(*) AS n FROM music_tracks WHERE pack != ''")[0]["n"] == len(manifest) >= 30
   and all(os.path.isfile(os.path.join(os.path.dirname(PACK), k["f"])) for s in manifest for k in s["takes"]),
   "все встроенные звуки в медиатеке, файлы всех версий на месте")
bm = {r["name"]: r for r in q("SELECT name, tags, file FROM music_tracks WHERE kind = 'music' AND pack != ''")}
ok(len(bm) >= 18 and {"Таверна: джига", "В бой", "Древнее зло", "Пустыня"} <= set(bm) and bm["В бой"]["file"] == "static:sounds/player/music/battle.mp3",
   "встроенная музыка ElevenLabs в медиатеке, файлы в своей папке")
ok(all(any(n.casefold() in r["tags"].split(", ") for r in bm.values()) for n in pls), "у каждого готового плейлиста есть встроенная музыка по метке")
tav = gm.get("/music/lib").get_json()
ok(len(next(p for p in tav["playlists"] if p["name"] == "Таверна")["ids"]) >= 2, "плейлист «Таверна» сразу не пустой")
for r in q("SELECT id FROM music_tracks WHERE kind = 'music' AND pack != ''"):     # дальше проверки — на своих треках Мастера
    gm.post(f"/music/track/{r['id']}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT id FROM music_tracks WHERE kind = 'music'") and os.path.isfile(os.path.join(os.path.dirname(PACK), "music", "battle.mp3")),
   "встроенную музыку можно убрать из медиатеки, файл при этом остаётся")
os.utime(PACK)
gm.get("/music/lib")
ok(not q("SELECT id FROM music_tracks WHERE kind = 'music'"), "убранная встроенная музыка не возвращается")
old = sqlite3.connect(":memory:")
old.execute("CREATE TABLE music_tracks (id INTEGER PRIMARY KEY, file TEXT)")
MU.upgrade(old)
ok({"pack", "takes", "take"} <= {r[1] for r in old.execute("PRAGMA table_info(music_tracks)")}, "база прежней версии получает столбцы версий")


def up(name, kind="music", tags=""):
    r = gm.post("/music/upload", data={"csrf_token": gm.t, "kind": kind, "tags": tags, "file": (io.BytesIO(b"ID3" + b"\0" * 64), name)},
                content_type="multipart/form-data", headers={"X-Requested-With": "fetch"})
    j = r.get_json()
    tid = j["added"][0]
    gm.post(f"/music/track/{tid}/meta", data={"csrf_token": gm.t, "duration": "120"})
    return tid


battle1 = up("Сеча_в_ущелье.mp3", tags="Бой, эпичное")
tavern1 = up("Пинта эля.mp3", tags="таверна")
tavern2 = up("Вечер у очага.ogg", tags="таверна, спокойное")
rain = up("Дождь.ogg", kind="ambient")
thunder = up("Гром.mp3", kind="sfx")
r = gm.post("/music/upload", data={"csrf_token": gm.t, "file": (io.BytesIO(b"x"), "vir.exe")}, content_type="multipart/form-data",
            headers={"X-Requested-With": "fetch"})
ok(r.get_json()["errors"] and not r.get_json()["added"], "не звуковой файл не принимается")
r = gm.get("/music?kind=ambient")
html = r.get_data(as_text=True)
ok(r.status_code == 200 and "Сеча в ущелье" in html and "Дождь" in html and 'data-ml-amb-on' in html, "медиатека показывает треки, метки и фон для плейлистов")
lib = gm.get("/music/lib").get_json()
byname = {p["name"]: p for p in lib["playlists"]}
ok(byname["Бой"]["ids"] == [battle1] and byname["Таверна"]["ids"] == [tavern2, tavern1],
   "метки сами раскладывают треки по плейлистам; «Бой» и «бой» — одна метка")
ok({"эпичное", "спокойное", "бой"} <= set(lib["tags"]) and lib["all"] == sorted(lib["all"], key=lambda t: next(
    x["name"].casefold() for x in lib["tracks"] if x["id"] == t)), "список меток и «Вся музыка» по названию")
r = gm.post("/music/playlist", data={"csrf_token": gm.t, "name": "Ночь в «Пони»", "icon": "u-potion", "tags": "спокойное",
                                     "tracks": json.dumps([battle1]), "ambient": json.dumps([{"t": rain, "v": 40}, {"t": thunder}]),
                                     "xfade": "6", "repeat": "all"}, headers={"X-Requested-With": "fetch"})
mine = next(p for p in r.get_json()["lib"]["playlists"] if p["name"] == "Ночь в «Пони»")
ok(mine["ids"] == [battle1, tavern2] and mine["ambient"] == [{"t": rain, "v": 40}],
   "свой плейлист: треки вручную плюс по меткам; в фоне плейлиста — только фоновые звуки")


def ctl(**kw):
    r = gm.post("/music/control", data=dict(csrf_token=gm.t, **{k: str(v) for k, v in kw.items()}))
    return r.get_json()


m = ctl(action="play", pl=mine["id"])
ok(m["ok"] and m["music"]["track"]["t"] == battle1 and m["music"]["track"]["pl_name"] == "Ночь в «Пони»", "плейлист включён с пульта")
ok([l["t"] for l in m["music"]["layers"] if l["on"]] == [rain], "вместе с плейлистом включился его фон")
live_gm = gm.get("/live").get_json()["music"]
ok(live_gm["track"]["title"] == "Сеча в ущелье" and live_gm["out"]["tv"] and not live_gm["out"]["pl"], "Мастер видит трек в опросе; звук по умолчанию — на телевизоре")
tvm = tv.get("/tv/state").get_json()["music"]
ok(tvm["on"] and tvm["voices"] and tvm["voices"][0]["src"].startswith("/music/file/") and tvm["layers"], "телевизор получает расписание звука")
ok(tv.get(tvm["voices"][0]["src"]).status_code == 200, "телевизор может загрузить звучащий файл")
ok(tv.get(f"/music/file/{tavern1}").status_code == 403, "файл, который сейчас не звучит, телевизору не отдаётся")
plm = pl.get("/live").get_json()["music"]
ok(not plm["on"] and "voices" not in plm and plm["line"]["title"] == "Сеча в ущелье", "игрокам звук выключен, но строка «Сейчас играет» есть")
ok(pl.get(tvm["voices"][0]["src"]).status_code == 403, "пока звук не у игроков, файл им не отдаётся")
ctl(action="out", key="pl", on=1)
plm = pl.get("/live").get_json()["music"]
ok(plm["on"] and plm["voices"] and pl.get(plm["voices"][0]["src"]).status_code == 200, "звук включён у игроков")
raw = json.dumps(pl.get("/live").get_json()["music"], ensure_ascii=False)
ok("Пинта" not in raw and "Ночь в" not in raw and "pl_name" not in raw, "игрокам не видны плейлисты и другие треки")
ctl(action="nowline", on=0)
ok("line" not in pl.get("/live").get_json()["music"], "строку «Сейчас играет» можно спрятать")
m = ctl(action="duck", on=1)["music"]
ok(m["duck"]["on"] and tv.get("/tv/state").get_json()["music"]["duck"]["on"], "«Тише» доходит до телевизора")
m = ctl(action="sfx", t=thunder)["music"]
ok(m["sfx"] and m["sfx"][0]["src"].endswith(f"v={q('SELECT file FROM music_tracks WHERE id = ?', (thunder,))[0]['file'][:8]}"),
   "разовый звук попадает в расписание")
ok(not ctl(action="layer", t=thunder)["ok"], "разовый звук нельзя включить слоем фона")
m = ctl(action="layer", t=fire[0]["id"], on=1, v=55)["music"]
ok(sorted(l["t"] for l in m["layers"] if l["on"]) == sorted([rain, fire[0]["id"]]) and m["layers"][-1]["src"].startswith("/static/"),
   "второй слой фона — встроенный костёр")


def take(tid, i, who=None):
    who = who or gm
    return who.post(f"/music/track/{tid}/take", data={"csrf_token": who.t, "i": str(i)}, headers={"X-Requested-With": "fetch"})


ctl(action="layer", t=meadow, on=1)
j = take(meadow, 2).get_json()
lay = next(l for l in j["music"]["layers"] if l["t"] == meadow)
x3 = next(x for x in j["lib"]["tracks"] if x["id"] == meadow)
ok(j["ok"] and lay["on"] and lay["src"].endswith("/static/sounds/player/meadow-3.mp3") and x3["take"] == 2 and x3["vers"] == 4,
   "версия 3 «Поля»: звучащий слой фона сам переходит на неё")
ok(tv.get("/tv/state").get_json()["music"]["layers"][-1]["src"].endswith("meadow-3.mp3"), "телевизор получает новую версию")
ok(gm.get("/music/state").get_json()["tv_live"] is True, "пульт знает, что экран телевизора открыт")
ok(lay["g"] > 5, "тихое «Поле» поднято больше чем на 200 %: при ползунке 60 оно звучит как во вкладке лаборатории")
ok(take(meadow, 9).status_code == 400 and take(meadow, 0, pl).status_code == 403, "несуществующей версии нет; игроку менять версии нельзя")
ok(take(fire[0]["id"], 0).status_code == 400, "у своего (не встроенного) звука версий нет")
ctl(action="layer", t=meadow, on=0)
door = q("SELECT id, takes FROM music_tracks WHERE pack = 'door-slam'")[0]
gm.post(f"/music/track/{door['id']}", data={"csrf_token": gm.t, "name": "Дверь хлопнула", "take": "1", "gain": "100"})
row = q("SELECT file, gain, take FROM music_tracks WHERE id = ?", (door["id"],))[0]
ok(row["file"].endswith("door-slam-2.mp3") and row["take"] == 1 and row["gain"] == json.loads(door["takes"])[1]["gain"],
   "в медиатеке версия выбирается в карточке звука, громкость у неё своя")
gm.post(f"/music/track/{door['id']}/delete", data={"csrf_token": gm.t})
st0 = os.stat(PACK)
x("UPDATE music_tracks SET gain = 100 WHERE file = 'static:campfire.ogg'")       # база до 18.12: костёр на 100 %
x("DELETE FROM music_pack_seen WHERE key = 'fix:builtin-gain'")
x("UPDATE music_tracks SET gain = 200 WHERE pack = 'meadow'")          # срезано прежним кодом
x("DELETE FROM music_pack_seen WHERE key = 'fix:pack-gain-1000'")
os.utime(PACK, (st0.st_atime, st0.st_mtime + 5))          # «обновили» список встроенных звуков
gm.get("/music/lib")
os.utime(PACK, (st0.st_atime, st0.st_mtime))
ok(q("SELECT gain FROM music_tracks WHERE file = 'static:campfire.ogg'")[0]["gain"] == 275, "в прежней базе костёр поднят один раз")
ok(q("SELECT gain FROM music_tracks WHERE pack = 'meadow'")[0]["gain"] == json.loads(q("SELECT takes FROM music_tracks WHERE pack = 'meadow'")[0]["takes"])[0]["gain"] > 200,
   "громкость встроенных звуков, срезанная до 200 %, восстановлена по списку версий")
ok(not q("SELECT 1 FROM music_tracks WHERE pack = 'door-slam'") and q("SELECT 1 FROM music_tracks WHERE pack = 'meadow'"),
   "удалённый Мастером встроенный звук сам не возвращается")
m = ctl(action="toggle")["music"]
ok(not m["track"]["playing"], "пауза")
m = ctl(action="toggle")["music"]
ok(m["track"]["playing"] and m["track"]["t"] == battle1, "продолжить")
m = ctl(action="next")["music"]
ok(m["track"]["t"] == tavern2, "следующий трек плейлиста")
m = ctl(action="vol", v=35)["music"]
ok(m["vol"] == 35 and tv.get("/tv/state").get_json()["music"]["vol"] == 35, "громкость")

# ---------- окно плеера и выбор, где звучит ----------
ok(gm.get("/music/window").status_code == 200, "окно плеера Мастера открывается")
m = ctl(action="out", key="gm", on=1)["music"]
ok(m["on"] and m["out"]["gm"] and gm.get("/music/state").get_json()["on"], "звук у Мастера — из окна плеера")
ok(tv.get("/music/state").get_json()["on"] is True, "телевизор спрашивает своё состояние")

# ---------- бой ----------
ctl(action="battle", pl=pls["Бой"], auto=1)
before = gm.get("/music/state").get_json()["track"]
x("INSERT INTO combats (campaign_id, updated_at, started_at) VALUES (?, ?, ?)", (seed.cid, A.now(), A.now()))
m = gm.get("/music/state").get_json()
ok(m["track"]["pl"] == pls["Бой"] and m["track"]["t"] == battle1 and m["battle"]["active"], "начался бой — заиграл плейлист боя")
x("DELETE FROM combats WHERE campaign_id = ?", (seed.cid,))
m = gm.get("/music/state").get_json()
ok(m["track"]["pl"] == mine["id"] and m["track"]["t"] == before["t"] and not m["battle"]["active"], "бой кончился — вернулась прежняя музыка")

# ---------- карта и предложение ----------
mid = x("INSERT INTO campaign_maps (campaign_id, title, file, w, h, created_at) VALUES (?, 'Таверна «Пони»', 'x.png', 100, 100, ?)", (seed.cid, A.now()))
gm.post(f"/music/playlist/{pls['Таверна']}", data={"csrf_token": gm.t, "maps": str(mid)})
x("UPDATE tv_screen SET page = 'map', arg = ? WHERE id = 1", (str(mid),))
sug = gm.get("/music/state").get_json().get("suggest")
ok(sug and sug["pl"] == pls["Таверна"] and sug["map_title"] == "Таверна «Пони»", "на ТВ карта таверны — пульт предлагает плейлист «Таверна»")
ok(q("SELECT tags FROM music_playlists WHERE id = ?", (pls["Таверна"],))[0]["tags"] == "таверна", "правка карт не стирает метки плейлиста")

# ---------- удаление ----------
gm.post(f"/music/track/{tavern2}/delete", data={"csrf_token": gm.t})
m = gm.get("/music/state").get_json()
ok(m["track"]["t"] != tavern2 and tavern2 not in m["track"]["order"], "удалённый трек ушёл и из играющего плейлиста")
gm.post(f"/music/playlist/{mine['id']}/delete", data={"csrf_token": gm.t})
m = gm.get("/music/state").get_json()
ok(m["track"]["pl"] is None and m["track"]["playing"], "удалили играющий плейлист — музыка не обрывается")
ok(gm.post(f"/music/track/{fire[0]['id']}/delete", data={"csrf_token": gm.t}).status_code == 302
   and os.path.isfile(os.path.join(A.BASE_DIR, "static", "campfire.ogg")), "встроенный звук убирается из медиатеки, файл сайта остаётся")

# новая база: первые страницы просят музыку в одну секунду — строку состояния создаёт кто-то один, остальные не падают
import threading

team, codes = [client("gm", admin=True, create=False) for _ in range(5)], []
for _ in range(6):
    x("DELETE FROM music_state")
    x("DELETE FROM music_playlists")
    gate = threading.Barrier(len(team))

    def first(c):
        gate.wait()
        codes.append(c.get("/live").status_code)

    crowd = [threading.Thread(target=first, args=(c,)) for c in team]
    [t.start() for t in crowd]
    [t.join() for t in crowd]
ok(codes == [200] * 30 and q("SELECT COUNT(*) n FROM music_state")[0]["n"] == 1, f"новая база, пятеро сразу: ошибок нет ({len(codes)} ответов)")
names = [r["name"] for r in q("SELECT name FROM music_playlists")]
ok(len(names) == len(set(names)) > 3, "подборки не задвоились")
print("ALL OK")
