"""FZ-01: номер несуществующей кампании в адресе (?c=) не роняет страницы. Общий шаблон на каждой странице спрашивает
справочник о кампании из адреса; раньше для удалённой кампании это кончалось отказом посреди отрисовки, и страница
«не найдено», собранная на том же шаблоне, падала второй раз — выходил голый ответ 500."""
import html
import re

from common import *  # noqa: F401,F403
import seed

gm, pl, cid = seed.gm, client("pl"), seed.cid
tor = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
A.app.config["PROPAGATE_EXCEPTIONS"] = False          # как на сайте: сбой страницы — это ответ 500, а не исключение в проверке
A.app.config["TESTING"] = False


def page(c, url):
    r = c.get(url)
    return r.status_code, re.sub(r"\s+", " ", html.unescape(r.get_data(as_text=True)))


missing = 999
ok(not q("SELECT 1 FROM campaigns WHERE id = ?", (missing,)), "кампании 999 нет")
for who, c in (("игрок", pl), ("Мастер", gm)):
    for url in ("/?c=999", "/account?c=-1", "/ref?c=999", "/ref/spells?c=999", "/ref/rules?c=999", f"/character/{tor}?c=999", f"/campaign/{cid}/party?c=999",
                "/ref/glossary.json?c=999", "/ref/glossary.json?c=0", "/?c=abc"):
        code, body = page(c, url)
        ok(code == 200, f"{who}: {url} открывается — {code}")
    code, body = page(c, "/no-such-page?c=999")
    ok(code == 404 and "Страница не найдена" in body and "Turntables" in body, f"{who}: «не найдено» с ?c=999 — обычная страница ошибки, а не сбой: {code}")
    code, body = page(c, "/campaign/999/party")
    ok(code == 404 and "Страница не найдена" in body, f"{who}: сама несуществующая кампания — по-прежнему «не найдено»: {code}")

# ---------- существующая кампания из адреса действует как раньше: справочник показывает её запреты
fire = next(s for s in A.dnd_data.SPELLS if s["en"] == "Fireball")
cid2 = x("INSERT INTO campaigns (number, name, status, summary, created_at, spells_off) VALUES (2, 'Вторая', 'current', '', ?, ?)", (A.now(), fire["id"]))
with A.app.test_request_context(f"/ref/spells?c={cid2}"):
    A.session["uid"] = seed.uid["pl"]
    ok(fire["id"] in A.campaign_rules(cid2)["spells_banned"] and fire["id"] not in A.campaign_rules(cid)["spells_banned"], "во второй кампании «Огненный шар» запрещён, в первой — нет")
OFF = "Мастер выключил это заклинание в кампании"
code, there = page(pl, f"/ref/spells/{fire['id']}?c={cid2}")
code2, here = page(pl, f"/ref/spells/{fire['id']}?c={cid}")
code3, lost = page(pl, f"/ref/spells/{fire['id']}?c=999")
ok(code == code2 == code3 == 200, f"карточка заклинания открывается с любым ?c=: {code} {code2} {code3}")
ok(OFF in there and OFF not in here, "?c= существующей кампании показывает её запрет, своей — нет")
ok(OFF not in lost, "?c= несуществующей — как у своей кампании")

# ---------- чужая учебная кампания: тоже своя вместо отказа
sb = x("INSERT INTO campaigns (number, name, status, summary, created_at, sandbox_user) VALUES (3, 'Учебная', 'current', '', ?, ?)", (A.now(), seed.uid["gm"]))
code, body = page(pl, f"/?c={sb}")
ok(code == 200, f"чужая учебная кампания в адресе страницу не роняет: {code}")
code, body = page(pl, f"/campaign/{sb}/party")
ok(code == 404, f"сама чужая учебная кампания игроку не открывается: {code}")
print("ALL OK")
