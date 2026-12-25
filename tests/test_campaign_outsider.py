"""Страницы кампании закрыты тому, кто в ней не состоит: «Отряд», бой, календарь, карта, поля, НПС и API игрока.
Журнал, добыча и статистика закрыты давно — эти адреса показывали те же сведения в обход. Участникам, Мастеру и телевизору — как было."""
import json
from common import *
import seed  # noqa: F401
from vtt_util import new_field, add, tv_client, png

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
out = client("outsider")                     # ни в одной кампании, героев нет
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
# вторая кампания со своим игроком: сосед по сайту, но не по столу
c2 = x("INSERT INTO campaigns (number, name, status, created_at) VALUES (7, 'Чужая кампания', 'current', ?)", (A.now(),))
other = client("plc")
uid_c = q("SELECT id FROM users WHERE username='plc'")[0]["id"]
x("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (c2, uid_c))
seed_char = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, approval, status) VALUES (?, ?, 'Чужак', ?, ?, ?, 'approved', 'alive')",
              (c2, uid_c, json.dumps({"race": "human", "class": "rogue", "level": 3, "abilities_base": {"str": 10, "dex": 15, "con": 12, "int": 10, "wis": 10, "cha": 10}}), A.now(), A.now()))

# что есть в первой кампании: задание в журнале, добыча, идущая сессия, бой, карта мира, поле с фишкой, НПС
gm.post(f"/campaign/{cid}/journal/new", data={"csrf_token": gm.t, "kind": "quest", "title": "Найти барона", "body": "ТЕКСТ-ЗАДАНИЯ"})
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "name": "Рубин-ДОБЫЧА", "kind": "treasure", "qty": "1"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
field = new_field(gm, cid, "Поле-К1", publish=True)
add(gm, field, [["pc", torin]])
name = "outsider-world.png"
with open(os.path.join(A.MAP_DIR, name), "wb") as fh:
    fh.write(png(64, 64).read())
wmap = x("INSERT INTO campaign_maps (campaign_id, title, file, w, h, published, created_at, kind) VALUES (?, 'Карта-МИРА', ?, 64, 64, 1, ?, 'world')", (cid, name, A.now()))
x("INSERT INTO map_places (map_id, x, y, title, created_at) VALUES (?, 0.5, 0.5, 'МЕСТО-НА-КАРТЕ', ?)", (wmap, A.now()))
npc = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, created_at, updated_at) VALUES (?, 'Гоблин-проводник', ?, ?, 1, ?, ?)",
        (cid, json.dumps({"race": "Гоблин"}, ensure_ascii=False), json.dumps(["name", "race"]), A.now(), A.now()))

PAGES = [f"/campaign/{cid}/party", f"/campaign/{cid}/combat", f"/campaign/{cid}/calendar", f"/campaign/{cid}/map", f"/campaign/{cid}/map?tab=fields",
         f"/campaign/{cid}/map?f={field}", f"/campaign/{cid}/fields", f"/map/{wmap}/data", f"/map/{wmap}/file", f"/map/{field}/state", f"/map/{field}/data",
         f"/npc/{npc}", f"/api/player/campaigns/{cid}/party", f"/api/player/campaigns/{cid}/combat", f"/api/player/campaigns/{cid}/handouts",
         f"/api/player/campaigns/{cid}/field", f"/api/player/fields/{field}/state", f"/api/player/fields/{field}/image.jpg", f"/api/player/fields/{field}/fog.png",
         f"/campaign/{cid}/field-aim?actor=pc:{torin}"]
MARKS = ("Торин", "Элара", "Найти барона", "ТЕКСТ-ЗАДАНИЯ", "Рубин-ДОБЫЧА", "Гоблин", "Поле-К1", "Карта-МИРА", "МЕСТО-НА-КАРТЕ")


def look(c, url):
    r = c.get(url)
    body = r.get_data()
    r.close()
    text = body.decode("utf-8", "replace")
    try:
        text += json.dumps(json.loads(text), ensure_ascii=False)          # в ответах JSON русские слова закодированы
    except ValueError:
        pass
    return r.status_code, [m for m in MARKS if m in text]


for who, c in (("аккаунт без кампаний", out), ("игрок другой кампании", other)):
    bad = []
    for url in PAGES:
        code, seen = look(c, url)
        if code not in (403, 404) or seen:
            bad.append(f"{code} {url} видно: {seen}")
    ok(not bad, f"{who}: адреса чужой кампании закрыты — " + "; ".join(bad))
    r = c.post(f"/map/{field}/ping", data={"csrf_token": c.t, "x": "100", "y": "100"}, headers={"X-Requested-With": "fetch"})
    ok(r.status_code in (403, 404), f"{who}: указку на чужом поле не поставить — {r.status_code}")

# своим — как было
for url in PAGES:
    code, _ = look(pl, url)
    ok(code == 200 or (code == 204 and url.endswith("fog.png")), f"игрок кампании открывает {url}: {code}")          # 204 — тумана на поле нет
    code, _ = look(gm, url)
    ok(code == 200 or url.startswith("/api/player/"), f"Мастер открывает {url}: {code}")          # приложение игрока — не для Мастера
code, seen = look(pl, f"/campaign/{cid}/party")
ok({"Торин", "Найти барона", "Рубин-ДОБЫЧА"} <= set(seen), f"игрок кампании видит свой отряд, журнал и добычу: {seen}")
code, seen = look(other, f"/campaign/{c2}/party")
ok(code == 200 and "Чужак" in other.get(f"/campaign/{c2}/party").get_data(as_text=True), "игрок другой кампании — свою открывает")
# хозяин героя, которого Мастер убрал из участников, свою кампанию по-прежнему видит
x("DELETE FROM campaign_members WHERE campaign_id=? AND user_id=?", (c2, uid_c))
ok(look(other, f"/campaign/{c2}/party")[0] == 200, "хозяин героя без записи в участниках — отряд открыт")

# телевизор: поле, которое показывает пульт, по-прежнему открыто, остальное — нет
tv = tv_client(gm)
gm.post("/tv/remote", data={"csrf_token": gm.t, "page": "map", "arg": str(field), "campaign_id": str(cid)})
scr = q("SELECT page, arg FROM tv_screen WHERE id=1")[0]
if scr["page"] == "map" and scr["arg"] == str(field):
    r = tv.get(f"/map/{field}/state")
    ok(r.status_code == 200 and r.get_json().get("ok", True), f"телевизор читает поле, которое на экране: {r.status_code}")
else:
    x("UPDATE tv_screen SET page='map', arg=?, campaign_id=? WHERE id=1", (str(field), cid))
    r = tv.get(f"/map/{field}/state")
    ok(r.status_code == 200, f"телевизор читает поле, которое на экране: {r.status_code}")
ok(tv.get(f"/campaign/{cid}/party").status_code == 302, "страницы сайта телевизору закрыты, как раньше")
print("ALL OK")
