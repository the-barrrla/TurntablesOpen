"""Закладки, личные заметки к справочнику и «Сообщить Мастеру об ошибке»."""
import json
from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
F = {"X-Requested-With": "fetch"}


def post(c, url, **form):
    return c.post(url, data=dict(csrf_token=c.t, **form), headers=F)


# ---------- в карточке есть всё ----------
H = pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok("data-ref-star" in H and "В закладки" in H and "Нашли ошибку? Сообщить Мастеру" in H and 'data-note-kind="ref"' in H, "в карточке игрока: звёздочка, ошибка, заметка")
ok('href="/ref/marks"' not in H and ">Мои закладки<" not in H, "кнопки «Мои закладки» в карточке нет — она в меню")
ok(H.index('data-note-kind="ref"') < H.index("Нашли ошибку?"), "«Нашли ошибку?» — внизу, под заметкой")
ok("Группа" not in H and "data-ref-mark" in H and 'data-ref-folder=""' in H and "Новая папка" in H and "Убрать из закладок" in H and "<datalist" not in H,
   "звёздочка — меню папок: «Без папки», «Новая папка», «Убрать из закладок» (без текстового поля)")
G = gm.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok("data-ref-star" in G and "Нашли ошибку?" not in G, "Мастеру не нужно сообщать об ошибке самому себе")
ok("ref-marks.js" in pl.get("/ref/spells").get_data(as_text=True), "скрипт подключён")
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvmarks", "password": "secret12", "role": "spectator"})
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": "spells/fireball"}, headers=F)
ok("data-ref-tools" not in gm.get("/tv/frame").get_json()["html"], "на телевизоре карточка без закладок и заметок")

# ---------- закладка и папка ----------
r = post(pl, "/ref/mark", sec="spells", rid="fireball", star="1")
ok(r.status_code == 200 and r.get_json()["star"] is True, "звёздочка ставится")
r = post(pl, "/ref/mark", sec="spells", rid="fireball", grp="  Хочу   взять на 5 уровне ")
ok(r.get_json()["grp"] == "Хочу взять на 5 уровне", "папка закладки — без лишних пробелов")
post(pl, "/ref/mark", sec="gear", rid="wand-of-fireballs", star="1")
ok(post(pl, "/ref/mark", sec="spells", rid="nope", star="1").status_code == 404 and post(pl, "/ref/mark", sec="zzz", rid="x", star="1").status_code == 404,
   "нет записи — 404")
H = pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok("ref-star on" in H and "В закладках" in H and 'data-ref-folder="Хочу взять на 5 уровне"' in H
   and re.search(r'aria-checked="true" data-ref-folder="Хочу взять на 5 уровне"', H) and re.search(r'data-ref-star-fn>Хочу взять на 5 уровне<', H),
   "карточка помнит закладку и папку: галочка у папки, название папки на кнопке")
W = pl.get("/ref/spells/web?frag=1").get_data(as_text=True)
ok('data-ref-folder="Хочу взять на 5 уровне"' in W and re.search(r'aria-checked="true" data-ref-folder=""', W), "в другой карточке — та же папка в списке, выбрано «Без папки»")
M = pl.get("/ref/marks").get_data(as_text=True)
ok("Хочу взять на 5 уровне" in M and "Огненный шар" in M and "Палочка огненных шаров" in M and "Без папки" in M, "«Мои закладки»: папки и записи")
ok(M.index("Хочу взять на 5 уровне") < M.index("Без папки"), "«Без папки» — в конце")
ok("Огненный шар" not in pl2.get("/ref/marks").get_data(as_text=True), "чужих закладок не видно")
post(pl, "/ref/mark", sec="gear", rid="wand-of-fireballs", star="0")
ok(not q("SELECT 1 FROM ref_marks WHERE rid = 'wand-of-fireballs'"), "снятая закладка без заметки — строка убрана")
ok('href="/ref/marks"' in pl.get("/").get_data(as_text=True), "«Мои закладки» — в меню")

# ---------- личная заметка: общий note_box (вид «ref»), видят автор и Мастер ----------
key = q("SELECT id FROM ref_keys WHERE sec = 'spells' AND rid = 'fireball'")[0]["id"]
r = pl.post("/notes/save", data={"csrf_token": pl.t, "kind": "ref", "id": key, "text": "Тайный план: взять на 5 уровне"})
ok(r.status_code == 200 and r.get_json()["ok"], "заметка сохраняется в общих заметках")
ok(q("SELECT target_kind FROM notes WHERE text LIKE 'Тайный план%'")[0]["target_kind"] == "ref", "в таблице notes, вид ref")
ok("Тайный план" in pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True), "автор видит свою заметку")
ok("Тайный план" in pl.get("/spell/fireball").get_data(as_text=True), "та же заметка — на странице заклинания")
G = gm.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok("Тайный план" in G and "у игроков: 1" in G, "Мастер видит заметку игрока")
for url in ("/ref/spells/fireball?frag=1", "/ref/spells/fireball", "/spell/fireball", "/ref/marks", "/notes"):
    ok("Тайный план" not in pl2.get(url).get_data(as_text=True), "другой игрок заметку не видит: " + url)
ok("Тайный план" in pl.get("/ref/marks").get_data(as_text=True), "заметка — в «Моих закладках»")
N = pl.get("/notes").get_data(as_text=True)
ok("Тайный план" in N and "Справочник" in N and "/ref/spells/fireball" in N, "и на странице «Заметки»")
ok("Тайный план" in gm.get("/notes").get_data(as_text=True), "Мастер — на странице «Заметки»")
r = pl2.post("/notes/save", data={"csrf_token": pl2.t, "kind": "ref", "id": 999999, "text": "x"})
ok(r.status_code == 403, "к несуществующей карточке заметку не записать")
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": "spells/fireball"}, headers=F)
T = gm.get("/tv/frame").get_json()["html"]
ok("Тайный план" not in T and "mn-text" not in T, "заметки нет на телевизоре")

# ---------- заметки у всех видов карточек ----------
import re
from turntables.reference import SECTIONS
for S in SECTIONS:
    L = pl.get(f"/ref/{S['id']}").get_data(as_text=True)
    m = re.search(r'href="/ref/' + S["id"] + r'/([^"?#]+)"', L)
    ok(bool(m), "в разделе есть карточка: " + S["id"])
    h = pl.get(f"/ref/{S['id']}/{m.group(1)}?frag=1").get_data(as_text=True)
    ok('data-note-kind="ref"' in h, f"заметка в карточке {S['id']}/{m.group(1)}")
E = pl.get("/equipment/dagger").get_data(as_text=True)
ok('data-note-kind="ref"' in E, "заметка на странице снаряжения")
dk = q("SELECT id FROM ref_keys WHERE sec = 'weapons' AND rid = 'dagger'")
ok(bool(dk), "снаряжение — та же карточка, что в справочнике (оружие)")
B = gm.get("/bestiary/m/srd:goblin")
if B.status_code == 200:
    ok('data-note-kind="ref"' in B.get_data(as_text=True), "заметка Мастера в статблоке")
    bk = q("SELECT id FROM ref_keys WHERE sec = 'bestiary'")[0]["id"]
    gm.post("/notes/save", data={"csrf_token": gm.t, "kind": "ref", "id": bk, "text": "Гоблины прячут лучников"})
    ok(pl.post("/notes/save", data={"csrf_token": pl.t, "kind": "ref", "id": bk, "text": "x"}).status_code == 403, "игроку бестиарий закрыт и для заметок")
    ok("Гоблины прячут" not in pl.get("/notes").get_data(as_text=True), "заметку о существе игрок не видит")
    ok("Гоблины прячут" in gm.get("/notes").get_data(as_text=True), "у Мастера — в «Заметках»")
ok("/ref/note" not in pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True), "старого сохранения больше нет")

# ---------- «Сообщить Мастеру об ошибке» → «На решение» ----------
ok(post(pl, "/ref/report", sec="spells", rid="fireball", text="   ").status_code == 400, "пустое сообщение не уходит")
ok(post(gm, "/ref/report", sec="spells", rid="fireball", text="x").status_code == 403, "Мастер сам себе не пишет")
r = post(pl, "/ref/report", sec="spells", rid="fireball", text="Урон должен быть 8к6")
ok(r.status_code == 200 and r.get_json()["ok"], "сообщение отправлено")
row = q("SELECT * FROM rulings WHERE kind = 'ref'")[0]
ok(row["campaign_id"] == cid and row["status"] == "pending" and "Огненный шар" in row["place"]
   and json.loads(row["items"])[0] == {"text": "Урон должен быть 8к6", "sec": "spells/fireball"}, "вопрос в очереди Мастера")
R = gm.get("/rulings").get_data(as_text=True)
ok("Урон должен быть 8к6" in R and "Спасибо, поправлю" in R and "Это не ошибка" in R and "/ref/spells/fireball" in R, "в «На решение» — сообщение, ссылка и свои кнопки")
ok("Ошибка в справочнике" in json.dumps([dict(x) for x in q("SELECT text FROM log_entries WHERE campaign_id = ?", (cid,))], ensure_ascii=False),
   "строка в логе Мастеру")
ok("Урон должен быть 8к6" not in pl2.get(f"/campaign/{cid}/party").get_data(as_text=True), "другой игрок сообщения не видит")
r = gm.post(f"/rulings/{row['id']}/decide", data={"csrf_token": gm.t, "action": "accept", "comment": "Спасибо!"})
ok(q("SELECT status FROM rulings WHERE id = ?", (row["id"],))[0]["status"] == "accepted", "Мастер ответил")
ok(not q("SELECT 1 FROM rule_allowances"), "ответ на ошибку не становится хоумрулом")
toast = json.dumps([dict(x) for x in q("SELECT * FROM toasts")], ensure_ascii=False)
ok("поправит" in toast and "/ref/spells/fireball" in toast, "игроку — уведомление со ссылкой на карточку")
post(pl, "/ref/report", sec="gear", rid="rope", text="Не та цена") if q("SELECT 1 FROM ref_marks") else None
r2 = q("SELECT id FROM rulings WHERE kind = 'ref' AND status = 'pending'")
if r2:
    gm.post(f"/rulings/{r2[0]['id']}/decide", data={"csrf_token": gm.t, "action": "return"})
    ok(q("SELECT status FROM rulings WHERE id = ?", (r2[0]["id"],))[0]["status"] == "returned", "«Это не ошибка»")
print("ALL OK")
