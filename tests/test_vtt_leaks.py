"""Поле: ничего скрытого не уходит игроку и телевизору — спрятанные фишки, закулисье, «не на ТВ», заметки Мастера,
ссылки на статблоки, хиты врагов сверх настроек кампании, имена нераскрытых НПС; телевизор видит только поле на ТВ."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
secret_npc = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, created_at, updated_at) VALUES (?, 'Тайный Жрец', ?, '[]', 0, ?, ?)",
               (cid, json.dumps({"hp": "22"}), A.now(), A.now()))
mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
vis, hid, back, notv = add(gm, mid, [["mon", "srd:goblin", 4]], x=420, y=280)
(priest,) = add(gm, mid, [["npc", secret_npc]], x=105, y=385)
E = lambda ids, **kw: J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps(ids), **kw)  # noqa: E731
E([hid], hidden="1")
E([notv], tv_hide="1")
E([vis], note="у главаря ключ от клетки")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([back]), to=json.dumps({back: [-140, 105]}))      # закулисье

g = state(gm, mid).get_json()
ok("ключ от клетки" in text_of(state(gm, mid)) and "Тайный Жрец" in text_of(state(gm, mid)) and "srd:goblin" in text_of(state(gm, mid)),
   "проверка проверки: у Мастера эти слова в ответе есть")
ok({t["id"] for t in g["tokens"]} == {hero, vis, hid, back, notv, priest} and next(t for t in g["tokens"] if t["id"] == vis)["note"],
   "Мастер видит все фишки и свои заметки")

# ---------- игрок ----------
r = state(pl, mid)
p, text = r.get_json(), text_of(r)
ids = {t["id"] for t in p["tokens"]}
ok(ids == {hero, vis, notv, priest}, "игрок не получает спрятанную фишку и фишку в закулисье; «не на ТВ» — получает")
for word, what in (("srd:goblin", "ссылки на статблок"), ("ключ от клетки", "заметки Мастера"), ("Тайный Жрец", "имени нераскрытого НПС"),
                   ('"hidden"', "признака «спрятано»"), ('"note"', "поля заметки"), ('"monster"', "поля статблока"), ('"actor"', "ключей связи"),
                   ('"links"', "служебных ссылок"), ('"undo"', "состояния отмены"), ('"aspect"', "формы экрана ТВ")):
    ok(word not in text, f"в ответе игроку нет {what}")
tp = {t["id"]: t for t in p["tokens"]}
ok(tp[priest]["name"] == "???" and tp[priest]["img"] == "" and "hp" not in tp[priest]["live"], "нераскрытый НПС — «???», без портрета и хитов")
ok(tp[hero]["mine"] and tp[hero]["live"]["hp"] > 0 and not tp[vis].get("mine"), "своя фишка помечена; хиты героя видны")
ok(tp[vis]["key"] == f"t:{vis}" and "hp" not in tp[vis]["live"] and "pct" not in tp[vis]["live"], "хиты врагов скрыты (настройка кампании по умолчанию)")
x("UPDATE campaigns SET enemy_hp_vis = 'bar', live_version = live_version + 1 WHERE id = ?", (cid,))
lv = state(pl, mid).get_json()
t = next(t for t in lv["tokens"] if t["id"] == vis)
ok(t["live"].get("pct") == 100 and t["live"].get("word") == "невредим" and "hp" not in t["live"], "«шкала и слова»: доля и слово, без чисел")
x("UPDATE campaigns SET enemy_hp_vis = 'numbers', live_version = live_version + 1 WHERE id = ?", (cid,))
t = next(t for t in state(pl, mid).get_json()["tokens"] if t["id"] == vis)
ok((t["live"]["hp"], t["live"]["max"]) == (7, 7), "«числа»: хиты врага видны")
x("UPDATE campaigns SET enemy_hp_vis = 'hidden', live_version = live_version + 1 WHERE id = ?", (cid,))

# дельта тоже фильтруется
s0 = state(pl, mid).get_json()
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([hid, vis]), to=json.dumps({hid: [455, 455], vis: [-70, 35]}))
d = state(pl, mid, **poll(s0)).get_json()
ok(d["tokens"] == [] and set(d["gone"]) == {hid, vis}, "в дельте спрятанная и ушедшая в закулисье фишки — только как «исчезли»")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([vis]), to=json.dumps({vis: [385, 245]}))

# ---------- телевизор ----------
tv = tv_client(gm)
ok(state(tv, mid).status_code == 403 and tv.get(f"/map/{mid}/file").status_code == 403, "телевизор не получает поле, которого нет на ТВ")
P(gm, f"/map/{mid}/tv", action="show")
r = state(tv, mid)
t, text = r.get_json(), text_of(r)
ok(r.status_code == 200 and {k["id"] for k in t["tokens"]} == {hero, vis, priest}, "на ТВ нет спрятанного, закулисья и фишек «не на ТВ»")
ok(all(w not in text for w in ("srd:goblin", "ключ от клетки", "Тайный Жрец", '"hidden"', '"note"')) and not any(k.get("mine") for k in t["tokens"]),
   "в ответе телевизору нет ничего служебного")
ok(tv.get(f"/map/{mid}/file").status_code == 200 and tv.get(f"/map/{mid}/file?v=thumb").status_code == 200, "картинку показанного поля телевизор получает")
for url in (f"/map/{mid}/ping", f"/map/{mid}/token", f"/map/{mid}/undo", f"/map/{mid}/tv"):
    ok(tv.post(url, data={"csrf_token": tv.t, "x": "10", "y": "10"}).status_code == 403, f"телевизор ничего не меняет: {url}")
ok(tv.get(f"/map/{mid}/history").status_code == 302 and tv.get(f"/map/{mid}/palette").status_code == 302, "служебные запросы телевизору закрыты")
as_tv = state(gm, mid, **{"as": "tv"}).get_json()
ok([k["id"] for k in as_tv["tokens"]] == [k["id"] for k in t["tokens"]] and "undo" not in as_tv and all("note" not in k for k in as_tv["tokens"]),
   "«Глазами игрока» у Мастера — тот же ответ, что получает телевизор")
other = new_field(gm, cid, "Тайная комната", publish=False)
ok(state(tv, other).status_code == 403 and state(pl, other).status_code == 404, "другое, не показанное поле закрыто и телевизору, и игроку")
P(gm, f"/map/{other}/tv", action="show")
ok(state(tv, other).status_code == 200 and state(tv, mid).status_code == 403 and state(pl, other).status_code == 404,
   "Мастер может вывести на ТВ и не показанное игрокам поле; прежнее телевизору закрывается")
print("ALL OK")
