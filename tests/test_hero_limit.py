"""Предел героев на игрока (turntables/hero_limit.py): по умолчанию без предела; место держат живой, пропавший без вести
и черновик, освобождают погибший и покинувший отряд; прямым запросом, файлом LSS и переносом предел не обойти; Мастера он
не касается, но о лишнем герое сайт предупреждает; чужих героев в отказе нет."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
uid = q("SELECT id FROM users WHERE username = 'pl'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
x("DELETE FROM characters WHERE owner_id = ? AND id != ?", (uid, torin))
x("UPDATE characters SET status = 'alive', campaign_id = ?, owner_id = ? WHERE id = ?", (cid, uid, torin))
x("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, uid))
URL = "/characters/my"
text = lambda r: r.get_data(as_text=True)      # noqa: E731
count = lambda: q("SELECT COUNT(*) AS n FROM characters WHERE owner_id = ?", (uid,))[0]["n"]      # noqa: E731
top = lambda: q("SELECT heroes_max FROM campaigns WHERE id = ?", (cid,))[0]["heroes_max"]      # noqa: E731
HERO = {"race": "human", "class": "fighter", "background": "soldier", "ability_method": "standard",
        "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}


def save(**kw):
    r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": "Тест", "status": "current", "number": "1", "method": ["standard"], "feat_on": ["1", "4"], **kw})
    assert r.status_code == 302
    return text(gm.get(f"/campaign/{cid}/edit"))


def create(who=pl, name="Второй", **kw):
    return who.post("/character/new", data={"csrf_token": who.t, "name": name, "campaign_id": cid, "data": json.dumps(HERO), **kw})


def status(ch, st):
    return text(gm.post(f"/character/{ch}/status", data={"csrf_token": gm.t, "status": st}, follow_redirects=True))


ok(top() == 0, "по умолчанию предела нет")
ok(pl.get("/character/new").status_code == 200 and create().status_code == 302 and count() == 2, "без предела второго героя создают как раньше")
x("DELETE FROM characters WHERE owner_id = ? AND id != ?", (uid, torin))

# ---- предел 1: место занято ----
page = save(heroes_max="1")
ok(top() == 1 and 'name="heroes_max"' in page and "Обычно: 1" in page, "предел сохраняется, рядом подсказка про одного")
save(); ok(top() == 1, "форма без поля предела его не меняет")
r = pl.get(f"/character/new?campaign={cid}")
ok(r.status_code == 302, "к созданию героя не пускает до начала")
mine = text(pl.get(r.location))
ok("мест нет" in mine and "не больше 1 героя" in mine and "Место занято: Торин" in mine and "charcard add" not in mine, "в «Моих персонажах» сказано почему, кнопок создания нет")
ok(pl.get("/character/new").status_code == 302, "и без выбранной кампании, если она одна")
r = create()
ok(count() == 1 and r.status_code == 200 and "Место занято: Торин" in text(r) and "Второй" in text(r), "прямой запрос: герой не создан, введённое осталось в форме")

# ---- чужие и тайные герои в отказ не попадают ----
other = q("SELECT id FROM users WHERE username = 'pl2'")[0]["id"]
x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, approval, veiled, joined) VALUES (?, ?, 'Скрытень', '{}', ?, ?, 'approved', 1, 1)", (cid, other, A.now(), A.now()))
ok("Скрытень" not in text(pl.get(URL)) + text(create()) and "Торин" in text(create()), "чужой тайный герой в отказе не назван")

# ---- файл LSS ----
r = pl.get(f"/character/import-lss?campaign={cid}")
ok(r.status_code == 302, "загрузка из LSS: страница закрыта")
raw = json.dumps({"tags": [], "data": json.dumps({"name": {"value": "Файловый"}, "info": {"level": {"value": 1}, "charClass": {"value": "Воин"}, "race": {"value": "Человек"}}, "stats": {}}, ensure_ascii=False), "jsonType": "character", "version": "2"}, ensure_ascii=False)
ok(gm.post("/character/import-lss", data={"csrf_token": gm.t, "campaign": cid, "payload": raw}).status_code == 200, "(образец файла читается)")
r = pl.post("/character/import-lss/create", data={"csrf_token": pl.t, "campaign_id": cid, "payload": raw})
ok(r.status_code == 302 and count() == 1, "загрузка из LSS прямым запросом предел не обходит")

# ---- кто держит место ----
status(torin, "missing"); create()
ok(count() == 1, "пропавший без вести держит место")
for st in ("dead", "left"):
    status(torin, st)
    ok(pl.get(f"/character/new?campaign={cid}").status_code == 200 and "charcard add" in text(pl.get(URL)), f"{A.CHARACTER_STATUSES[st]}: место свободно")
ok("ht-add" in text(pl.get("/?site=1")), "на главной снова есть «Создать героя»")
ok(create(name="Наследник").status_code == 302 and count() == 2, "после гибели героя игрок создаёт нового")
new = q("SELECT id, approval FROM characters WHERE name = 'Наследник'")[0]
ok(new["approval"] == "draft" and create(name="Третий").status_code == 200 and count() == 2, "черновик до согласования тоже держит место")

# ---- Мастер сильнее предела, но предупреждён ----
s = status(torin, "alive")
ok(q("SELECT status FROM characters WHERE id = ?", (torin,))[0]["status"] == "alive" and "Сверх предела кампании: pl, героев 2 из 1" in s, "Мастер возвращает героя сверх предела с предупреждением")
ok("Больше предела:" in text(gm.get(f"/campaign/{cid}/edit")) and "pl (2 из 1)" in text(gm.get(f"/campaign/{cid}/edit")) and "Героев на игрока: 1, у кого-то больше" in text(gm.get("/")), "лишнее видно в настройках и на главной Мастера")
r = gm.post("/character/new", data={"csrf_token": gm.t, "name": "Подарок", "campaign_id": cid, "owner_id": uid, "data": json.dumps(HERO)}, follow_redirects=True)
ok(count() == 3 and "героев 3 из 1" in text(r), "Мастер создаёт игроку героя сверх предела")
r = gm.post("/character/new", data={"csrf_token": gm.t, "name": "Свой", "campaign_id": cid, "data": json.dumps(HERO)}, follow_redirects=True)
ok("Сверх предела" not in text(r), "героев Мастера предел не считает")

# ---- перенос из другой кампании ----
x("DELETE FROM characters WHERE owner_id = ? AND id != ?", (uid, torin))
c2 = x("INSERT INTO campaigns (name, status, number, created_at) VALUES ('Вторая', 'current', 2, ?)", (A.now(),))
x("INSERT INTO campaign_members VALUES (?, ?)", (c2, uid))
ok(pl.get("/character/new").status_code == 200, "есть кампания со свободным местом — создание открыто")
form = text(pl.get("/character/new"))
ok(f'<option value="{c2}" selected' in form and "(мест нет)" in form, "сразу выбрана кампания, где место есть")
create(name="Странник", campaign_id=c2)
st = q("SELECT id, data FROM characters WHERE name = 'Странник'")[0]
r = pl.post(f"/character/{st['id']}/edit", data={"csrf_token": pl.t, "name": "Странник", "campaign_id": cid, "data": st["data"], "rules_ack": "1"})
ok(r.status_code == 200 and q("SELECT campaign_id FROM characters WHERE id = ?", (st["id"],))[0]["campaign_id"] == c2, "перенести героя в полную кампанию игрок не может")
r = pl.post(f"/character/{torin}/edit", data={"csrf_token": pl.t, "name": "Торин II", "campaign_id": cid, "data": q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"], "rules_ack": "1"})
ok(r.status_code == 302 and q("SELECT name FROM characters WHERE id = ?", (torin,))[0]["name"] == "Торин II", "свой герой в полной кампании правится как обычно")

save(heroes_max=""); ok(top() == 0 and create(name="Ещё").status_code == 302, "пусто — снова без предела")
n = count(); pl.post("/character/import-lss/create", data={"csrf_token": pl.t, "campaign_id": cid, "payload": raw})
ok(count() == n + 1, "и тот же файл LSS теперь создаёт героя")
save(heroes_max="500"); ok(top() == 20, "больше 20 не поставить")
from turntables import rules_screen as RS
with A.app.test_request_context():
    x("UPDATE campaigns SET heroes_max = 2 WHERE id = ?", (cid,))
    ok(any("не больше 2 героев" in t for t, _ in RS.campaign_summary(A.campaign_rules(cid))), "ширма правил: предел назван")
print("ALL OK")
