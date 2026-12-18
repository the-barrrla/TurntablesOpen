from common import *
import seed  # noqa: F401
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
out = client("stranger")
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
# журнал пишут все и всегда (сессии нет)
r = pl.post(f"/campaign/{cid}/journal/new", data={"csrf_token": pl.t, "kind": "quest", "title": "Найти барона", "body": "Пропал **вчера**."})
ok(r.status_code == 302, "игрок добавил задание вне сессии")
t = q("SELECT * FROM journal_threads")[0]
ok(t["as_name"] == "Торин", "подписано именем героя")
pl2.post(f"/journal/{t['id']}/note", data={"csrf_token": pl2.t, "kind": "theory", "text": "Барона похитили культисты", "public": "1"})
gm.post(f"/journal/{t['id']}/note", data={"csrf_token": gm.t, "kind": "note", "text": "Мастер: проверьте мельницу", "public": "1"})
# тайная заметка (по умолчанию): видят автор и Мастер
pl2.post(f"/journal/{t['id']}/note", data={"csrf_token": pl2.t, "kind": "idea", "text": "Подозреваю самого Торина"})
secret = q("SELECT * FROM journal_notes WHERE text LIKE 'Подозреваю%'")[0]
ok(secret["private"] == 1, "заметка в журнале по умолчанию тайная")
ok("Подозреваю" not in pl.get(f"/campaign/{cid}/journal").get_data(as_text=True), "другой игрок её не видит — ни в ветке, ни в ленте")
ok("Подозреваю" in pl2.get(f"/campaign/{cid}/journal").get_data(as_text=True), "автор видит")
ok("Подозреваю" in gm.get(f"/campaign/{cid}/journal").get_data(as_text=True), "Мастер видит")
ok(pl.post(f"/journal/note/{secret['id']}", data={"csrf_token": pl.t, "action": "edit", "text": "x"}).status_code == 403, "чужую тайную не править")
pl2.post(f"/journal/note/{secret['id']}", data={"csrf_token": pl2.t, "action": "visibility"})
ok("Подозреваю" in pl.get(f"/campaign/{cid}/journal").get_data(as_text=True), "автор открыл её всем")
pl2.post(f"/journal/note/{secret['id']}", data={"csrf_token": pl2.t, "action": "visibility"})
pl2.post(f"/journal/note/{secret['id']}", data={"csrf_token": pl2.t, "action": "delete"})
ok(not q("SELECT 1 FROM journal_notes WHERE id=?", (secret["id"],)), "свою тайную заметку автор удаляет сам, без Мастера")
h = pl.get(f"/campaign/{cid}/journal").get_data(as_text=True)
ok("Найти барона" in h and "культисты" in h and "Теория" in h and "<strong>вчера</strong>" in h, "запись, теория и разметка видны всем")
ok("Элара" in h and "Мастер" in h, "заметки подписаны героем и Мастером")
# правка чужой записи
pl2.post(f"/journal/{t['id']}", data={"csrf_token": pl2.t, "action": "edit", "title": "Найти барона фон Штейна", "kind": "quest", "body": "x"})
ok(q("SELECT title FROM journal_threads")[0]["title"] == "Найти барона фон Штейна", "любой правит любую запись")
pl.post(f"/journal/{t['id']}", data={"csrf_token": pl.t, "action": "status", "status": "done"})
ok(q("SELECT status FROM journal_threads")[0]["status"] == "done", "статус меняет любой")
# в отфильтрованном списке карточка задерживается на несколько секунд, чтобы показать печать, потом её там нет
J = f"/campaign/{cid}/journal"
h = pl2.get(J).get_data(as_text=True)
ok(f'id="t{t["id"]}" data-jt="done" data-jt-gone' in h and "jt-stamp jts-done" in h, "только что выполнена — уходит из «Открыто» со своей печатью")
ok("data-jt-gone" not in pl2.get(J + "?status=all").get_data(as_text=True), "в общем списке она остаётся на месте")
x("UPDATE journal_events SET created_at = '2020-01-01 00:00:00'")
ok("Найти барона" not in pl.get(f"/campaign/{cid}/journal").get_data(as_text=True).split('class="journal-feed')[0].split('journal-new')[1], "выполненное скрыто из «Открытые»")
# удаление игроком — запрос Мастеру
pl.post(f"/journal/{t['id']}", data={"csrf_token": pl.t, "action": "delete"})
ok(q("SELECT delete_req FROM journal_threads")[0]["delete_req"] is not None, "игрок только просит удалить")
toast = q("SELECT text FROM toasts WHERE user_id = (SELECT id FROM users WHERE username='gm')")
ok(any("просит удалить" in x_["text"] for x_ in toast), "Мастеру пришло уведомление")
ok("Ждут вашего решения" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "в «Отряде» у Мастера — пометка")
gm.post(f"/journal/{t['id']}", data={"csrf_token": gm.t, "action": "keep"})
ok(q("SELECT delete_req FROM journal_threads")[0]["delete_req"] is None, "Мастер оставил запись")
n = q("SELECT id FROM journal_notes WHERE text LIKE 'Барона%'")[0]["id"]
pl2.post(f"/journal/note/{n}", data={"csrf_token": pl2.t, "action": "delete"})
ok(q("SELECT delete_req FROM journal_notes WHERE id=?", (n,))[0]["delete_req"], "удаление заметки — тоже запрос")
gm.post(f"/journal/note/{n}", data={"csrf_token": gm.t, "action": "delete"})
ok(not q("SELECT 1 FROM journal_notes WHERE id=?", (n,)), "Мастер удалил заметку")
ok(len(q("SELECT * FROM journal_events")) >= 7, "лента «Что менялось» пишется")
ok(out.get(f"/campaign/{cid}/journal").status_code == 403, "чужой кампании журнал недоступен")
# личные заметки
npc = q("SELECT id FROM npcs LIMIT 1")[0]["id"]
r = pl.post("/notes/save", data={"csrf_token": pl.t, "kind": "npc", "id": str(npc), "text": "Подозрительно добрый"})
ok(r.get_json()["ok"], "заметка к НПС сохранена")
ok("Подозрительно добрый" in pl.get(f"/npc/{npc}").get_data(as_text=True), "игрок видит свою заметку")
ok("Подозрительно добрый" not in pl2.get(f"/npc/{npc}").get_data(as_text=True), "другой игрок — нет")
hg = gm.get(f"/npc/{npc}").get_data(as_text=True)
ok("Подозрительно добрый" in hg and "Заметки игроков" in hg, "Мастер видит заметки игроков")
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
pl.post("/notes/save", data={"csrf_token": pl.t, "kind": "character", "id": str(elara), "text": "Боится огня"})
ok("Боится огня" in pl.get(f"/character/{elara}").get_data(as_text=True), "заметка о чужом герое")
ok("Боится огня" not in pl2.get(f"/character/{elara}").get_data(as_text=True), "хозяин героя её не видит")
ok("Боится огня" in pl.get("/notes").get_data(as_text=True) and "Боится огня" in gm.get("/notes").get_data(as_text=True), "страница «Мои заметки» и у Мастера")
x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, created_at, updated_at) VALUES (?, 'Тайный', '{}', '[]', 0, ?, ?)", (cid, A.now(), A.now()))
hidden = q("SELECT id FROM npcs WHERE name='Тайный'")[0]["id"]
ok(pl.post("/notes/save", data={"csrf_token": pl.t, "kind": "npc", "id": str(hidden), "text": "x"}).status_code == 403, "к скрытому НПС заметку не написать")
ok(out.post("/notes/save", data={"csrf_token": out.t, "kind": "npc", "id": str(npc), "text": "x"}).status_code == 403, "к НПС чужой кампании — нельзя")
print("ALL OK")
