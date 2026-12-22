"""Тайна недуга: пока Мастер не раскрыл болезнь, её названия, источника, лечения и сложности нет нигде, куда попадает игрок.

Дороги не перечисляются руками (tests/leak_roads.py): тест обходит ВСЕ адреса сайта, которые открываются по GET, от имени хозяина героя, другого
игрока и телевизора — на каждой стадии болезни. Новая страница попадёт под проверку сама. У каждой проверки есть пара:
Мастер своё видит, иначе «ничего не нашли» значило бы только, что болезни нет вовсе.
Ответы JSON разбираются: русские слова в сыром тексте закодированы \\uXXXX."""
import json

from common import *
import seed  # noqa: F401
from leak_roads import Roads

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # герой игрока pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # герой игрока pl2
F = {"X-Requested-With": "fetch"}
DAY = 1440
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * DAY + 19 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})


def post(c, url, **kw):
    r = c.post(url, data=dict(kw, csrf_token=c.t), headers=F)
    assert r.status_code == 200, (url, r.status_code, r.get_data(as_text=True)[:200])
    return r


NAME, SRC, FEEL, WORDS = "Кикиморова немочь", "Омут за старой гатью", "Пальцы сводит, во рту привкус тины.", "Так хворали у Гнилого брода."
SECRET = {"название": "икиморов", "источник": "старой гатью", "лечение": "Настой плакун-травы", "сложность": "Сл 27"}
post(gm, f"/campaign/{cid}/afflictions/ill", name=NAME, who="Болотная вода", ab="con", dc="27", delay="1к4", unit="2", feel=FEEL, fx=["exh", "hdh"],
     again="rest", bad="exh+1", good="exh-1", heal=SECRET["лечение"])
own = q("SELECT id FROM affliction_own WHERE name = ?", (NAME,))[0]["id"]

LOOSE = [f"/campaign/{cid}/action?actor=pc:{torin}", f"/campaign/{cid}/action?actor=pc:{elara}&target=pc:{torin}", f"/campaign/{cid}/action?actor=pc:{elara}&ty=spell",
         "/search?q=немочь", "/search?q=гать", f"/campaign/{cid}/log?q=немочь", f"/campaign/{cid}/party?tab=log", f"/campaign/{cid}/party?tab=table",
         f"/campaign/{cid}/afflictions?view=list:ill", f"/campaign/{cid}/afflictions?view=reveal:1", f"/campaign/{cid}/afflictions?view=show:1"]


ROADS = Roads(cid, (torin, elara), LOOSE, who=(("хозяин", pl), ("другой игрок", pl2), ("телевизор", tv)))
text, scan = ROADS.text, ROADS.scan


def nobody(stage, *words, who=None):
    ROADS.nobody(stage, *(words or tuple(SECRET.values())), who=who)


def seen(c):
    for p in c.get("/live").get_json()["prompts"]:
        if p["type"] == "affnote":
            post(c, p["url"])


nobody("до заражения", *SECRET.values(), "привкус тины", "пора симптомам", "нездоровится")       # своих болезней Мастера игроки не видят, и слова не встречаются сами

# ---------- просьба о спасброске ----------
go = post(gm, f"/campaign/{cid}/afflictions/infect", ill=f"own-{own}", how="ask", src=SRC, hero=[torin]).get_json()["go"]
nobody("спасбросок ждёт")
row = pl.get("/live").get_json()["rolls"][0]
ok(row["label"] == "Спасбросок" and not {"dc", "ability", "bonus"} & {k for k, v in row.items() if v}, f"в окне игрока нет ни характеристики, ни бонуса: {row}")
said = json.dumps(post(pl, row["url"], die1="2").get_json(), ensure_ascii=False)
ok(not any(w in said for w in SECRET.values()) and "провал" not in said.lower(), "ответ на бросок не говорит, провал ли это")
nobody("бросок сделан")
post(gm, f"/campaign/{cid}/afflictions/save/{go.split(':')[1]}", do="apply", n="2")
aid = q("SELECT id FROM afflictions ORDER BY id DESC")[0]["id"]

# ---------- скрытая болезнь ----------
nobody("болезнь скрыта", *SECRET.values(), "привкус тины")
ok("Болен" not in pl.get(f"/character/{torin}").get_data(as_text=True), "в листе ни следа")
bad = scan(gm, "икиморов")
ok(bad, "а Мастер видит её в своём окне и логе")
ok(SECRET["лечение"] in gm.get(f"/campaign/{cid}/afflictions?view=now").get_data(as_text=True), "и чем лечится — тоже")
raw = json.dumps([dict(r) for r in q("SELECT data FROM character_state WHERE character_id = ?", (torin,))], ensure_ascii=False)
ok("икиморов" not in raw and "affliction" not in raw, "в состоянии героя тайны нет: оно попадает в выгрузку и отмену")

# ---------- пришёл срок ----------
post(gm, f"/campaign/{cid}/time", action="add", minutes=str(3 * DAY))
nobody("срок вышел, Мастеру пришла полоса", *SECRET.values(), "привкус тины", "пора симптомам")
ok("пора симптомам" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "полоса есть у Мастера")

# ---------- симптомы видит только игрок героя ----------
post(gm, f"/affliction/{aid}/symptoms", feel=FEEL, fx=["exh", "hdh"], vis="hero")
nobody("симптомы, видит хозяин")
nobody("симптомы, чужие ничего не знают", "привкус тины", "нездоровится", who=(("другой игрок", pl2), ("телевизор", tv)))
ok(any("привкус тины" in text(pl, p)[1] for p in ("/live", f"/character/{torin}")), "хозяин читает, что чувствует")
seen(pl)
nobody("карточка прочитана")

# ---------- короткий отдых: кость хитов лечит вполовину, а столу причину не называем ----------
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"])
x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps(dict(st, hp=5), ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [torin]})
rid = q("SELECT id FROM rests ORDER BY id DESC")[0]["id"]
pl.post(f"/rest/{rid}/{torin}", data={"csrf_token": pl.t, "action": "spend", "value": "6", "from": "scene"}, headers=F)
line = next((r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 6") if "кость хитов" in r["text"]), "")
ok("половина" in line and "болезн" not in line, f"в общей строке нет слова «болезнь»: {line}")
gm.post(f"/rest/{rid}/close", data={"csrf_token": gm.t})
nobody("после короткого отдыха", "Болен", "болезнь: ", who=(("другой игрок", pl2), ("телевизор", tv)))

# ---------- отмена и повтор не проговариваются ----------
for _ in range(6):          # отдых записался поверх: отматываем до симптомов
    if q("SELECT stage FROM afflictions WHERE id = ?", (aid,))[0]["stage"] == "hidden":
        break
    gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(q("SELECT stage FROM afflictions WHERE id = ?", (aid,))[0]["stage"] == "hidden", "отмена вернула болезнь в тайну")
nobody("отменили симптомы")
post(gm, f"/affliction/{aid}/symptoms", feel=FEEL, fx=["exh", "hdh"], vis="all")
nobody("симптомы видят все")

# ---------- утро после отдыха ----------
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [torin, elara]})
rest = q("SELECT id FROM rests ORDER BY id DESC")
if rest:
    gm.post(f"/rest/{rest[0]['id']}/close", data={"csrf_token": gm.t})
nobody("утро после отдыха")
go = post(gm, f"/campaign/{cid}/afflictions/day", ids=str(aid)).get_json()["go"]
nobody("утренний спасбросок ждёт")
for r in pl.get("/live").get_json()["rolls"]:
    post(pl, r["url"], die1="2")
post(gm, f"/campaign/{cid}/afflictions/save/{go.split(':')[1]}", do="apply")
nobody("болезнь усилилась")

# ---------- раскрыта одному ----------
seen(pl)
post(gm, f"/affliction/{aid}/reveal", who=[torin], tell_name="1", words=WORDS)
ok(scan(pl, "икиморов"), "хозяин теперь знает название")
nobody("название знает хозяин, остального не рассказали", SECRET["источник"], SECRET["лечение"], SECRET["сложность"])
nobody("чужим не рассказали", *SECRET.values(), "Гнилого брода", who=(("другой игрок", pl2), ("телевизор", tv)))

# ---------- вылечена тайно: вторая болезнь, о которой никто не знал ----------
post(gm, f"/campaign/{cid}/afflictions/infect", ill=f"own-{own}", how="now", src=SRC, hero=[elara], n="4")
b = q("SELECT id FROM afflictions ORDER BY id DESC")[0]["id"]
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{b}", tv="1")
nobody("скрытую вылечили", *SECRET.values(), who=(("хозяин", pl2), ("телевизор", tv)))
ok(q("SELECT stage FROM afflictions WHERE id = ?", (b,))[0]["stage"] == "cured", "и она правда прошла")
print("ALL OK")
