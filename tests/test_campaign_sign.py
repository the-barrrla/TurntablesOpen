"""Знак кампании на сайте (turntables/campaign_sign.py): выбор при создании и в настройках кампании, окно у «Отряда»,
связь с ритуалом сбора, знак у заголовка «Отряда» и в списке кампаний, на телевизоре, в летописи и в шапке сайта;
пока знака нет — заглушка."""
import json
import pathlib
import subprocess

from common import A, client, ok, q, x

ROOT = pathlib.Path(__file__).resolve().parent.parent
gm = client("master", admin=True)
pl = client("player")
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = q("SELECT id FROM users WHERE username='player'")[0]["id"]
x("INSERT OR IGNORE INTO campaign_members (campaign_id, user_id) VALUES (?, ?)", (cid, uid))


def sign_of(c):
    return q("SELECT sign FROM campaigns WHERE id=?", (c,))[0]["sign"]


TREE = 'class="camp-sign"'


def crest(page):
    """Круг у заголовка «Отряда»: кнопка у Мастера, картинка у игрока."""
    part = page.split('class="party-crest', 1)[1]
    return part[:min(i for i in (part.find("</button>"), part.find("</span>")) if i >= 0)]


lib = json.loads((ROOT / "turntables" / "sign_marks.json").read_text(encoding="utf-8"))

# --- готовые знаки: файл для сервера совпадает с библиотекой static/ritual-signs.js ---
r = subprocess.run(["node", str(ROOT / "tools" / "sign_marks.cjs"), "--print"], capture_output=True, text=True, encoding="utf-8")
ok(r.returncode == 0 and json.loads(r.stdout) == lib,
   "turntables/sign_marks.json отстал от библиотеки знаков: запустите node tools/sign_marks.cjs\n" + r.stderr[-2000:])
ok(len(lib) >= 33 and lib["fork"]["name"] == "Овен" and len(lib["tree"]["dots"]) == 4, "в файле все знаки библиотеки с четырьмя звёздами")

# --- пока знака нет: заглушка везде ---
ok(sign_of(cid) == "", "у новой кампании знака нет")
party = gm.get(f"/campaign/{cid}/party").text
ok(TREE not in crest(party) and "#u-shield" in crest(party), "у «Отряда» щит-заглушка")
ok('data-dialog="sign-dialog"' in party and 'id="sign-dialog"' in party and "ritual-sign-picker.js" in party and "data-lazy" in party,
   "Мастер открывает окно знака нажатием на круг; плитки строятся, только когда окно открыто")
pparty = pl.get(f"/campaign/{cid}/party").text
ok('id="sign-dialog"' not in pparty and "ritual-sign-picker.js" not in pparty and '<span class="party-crest">' in pparty,
   "у игрока круг — просто картинка, без окна и скриптов выбора")
ok("#u-combat" in gm.get("/tv").text.split('class="tv-crest', 1)[1][:300], "на телевизоре мечи")

# --- окно у «Отряда»: нажатая плитка — знак кампании ---
ok(gm.post(f"/campaign/{cid}/sign", data={"csrf_token": gm.t, "sign": "tree"}).status_code == 302 and sign_of(cid) == "tree", "знак выбран")
ok(pl.post(f"/campaign/{cid}/sign", data={"csrf_token": pl.t, "sign": "moon"}).status_code in (302, 403) and sign_of(cid) == "tree",
   "игрок знак не меняет")
for bad in ("nope", "<b>x</b>", "u77", " / "):
    gm.post(f"/campaign/{cid}/sign", data={"csrf_token": gm.t, "sign": bad})
    ok(sign_of(cid) == "tree", f"незнакомый знак не сохраняется: {bad}")

ok(gm.post(f"/campaign/{cid}/sign", data={"csrf_token": gm.t, "sign": ""}).status_code == 302 and sign_of(cid) == "", "«Без знака» возвращает заглушку")
gm.post(f"/campaign/{cid}/sign", data={"csrf_token": gm.t, "sign": "tree"})
party = gm.get(f"/campaign/{cid}/party").text
ok(TREE in crest(party) and "M0 220L0 91.2" in crest(party) and "#u-shield" not in crest(party), "у заголовка «Отряда» — знак кампании")
ok('class="camp-sign"' in party.split('class="brand"', 1)[1][:2500], "и в шапке сайта")
tv = gm.get("/tv").text
ok(tv.count(TREE) >= 2 and "#u-combat" not in tv.split('id="tv-start"', 1)[1][:600], "на телевизоре: экран «Начать показ» и заставка ожидания")
ok(TREE in crest(pl.get(f"/campaign/{cid}/party").text), "игрок тоже видит знак")
# шапка на других страницах: знак кампании, куда ведёт «Отряд»; /character/<id> — не номер кампании
ok(TREE in gm.get("/").text.split('class="brand"', 1)[1][:2500], "в шапке главной — знак текущей кампании")
login = A.app.test_client().get("/login").text
ok(TREE not in login, "до входа знака нет")

# список кампаний: у каждой свой знак, у кампании без знака — бледный щит
other = x("INSERT INTO campaigns (number, name, status, created_at) VALUES (7, 'Соль', 'finished', ?)", (A.now(),))
listing = gm.get(f"/campaign/{cid}/party").text.split('class="dropdown camp-list"', 1)[1].split("</div>", 1)[0]
ok(listing.count('class="camp-mark"') == 1 and 'class="camp-mark is-blank"' in listing, "в списке кампаний знаки и заглушка")

# --- летопись: знак на обложке и печати приходит со сценой ---
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
ev = q("SELECT data FROM fx_events WHERE kind='session-start' ORDER BY id DESC LIMIT 1")
ok(ev and json.loads(ev[0]["data"]).get("sign", {}).get("paths") == lib["tree"]["paths"], "сцена начала сессии получает знак")
fx = (ROOT / "static" / "fx-moments.js").read_text(encoding="utf-8")
ok("crestHTML(sign)" in fx and "sealHTML(d.sign)" in fx, "обложка и печать рисуют знак")

# --- настройки кампании: раздел «Знак кампании», можно не выбирать ---
page = gm.get("/campaign/new").text
ok('id="sign-rules"' in page and 'name="sign_form"' in page and "data-blank" in page and 'name="sign" value=""' in page,
   "при создании кампании предлагается выбрать знак")
gm.post("/campaign/new", data={"csrf_token": gm.t, "name": "Сады", "number": "8", "status": "finished", "sign_form": "1", "sign": "moon"})
ok(q("SELECT sign FROM campaigns WHERE name='Сады'")[0]["sign"] == "moon", "знак сохранён при создании")
gm.post("/campaign/new", data={"csrf_token": gm.t, "name": "Пусто", "number": "9", "status": "finished", "sign_form": "1", "sign": ""})
ok(q("SELECT sign FROM campaigns WHERE name='Пусто'")[0]["sign"] == "", "без выбора — без знака")
edit = gm.get(f"/campaign/{cid}/edit").text
ok('name="sign" value="tree"' in edit, "в настройках виден нынешний знак")

# --- ритуал сбора: знак сбора и знак кампании — один ---
def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


ritual = gm.get("/admin/ritual").text
ok(f'data-sign="tree"' in ritual and 'name="sign" value="tree"' in ritual, "подготовка сбора начинается со знака кампании")
manage("prepare", cid=cid, names="Федя\nТоня\nЗоя\nНина", sign="anchor")
rid = q("SELECT id FROM ritual_run WHERE phase!='done'")[0]["id"]
ok(sign_of(cid) == "anchor", "знак, выбранный для сбора, стал знаком кампании")
manage("sign", rid=rid, sign="key")
ok(sign_of(cid) == "key", "и меняется вместе со знаком сбора")
gm.post(f"/campaign/{cid}/sign", data={"csrf_token": gm.t, "sign": "sun"})
ok(q("SELECT sign FROM ritual_run WHERE id=?", (rid,))[0]["sign"] == "sun", "подготовленный сбор берёт новый знак кампании")
manage("cancel", rid=rid)
manage("prepare", cid=cid, names="Федя\nТоня\nЗоя\nНина", sign="eye", rehearsal="on")
ok(sign_of(cid) == "sun", "репетиция знак кампании не меняет")
rid = q("SELECT id FROM ritual_run WHERE phase!='done'")[0]["id"]
manage("sign", rid=rid, sign="star")
ok(sign_of(cid) == "sun", "и при смене знака в репетиции тоже")
manage("cancel", rid=rid)

# --- свой знак: рисунок для сайта присылает браузер после сохранения ---
saved = manage("sign_save", name="Герб", strokes=json.dumps(["M0 -200 L0 200", "M-150 0 C-150 120 150 120 150 0"])).json
mark = {"paths": ["M0 -220L0 220", "M-160 0C-160 130 160 130 160 0"], "dots": [[0, -220, 17], [0, 220, 13], [-160, 0, 13], [160, 0, 13]]}
gm.post(f"/campaign/{cid}/sign", data={"csrf_token": gm.t, "sign": saved["id"]})
ok(sign_of(cid) == saved["id"] and TREE not in crest(gm.get(f"/campaign/{cid}/party").text),
   "пока рисунок своего знака не пришёл — заглушка")
ok('"marked": false' in gm.get("/admin/ritual").text, "страница с библиотекой знает, что рисунка ещё нет, и пришлёт его")
for bad in ("", "[]", '{"paths": ["<svg onload=x>"], "dots": []}', '{"paths": ["M0 0 L1 1"], "dots": [[1, 2]]}',
            '{"paths": ["M0 0 L1 1"], "dots": [["1", 2, 3]]}', json.dumps({"paths": ["M0 0L1 1\"/><script>"], "dots": []})):
    ok(manage("sign_mark", sign=saved["id"], mark=bad).status_code == 400, f"непонятный рисунок не сохраняется: {bad[:30]!r}")
ok(manage("sign_mark", sign="tree", mark=json.dumps(mark)).status_code == 400, "рисунок готового знака не переписать")
ok(manage("sign_mark", sign=saved["id"], mark=json.dumps(mark)).status_code == 200, "рисунок своего знака сохранён")
own = crest(gm.get(f"/campaign/{cid}/party").text)
ok(TREE in own and "M-160 0C-160 130 160 130 160 0" in own, "свой знак у заголовка «Отряда»")
ok(pl.post("/admin/ritual", data=dict(action="sign_mark", csrf_token=pl.t, sign=saved["id"], mark=json.dumps(mark))).status_code == 403,
   "игрок рисунок не присылает")
ok(manage("sign_delete", sign=saved["id"]).status_code == 200 and sign_of(cid) == "", "удалённый свой знак — у кампании снова заглушка")

# --- настройки существующей кампании: новый знак получает и подготовленный сбор ---
name = q("SELECT name FROM campaigns WHERE id=?", (cid,))[0]["name"]
manage("prepare", cid=cid, names="Федя\nТоня\nЗоя\nНина", sign="eye")
rid = q("SELECT id FROM ritual_run WHERE phase!='done'")[0]["id"]
r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": name, "status": "current", "sign_form": "1", "sign": "moon"})
ok(r.status_code == 302 and sign_of(cid) == "moon" and q("SELECT sign FROM ritual_run WHERE id=?", (rid,))[0]["sign"] == "moon",
   "знак из настроек кампании переходит и в подготовленный сбор")
gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": name, "status": "current"})
ok(sign_of(cid) == "moon", "форма без раздела знака знак не трогает")
manage("cancel", rid=rid)

# --- прежние сборы: знак последнего настоящего сбора становится знаком кампании при обновлении ---
import sqlite3  # noqa: E402
from turntables import campaign_sign  # noqa: E402
db = sqlite3.connect(":memory:")
db.executescript("CREATE TABLE campaigns(id INTEGER PRIMARY KEY);"
                 "CREATE TABLE ritual_run(id INTEGER PRIMARY KEY, cid INTEGER, rehearsal INTEGER DEFAULT 0, sign TEXT DEFAULT '');"
                 "INSERT INTO campaigns VALUES (1), (2), (3);"
                 "INSERT INTO ritual_run(cid, rehearsal, sign) VALUES (1, 0, 'sword'), (1, 0, 'moon'), (1, 1, 'eye'), (1, 0, ''),"
                 " (2, 0, ''), (3, 1, 'key');")
campaign_sign.upgrade(db)
ok([r[0] for r in db.execute("SELECT sign FROM campaigns ORDER BY id")] == ["moon", "", ""],
   "при обновлении: знак последнего настоящего сбора; сборы без знака и репетиции не в счёт")
print("ALL OK")
