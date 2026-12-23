"""Картинка вещи (turntables/item_pics.py): значок из набора или своя, права, тайна неопознанной вещи, путь по добыче, дележу и лавке."""
import io
import json
import re

from common import A, client, ok, q, x
import seed
from PIL import Image
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
hero = q("SELECT id FROM characters WHERE owner_id=?", (uid["pl"],))[0]["id"]
other = seed.char("Мирра", uid["pl2"], {"class": "cleric", "race": "human", "level": 3})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
F = {"X-Requested-With": "fetch"}


def png(w=300, h=200):
    b = io.BytesIO()
    im = Image.new("RGB", (w, h), (30, 60, 200))
    im.paste((220, 40, 30), (0, 0, w // 2, h))         # слева красное, справа синее: видно, какой кадр взят
    im.save(b, "PNG")
    b.seek(0)
    return b


def up(c, **kw):
    d = dict(kw, csrf_token=c.t)
    if "base" not in d:
        d["file"] = (png(), "x.png")
    with c.post("/item-pic", data=d, headers=F, content_type="multipart/form-data") as r:
        return r.status_code, r.get_json(silent=True) or {}


def put(c, w, i, **kw):
    r = c.post("/item-pic/set", data=dict(kw, w=w, id=i, csrf_token=c.t), headers=F)
    return r.status_code


def got(c, base, k="s"):
    with c.get(f"/item-pic/f/{base}.{k}.webp") as r:
        r.get_data()
        return r.status_code


def item(name="Меч", owner=None, **d):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'weapon', 1, 1, ?, 0, ?)",
             (owner or hero, name, json.dumps(d), A.now()))


def data(i, table="items"):
    return json.loads(q(f"SELECT data FROM {table} WHERE id=?", (i,))[0]["data"])


def text(c, url):
    return c.get(url).get_data(as_text=True)


# ---------- набор значков: спрайт и список совпадают, у каждого есть имя и раздел ----------
lst = json.load(open(A.app.static_folder + "/item-icons.json", encoding="utf-8"))
svg = open(A.app.static_folder + "/item-icons.svg", encoding="utf-8").read()
ids = [i["id"] for i in lst["icons"]]
ok(len(ids) > 300 and len(set(ids)) == len(ids), "значков много, id разные")
ok(sorted(re.findall(r'id="it-([^"]+)"', svg)) == sorted(ids), "спрайт и список — из одного источника")
ok(all(i["n"] and i["g"] in {g[0] for g in lst["groups"]} for i in lst["icons"]), "имя и раздел у каждого")

first = "sword bow crossbow potion ring rope torch key book coin gem shield helmet boots cloak dagger axe staff scroll map chest backpack unknown".split()
ok(set(first) <= set(ids), "прежние id на месте: они записаны у вещей в базе")

# ---------- игрок и его вещь ----------
a = item()
ok(put(pl, "item", a, img="i:sword") == 200 and data(a) == {"img": "i:sword"}, "игрок ставит значок своей вещи")
ok("#it-sword" in text(pl, f"/character/{hero}") and "#it-sword" in text(pl, f"/campaign/{cid}/party"), "значок на листе и в сумке")
ok(put(pl, "item", a, img="i:нет-такого") == 403 and put(pl, "item", a, img="../../x") == 403, "чужое в поле не проходит")
ok(put(pl2, "item", a, img="i:axe") == 403 and data(a)["img"] == "i:sword", "чужому герою — нельзя")
code, j = up(pl)
mine = j["v"]
ok(code == 200 and re.fullmatch(r"p[0-9a-f]{10}", mine), "своя картинка загружена")
ok(got(pl, mine) == 200 and got(gm, mine) == 200 and got(pl2, mine) == 404, "пока картинка нигде не стоит, её видят хозяин и Мастер")
b = item("Топор", other)
ok(put(pl2, "item", b, img=mine) == 403, "чужую картинку по адресу к себе не поставить")
ok(put(pl, "item", a, img=mine) == 200 and got(pl2, mine) == 200, "картинку на вещи видит отряд")
ok(put(pl, "item", a, true_img="i:axe") == 403 and "true_img" not in data(a), "«Настоящую» игрок не ставит")
code, j = up(pl, base=mine, cx="0", cy="50")
with pl.get(f"/item-pic/f/{j['v']}.s.webp") as r:
    left = Image.open(io.BytesIO(r.get_data())).convert("RGB")
ok(code == 200 and j["v"] != mine and left.size == (256, 256) and left.getpixel((150, 128))[0] > 150, "кадр сдвинут влево: в нём красная половина")
code, j = up(pl2, base=j["v"])
ok(code == 400, "чужую, ещё не поставленную картинку не перекадрировать")
with pl.post("/item-pic", data={"csrf_token": pl.t, "file": (io.BytesIO(b"text"), "x.png")}, headers=F, content_type="multipart/form-data") as r:
    ok(r.status_code == 400 and "не картинка" in r.get_json()["error"], "не картинка — понятный отказ")

# ---------- правка вещи картинку не теряет; поле формы её меняет ----------
form = {"csrf_token": pl.t, "action": "save", "name": "Меч", "kind": "weapon", "qty": "1", "weight": "1"}
pl.post(f"/item/{a}", data=form, headers=F)
ok(data(a)["img"] == mine, "правка без поля картинку бережёт")
pl.post(f"/item/{a}", data=dict(form, img="i:axe", true_img=""), headers=F)
ok(data(a)["img"] == "i:axe", "поле «Картинка» в окне вещи")
pl.post(f"/character/{hero}/items", data=dict(form, name="Щепка", kind="other", img="i:wood"), headers=F)
ok(json.loads(q("SELECT data FROM items WHERE name='Щепка'")[0]["data"])["img"] == "i:wood", "новая вещь — сразу со значком")

# ---------- картинка Мастера ----------
ok(put(gm, "item", a, img="i:crown") == 200 and data(a)["img_gm"] is True, "Мастер ставит любой вещи")
ok(put(pl, "item", a, img="i:sword") == 403 and put(pl, "item", a, img="") == 403, "картинку Мастера игрок не меняет и не убирает")
pl.post(f"/item/{a}", data=dict(form, img="i:axe"), headers=F)
ok(data(a)["img"] == "i:crown", "и через окно вещи тоже")
ok(put(gm, "item", a, img="") == 200 and "img" not in data(a) and "img_gm" not in data(a), "Мастер убрал")
ok(put(pl, "item", a, img="i:sword") == 200, "снова может ставить игрок")

# ---------- неопознанная вещь: «Настоящую» игрок не видит ни словом, ни файлом ----------
look, true = up(gm)[1]["v"], up(gm)[1]["v"]
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "row": "1", "r1_name": "Копьё бури", "r1_kind": "weapon", "r1_unid": "1",
                                       "r1_unid_name": "Странное копьё", "r1_img": look, "r1_true_img": true})
lid = q("SELECT id FROM loot WHERE name='Странное копьё'")[0]["id"]
ok(data(lid, "loot")["true_img"] == true and data(lid, "loot")["img"] == look, "две картинки из окна добычи")
ok(got(pl, look) == 200 and got(pl, true) == 404 and got(gm, true) == 200, "файл «Настоящей» игроку не отдаётся")
ev = json.loads(q("SELECT data FROM fx_events WHERE kind='loot' ORDER BY id DESC")[0]["data"])
ok(look in ev["item"]["p"]["v"] and true not in json.dumps(ev), "на карте сундука — «Как выглядит»")
ok(put(pl, "loot", lid, img="i:axe") == 403, "вещи в сундуке меняет только Мастер")
pages = [text(pl, f"/campaign/{cid}/party"), json.dumps(pl.get("/live").get_json(), ensure_ascii=False)]
ok(look in pages[0] and not any(true in p for p in pages), "на странице игрока «Настоящей» нет")
ok(true in text(gm, f"/campaign/{cid}/party"), "у Мастера — есть, для окна выбора")
pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "take", "lid": lid, "chid": hero, "qty": "1"})
it = q("SELECT id FROM items WHERE name='Странное копьё'")[0]["id"]
ok(data(it)["img"] == look and data(it)["true_img"] == true, "картинки едут из сундука в сумку")
ok("true_" not in text(pl, f"/campaign/{cid}/party") + text(pl, f"/character/{hero}"), "на страницах игрока нет и пустого поля «Настоящая»")
ok(true not in text(pl, f"/campaign/{cid}/party") and true not in text(pl, f"/character/{hero}") and got(pl, true) == 404, "и в сумке тайна цела")
ok(put(pl, "item", it, true_img="") == 403, "и вслепую её не стереть")
gm.post(f"/item/{it}/reveal", data={"csrf_token": gm.t})
ok(data(it)["img"] == true and "true_img" not in data(it) and got(pl, true) == 200 and true in text(pl, f"/campaign/{cid}/party"), "опознали — игрок видит настоящую")
c2 = item("Флакон", unid=True, true_name="Яд", img="i:vial")
gm.post(f"/item/{c2}/reveal", data={"csrf_token": gm.t})
ok(data(c2)["img"] == "i:vial", "без «Настоящей» прежняя картинка остаётся")

# ---------- фото из справочника: у обычной вещи — да, у неопознанной — нет ----------
with gm.post("/media/upload", data={"csrf_token": gm.t, "target": "ref:equipment:longsword", "file": (png(), "s.png")}, headers=F, content_type="multipart/form-data") as r:
    ok(r.get_json()["ok"], "фото меча в справочнике")
photo = q("SELECT base FROM media")[0]["base"]
s1, s2 = item("Длинный меч", srd="longsword"), item("Странный меч", srd="", unid=True, true_srd="longsword", true_name="Длинный меч")
with A.app.test_request_context():
    A.g.user = None
    ok(photo in A.item_pic(data(s1))["s"], "у вещи из справочника — его фото")
    ok(A.item_pic(data(s2)) is None, "у неопознанной фото справочника не показывается: выдало бы, что это")
    ok(A.item_pic({"srd": "longsword", "img": "i:sword"})["i"].endswith("#it-sword"), "своя картинка важнее")
    ok(A.item_pic({"img": "p0000000000"}) is None, "картинки из чужого файла здесь нет — прежний значок")
x("UPDATE media SET visible=0")
with A.app.test_request_context():
    ok(A.item_pic(data(s1)) is None, "скрытое фото справочника не показывается")

# ---------- делёж и лавка ----------
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "row": "1", "r1_name": "Рубин", "r1_kind": "treasure", "r1_img": "i:gem"})
ruby = q("SELECT id FROM loot WHERE name='Рубин'")[0]["id"]
pl.post(f"/campaign/{cid}/loot/deal", data={"csrf_token": pl.t, "payload": json.dumps({"action": "start"})})
with A.app.test_request_context():
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    ok(A.deal_payload(cid)["pics"][ruby]["i"].endswith("#it-gem"), "в ведомости дележа — картинка находки")
sid = x("INSERT INTO shops (campaign_id, title, status, tv, opened_at, created_at) VALUES (?, 'Лавка', 'open', 1, ?, ?)", (cid, A.now(), A.now()))
hidden = up(gm)[1]["v"]
gm.post(f"/shop/{sid}/edit", data={"csrf_token": gm.t, "action": "add", "name": "Клинок зари", "shown": "Тусклый клинок", "price": "5 зм", "kind": "weapon", "img": "i:dagger", "true_img": hidden}, headers=F)
good = q("SELECT id, data FROM shop_goods")[0]
ok(json.loads(good["data"])["img"] == "i:dagger" and json.loads(good["data"])["true_img"] == hidden, "товар с двумя картинками")
seen = text(pl, f"/shop/{sid}?hero={hero}")
ok("#it-dagger" in seen and hidden not in seen and got(pl, hidden) == 404, "игрок в лавке видит только внешнюю")
with A.app.test_request_context():
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    A.g.tv_view = True
    tv = json.dumps(A.shop_tv(cid), ensure_ascii=False)
ok("#it-dagger" in tv and hidden not in tv and "Клинок зари" not in tv, "витрина на телевизоре — тоже")
ok(put(gm, "good", good["id"], img="i:sword") == 200 and data(good["id"], "shop_goods")["img"] == "i:sword", "Мастер меняет картинку товара на прилавке")
ok(put(pl, "good", good["id"], img="i:axe") == 403, "игрок — нет")

# ---------- телевизор получает файл видимой картинки, но не тайной ----------
tvc = client("tv-screen")
x("UPDATE users SET role='spectator' WHERE username='tv-screen'")
ok(got(tvc, true) == 200 and got(tvc, hidden) == 404, "экран видит только то, что видят игроки")
with tvc.post("/item-pic", data={"csrf_token": tvc.t}, headers=F) as r:
    ok(r.status_code == 403, "и ничего не загружает")
print("ALL OK")
