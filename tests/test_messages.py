"""Тайные послания Мастера: разным игрокам разный текст, видит только адресат, «доставлено» и «прочитано», исчезающие."""
import json
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}

h = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('id="msg-dialog"' in h and "Торин" in h and 'name="to_1"' in h, "у Мастера на «Отряде» — кнопка и окно послания с группами")
ok('id="msg-dialog"' not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "у игрока окна послания нет")
ok(pl.get(f"/campaign/{cid}/messages").status_code == 403, "страница посланий Мастера игроку закрыта")

# две группы — разный текст; Мастер (не игрок) в получатели не попадает
r = gm.post(f"/campaign/{cid}/messages", data={
    "csrf_token": gm.t, "to_0": [uid["pl"], uid["gm"]], "body_0": "Торин, вы слышите шёпот за стеной.",
    "to_1": [uid["pl2"]], "body_1": "Элара, вам снится отец.", "style": "whisper", "sign_mode": "npc", "sign": "— Трактирщик Бром",
    "typewriter": "1", "sound": "1"})
ok(r.status_code == 302, "послание отправлено")
ms = q("SELECT * FROM gm_messages ORDER BY id")
ok(len(ms) == 2 and ms[0]["batch"] == ms[1]["batch"] and ms[0]["style"] == "whisper" and ms[0]["sign"] == "— Трактирщик Бром",
   "две группы — два послания одной отправки, вид и подпись сохранены")
ok([r_["user_id"] for r_ in q("SELECT user_id FROM gm_message_to WHERE message_id = ?", (ms[0]["id"],))] == [uid["pl"]],
   "Мастер в получатели не попал")
log = q("SELECT text, gm_only FROM log_entries ORDER BY sort DESC LIMIT 1")[0]
ok("Тайное послание" in log["text"] and "Торин" in log["text"] and "Элара" in log["text"] and log["gm_only"] == 1, "в логе — строка только Мастеру")

# у каждого — своё
L1, L2, G = pl.get("/live").get_json(), pl2.get("/live").get_json(), gm.get("/live").get_json()
ok(L1["message"]["body"] == "Торин, вы слышите шёпот за стеной." and L1["message"]["typewriter"], "Торин получает своё")
ok(L2["message"]["body"] == "Элара, вам снится отец.", "Элара получает своё")
ok(G["message"] is None, "Мастеру окно не приходит")
ok("шёпот" not in json.dumps(L2, ensure_ascii=False), "Элара не видит текст Торина")
ok(q("SELECT delivered_at FROM gm_message_to WHERE message_id = ? AND user_id = ?", (ms[0]["id"], uid["pl"]))[0]["delivered_at"],
   "открылось у игрока — отмечено «доставлено»")
h = gm.get(f"/campaign/{cid}/messages").get_data(as_text=True)
ok("доставлено" in h and "Трактирщик Бром" in h, "Мастер видит в архиве «доставлено»")
# 10.14: вид — карточками с подсказкой, предпросмотр всегда рядом (отдельной кнопки нет), «Отправленные N» наверху
ok(h.count('class="msg-sty"') == 5 and "ляжет в инвентарь" in h and "data-msg-pv" in h and "msg-preview" not in h
   and 'Отправленные <span class="badge">2</span>' in h, "форма: карточки вида, живой предпросмотр, счётчик отправленных")

# прочитать может только адресат
ok(pl2.post(f"/message/{ms[0]['id']}/read", data={"csrf_token": pl2.t}).status_code == 403, "чужое послание не отметить")
ok(pl.post(f"/message/{ms[0]['id']}/read", data={"csrf_token": pl.t}).status_code == 200, "Торин нажал «Прочитано»")
ok(pl.get("/live").get_json()["message"] is None, "больше не открывается")
ok("✓ прочитано" in gm.get(f"/campaign/{cid}/messages").get_data(as_text=True), "Мастер видит «прочитано»")
h = pl.get("/messages").get_data(as_text=True)
ok("шёпот за стеной" in h and "Трактирщик Бром" in h and "msg-replay" in h, "в «Посланиях» Торина — его послание, можно открыть снова")
torin_id = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
ok(not q("SELECT 1 FROM items WHERE owner_id = ? AND name LIKE 'Письмо%'", (torin_id,)), "шёпот в инвентарь не попадает")

# письмо остаётся у получателя: после прочтения — предмет в инвентаре его героя
n0 = len(q("SELECT id FROM gm_messages"))
gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid["pl"]], "body_0": "Встретимся у мельницы.", "style": "letter",
                                           "sign_mode": "npc", "sign": "— Барон", "sound": "1"})
letter = q("SELECT id FROM gm_messages ORDER BY id DESC LIMIT 1")[0]["id"]
pl.post(f"/message/{letter}/read", data={"csrf_token": pl.t})
it = q("SELECT * FROM items WHERE owner_id = ? AND name LIKE 'Письмо%'", (torin_id,))
ok(len(it) == 1 and it[0]["name"] == "Письмо Барон" and "у мельницы" in it[0]["data"], "прочитанное письмо легло в инвентарь Торина с текстом")
pl.post(f"/message/{letter}/read", data={"csrf_token": pl.t})
ok(len(q("SELECT * FROM items WHERE owner_id = ? AND name LIKE 'Письмо%'", (torin_id,))) == 1, "повторное «Прочитано» не дублирует")
gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid["pl"]], "body_0": "Сгорит.", "style": "note",
                                           "sign_mode": "none", "vanish": "1", "vanish_sec": "5"})
burn = q("SELECT id FROM gm_messages ORDER BY id DESC LIMIT 1")[0]["id"]
pl.post(f"/message/{burn}/read", data={"csrf_token": pl.t})
ok(not q("SELECT 1 FROM items WHERE owner_id = ? AND name LIKE 'Записка%'", (torin_id,)), "исчезающая записка не сохраняется")

# забытая галочка в одной группе — не отправляется ничего (браузер к тому же не даёт отправить и не стирает текст)
n1 = len(q("SELECT id FROM gm_messages"))
gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid["pl"]], "body_0": "Первой группе.", "body_1": "Забыли кому.", "style": "letter"})
ok(len(q("SELECT id FROM gm_messages")) == n1, "одна группа без получателей — ничего не отправлено, даже исправная")
ok("вам снится отец" not in h, "чужого послания в «Посланиях» нет")

# исчезающее: после прочтения не хранится
gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid["pl"]], "body_0": "Сгорит после прочтения.",
                                            "style": "letter", "sign_mode": "none", "vanish": "1", "vanish_sec": "5"})
m = pl.get("/live").get_json()["message"]
ok(m and m["vanish"] == 5 and m["sign"] == "" and m["style"] == "letter", "исчезающее письмо без подписи, 5 с")
ok("Сгорит" in pl.get("/messages").get_data(as_text=True), "пока не прочитано — есть в «Посланиях»")
pl.post(f"/message/{m['id']}/read", data={"csrf_token": pl.t})
ok("Сгорит" not in pl.get("/messages").get_data(as_text=True), "после прочтения исчезло у игрока")
ok("Сгорит" in gm.get(f"/campaign/{cid}/messages").get_data(as_text=True), "у Мастера в архиве осталось")

# очередь: два непрочитанных — по одному, по порядку
gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid["pl2"]], "body_0": "Второе для Элары.", "style": "note"})
ok(pl2.get("/live").get_json()["message"]["body"] == "Элара, вам снится отец.", "сначала — более раннее")
pl2.post(f"/message/{ms[1]['id']}/read", data={"csrf_token": pl2.t})
ok(pl2.get("/live").get_json()["message"]["body"] == "Второе для Элары.", "потом — следующее")

# пустые группы и неверные данные
n = len(q("SELECT id FROM gm_messages"))
gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid["pl"]], "body_0": "", "style": "nonsense"})
ok(len(q("SELECT id FROM gm_messages")) == n, "без текста — не отправлено")
gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid["gm"]], "body_0": "Себе"})
ok(len(q("SELECT id FROM gm_messages")) == n, "без игроков-получателей — не отправлено")

# удаление
last = q("SELECT id FROM gm_messages ORDER BY id DESC LIMIT 1")[0]["id"]
ok(pl2.post(f"/message/{last}/delete", data={"csrf_token": pl2.t}).status_code in (302, 403) and q("SELECT id FROM gm_messages WHERE id = ?", (last,)),
   "игрок удалить не может")
gm.post(f"/message/{last}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT id FROM gm_messages WHERE id = ?", (last,)) and pl2.get("/live").get_json()["message"] is None, "Мастер удалил — у игрока пропало")
ok(gm.get("/messages").status_code == 302, "«Тайные послания» в меню Мастера ведут в его архив")
print("ALL OK")
