import io, time
from common import *
import seed  # noqa: F401
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "3"})
png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")
r = gm.post(f"/campaign/{cid}/handouts", data={"csrf_token": gm.t, "title": "Карта пещер", "session_number": "3",
                                              "replay_allow": "1", "limit_mode": "each", "limit": "1", "time_mode": "custom", "replay_seconds": "5",
                                              "file": (io.BytesIO(png), "map.png")}, content_type="multipart/form-data")
ok(r.status_code == 302, "материал загружен")
h = q("SELECT * FROM handouts")[0]
ok(h["kind"] == "image" and h["session_number"] == 3, "вид и сессия материала")
gm.post(f"/campaign/{cid}/handouts", data={"csrf_token": gm.t, "title": "Письмо барона", "body": "Приходите **в полночь**.", "session_number": "3"})
letter = q("SELECT id FROM handouts WHERE title='Письмо барона'")[0]["id"]
ok(pl.get(f"/handout/{h['id']}/file").status_code == 403, "до показа файл игроку недоступен")
ok("Карта пещер" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "до показа игрок не видит материал в списке")
# показ только Торину (pl), 30 с
r = gm.post(f"/handout/{h['id']}/show", data={"csrf_token": gm.t, "audience": "some", "uid": str(uid["pl"]), "seconds": "30", "countdown": "1"})
L = pl.get("/live").get_json()["handout"]
ok(L and L["title"] == "Карта пещер" and 28 <= L["left"] <= 30 and L["countdown"], "игрок получает показ с отсчётом")
ok(pl2.get("/live").get_json()["handout"] is None, "другой игрок показ не получает")
ok(pl.get(f"/handout/{h['id']}/file").status_code == 200, "во время показа файл доступен")
ok(pl2.get(f"/handout/{h['id']}/file").status_code == 403, "тому, кому не показали, — нет")
ok(any(e["gm_only"] for e in q("SELECT gm_only FROM log_entries WHERE text LIKE '%Карта пещер%'")), "показ части игроков — в логе только Мастеру")
# Мастер закрывает
sid = q("SELECT id FROM handout_shows")[0]["id"]
gm.post(f"/handout/show/{sid}/end", data={"csrf_token": gm.t})
ok(pl.get("/live").get_json()["handout"] is None and pl.get(f"/handout/{h['id']}/file").status_code == 403, "после закрытия — недоступно")
# пересмотр: 1 раз каждому, 5 с
hp = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Карта пещер" in hp and "Посмотреть (5 с)" in hp and "осталось: 1" in hp, "в списке игрока — пересмотр 1 раз по 5 с")
r = pl.post(f"/handout/{h['id']}/view", data={"csrf_token": pl.t}, headers={"X-Requested-With": "fetch"})
ok(r.get_json()["ok"], "пересмотр начат")
L = pl.get("/live").get_json()["handout"]
ok(L and L["mine"] and L["left"] <= 5, "пересмотр идёт 5 с")
ok(pl.get(f"/handout/{h['id']}/content").get_json()["src"], "содержимое доступно")
x("UPDATE handout_views SET started_at = datetime('now', 'localtime', '-10 seconds')")
ok(pl.get("/live").get_json()["handout"] is None, "время пересмотра вышло")
r = pl.post(f"/handout/{h['id']}/view", data={"csrf_token": pl.t}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 409, "второй раз нельзя — лимит")
ok("просмотры закончились" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "игрок видит, почему нельзя")
ok(pl2.post(f"/handout/{h['id']}/view", data={"csrf_token": pl2.t}).status_code == 403, "не получавший не может пересмотреть")
# записка всем, пока Мастер не закроет; на главной — в разделе сессии
gm.post(f"/handout/{letter}/show", data={"csrf_token": gm.t, "audience": "all", "until_closed": "1", "countdown": "1"})
L = pl2.get("/live").get_json()["handout"]
ok(L and L["left"] is None, "записка всем без ограничения времени")
c = pl2.get(L["content"]).get_json()
ok("<strong>в полночь</strong>" in c["html"], "текст записки — с разметкой")
home = pl2.get("/").get_data(as_text=True)
ok("Письмо барона" in home and "Раздаточные материалы" in home and "Карта пещер" not in home, "на главной — в разделе сессии, только полученное")
ok("Мастер не разрешил пересматривать" in home, "без разрешения — пометка")
hg = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Сейчас показывается" in hg and "Письмо барона" in hg and "показан 1 раз" in hg, "у Мастера — идущий показ и статистика")
gm.post(f"/handout/{h['id']}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM handouts WHERE id=?", (h["id"],)), "материал удалён")
# показ «до закрытия»: окно, закрытое игроком, не возвращается со следующим опросом и на других страницах
live = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "live.js"), encoding="utf-8").read()
ok("markSeen('ho-closed:' + info.key)" in live and "if (seen('ho-closed:' + info.key))" in live,
   "live.js: «Закрыть» запоминает показ, и он не открывается снова, пока Мастер не покажет заново")
print("ALL OK")
