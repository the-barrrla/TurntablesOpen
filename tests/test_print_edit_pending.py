"""Лист для печати, согласованный герой (F-073): вторая правка из окна не стирает первую, ещё не принятую Мастером.
Окно открывается уже с правкой, которая ждёт, говорит об этом до «Сохранить» и заменяет прежнюю просьбу целиком."""
import json

from common import *
import seed
from seed import cid

gm, pl = (client(u, create=False) for u in ("gm", "pl"))
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps({"class": "fighter", "race": "human", "level": 3, "backstory": "Кузнец.", "notes": "",
   "personality": {"flaws": "Вспыльчив."}, "languages": "Общий",
   "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}, "ability_method": "standard"}, ensure_ascii=False), hero))
URL = f"/character/{hero}/print/edit"


def data():
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])


def asked():
    return q("SELECT * FROM rulings WHERE character_id = ? AND kind = 'edit' AND status = 'pending' ORDER BY id", (hero,))


def after():
    return json.loads(asked()[-1]["after"])


def view(what="story", who=pl):
    j = who.get(f"{URL}?what={what}").get_json()
    return {f["id"]: f["value"] for f in j["fields"]}, j["note"]


def send(what="story", who=pl, **kw):
    return who.post(URL, data=dict({"csrf_token": who.t, "what": what}, **kw)).get_json()


LIVE = data()
vals, note = view()
ok("решает Мастер" in note and "только у этого героя" not in note and "уже ждёт" not in note, f"окно заранее говорит, что правку решает Мастер: {note}")
ok(vals["flaws"] == "Вспыльчив." and vals["ideals"] == "", "пока ничего не ждёт — в полях лист")

# 1. идеалы → Мастеру
r = send(ideals="Свобода превыше всего.")
ok(r["ok"] and "Отправлено Мастеру" in r["note"] and data() == LIVE and len(asked()) == 1, "первая правка ушла Мастеру, лист прежний")
vals, note = view()
ok(vals["ideals"] == "Свобода превыше всего." and "уже ждёт" in note, f"окно показывает то, что ждёт Мастера: {vals['ideals']!r}, {note}")

# 2. окно шлёт только изменённое поле: привязанности. Идеалы из просьбы не пропадают
r = send(bonds="Должен трактирщику 3 зм.")
p = after()["personality"]
ok(r["ok"] and len(asked()) == 1 and (p["flaws"], p["ideals"], p["bonds"], p["traits"]) == ("Вспыльчив.", "Свобода превыше всего.", "Должен трактирщику 3 зм.", ""), f"в просьбе обе правки: {p}")
send(traits="Говорит мало.")
p = after()["personality"]
ok(p.get("traits") == "Говорит мало." and p.get("ideals") == "Свобода превыше всего." and p.get("bonds") == "Должен трактирщику 3 зм.", f"и третья к ним: {p}")

# 3. другое окно того же листа — языки — и своя предыстория: всё в одной просьбе
send("lang", languages="Общий, дварфийский")
send(backstory="Кузнец из Каменной Гавани.")
a_ = after()
ok(a_["languages"] == "Общий, дварфийский" and a_["backstory"] == "Кузнец из Каменной Гавани." and a_["personality"].get("ideals") == "Свобода превыше всего."
   and len(asked()) == 1 and data() == LIVE, "языки и предыстория легли в ту же просьбу, лист прежний")
ok(view("lang")[0]["languages"] == "Общий, дварфийский" and "уже ждёт" in view("lang")[1], "окно языков тоже показывает ожидающее")

# 4. то же самое второй раз — новой просьбы и новой строки в логе нет
n_rul, n_log = q("SELECT COUNT(*) n FROM rulings")[0]["n"], q("SELECT COUNT(*) n FROM log_entries")[0]["n"]
r = send(bonds="Должен трактирщику 3 зм.")
ok(r["ok"] and not r.get("note") and q("SELECT COUNT(*) n FROM rulings")[0]["n"] == n_rul and q("SELECT COUNT(*) n FROM log_entries")[0]["n"] == n_log, "ничего нового — ничего не отправлено")

# 5. вернул поле как на листе — оно уходит из просьбы, остальное ждёт
send(ideals="")
p = after()["personality"]
ok("Свобода" not in json.dumps(after(), ensure_ascii=False) and p.get("bonds") == "Должен трактирщику 3 зм." and p.get("traits") == "Говорит мало.", f"идеалы сняты, остальное ждёт: {p}")
ok(view()[0]["ideals"] == "", "и в окне поле снова пустое")

# 6. имя из редактора героя, которое тоже ждёт, правка из окна не теряет
body = {"csrf_token": pl.t, "name": "Торин Каменный", "campaign_id": str(cid), "data": json.dumps(dict(data(), **{k: after()[k] for k in ("personality", "languages", "backstory")}), ensure_ascii=False),
        "rules_ack": "1", "owner_id": str(seed.uid["pl"])}
pl.post(f"/character/{hero}/edit", data=body, content_type="multipart/form-data", follow_redirects=True)
ok(asked()[-1]["name_after"] == "Торин Каменный" and after()["languages"] == "Общий, дварфийский", "редактор: имя ждёт вместе с остальным")
send(flaws="Вспыльчив и упрям.")
ok(asked()[-1]["name_after"] == "Торин Каменный" and after()["personality"]["flaws"] == "Вспыльчив и упрям." and after()["languages"] == "Общий, дварфийский",
   f"после правки из окна имя и языки на месте: {asked()[-1]['name_after']}")

# прежние просьбы у Мастера в «Решённых» — «заменено новой правкой», а не «отозвано игроком»: игрок ничего не отзывал
done = gm.get("/rulings?tab=done").get_data(as_text=True)
ok("заменено новой правкой" in done and "отозвано игроком" not in done, "в «Решённых» прежние просьбы помечены «заменено новой правкой»")

# 7. Мастер принимает — на листе всё сразу
gm.post(f"/rulings/{asked()[-1]['id']}/decide", data={"csrf_token": gm.t, "action": "accept", "comment": ""}, follow_redirects=True)
d = data()
ok(d["personality"] == {"flaws": "Вспыльчив и упрям.", "bonds": "Должен трактирщику 3 зм.", "traits": "Говорит мало.", "ideals": ""} and d["languages"] == "Общий, дварфийский"
   and d["backstory"] == "Кузнец из Каменной Гавани." and q("SELECT name FROM characters WHERE id = ?", (hero,))[0]["name"] == "Торин Каменный" and not asked(),
   f"принято: {d['personality']}")

# 8. единственную правку вернул как было — просьба отозвана, окно так и говорит
LIVE = data()
send(ideals="Золото.")
ok(len(asked()) == 1, "новая правка ждёт")
r = send(ideals="")
ok(r["ok"] and "отозвана" in r["note"] and not asked() and data() == LIVE, f"вернул как было — просьбы нет: {r}")
ok("уже ждёт" not in view()[1], "и окно больше не говорит про ожидающее")
ok("отозвано игроком" in gm.get("/rulings?tab=done").get_data(as_text=True), "а эту просьбу игрок отозвал сам — так и написано")

# 9. Мастер правит тот же лист сразу, подпись прежняя
vals, note = view(who=gm)
ok(note == "Изменится только у этого героя.", f"у Мастера подпись прежняя: {note}")
r = send(who=gm, ideals="Порядок.")
ok(r["ok"] and not r.get("note") and data()["personality"]["ideals"] == "Порядок." and not asked(), "Мастер меняет лист сразу")

# 10. монеты, вещь и новая вещь: окно заранее говорит, что решает Мастер
ok(view("coins")[1] == "Потратить можно сразу, прибавку решает Мастер." and view("coins", gm)[1] == "Изменится только у этого героя.", "монеты: подпись для согласованного героя")
ok("когда Мастер примет" in view("new")[1] and "когда Мастер примет" not in view("new", gm)[1], "новая вещь: подпись для согласованного героя")
iid = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Амулет деда', 'gear', 2, 0, '{}', 99, ?)", (hero, A.now()))
ok(view(f"item:{iid}")[1] == "Уменьшить количество можно сразу, остальное решает Мастер.", f"своя вещь: {view(f'item:{iid}')[1]}")
print("ALL OK")
