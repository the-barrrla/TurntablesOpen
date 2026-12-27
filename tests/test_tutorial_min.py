"""Окошко обучения помнит «свёрнуто» между страницами (F-020). Само поведение проверяется в браузере —
tests/browser_tutorial_min.py; здесь — то, на что опирается скрипт: сервер называет учебную кампанию и начало обучения,
страница настоящей кампании называет свою, а скрипт хранит выбор и читает его при первом показе."""
import re

from common import *
import seed
from turntables import learn

pl = client("pl", create=False)
x("UPDATE users SET tutorial_seen = 1")
r = pl.post("/tutorial/start", data={"csrf_token": pl.t, "ch": learn.PLAYER[0]["key"]})
ok(r.status_code in (200, 302), f"глава начата: {r.status_code}")
st = pl.get("/tutorial/state", query_string={"path": "/learn"}).get_json()
ok(st["on"] and st["cid"] and st["cid"] != seed.cid and st["started"], f"состояние называет учебную кампанию и начало обучения: {st.get('cid')}, {st.get('started')}")
page = pl.get(f"/campaign/{seed.cid}/party").get_data(as_text=True)
ok(re.search(r"window\.LIVE = \{[^\n]*\bcid: %d\b" % seed.cid, page) and "tutorial.js" in page, "страница настоящей кампании называет свою кампанию, окошко обучения на ней есть")
js = open(os.path.join(os.path.dirname(os.path.abspath(A.__file__)), "static", "tutorial.js"), encoding="utf-8").read()
ok("localStorage.setItem(minKey()" in js and "'tut-min:' + st.started" in js, "скрипт запоминает «свёрнуто» на время этого обучения")
ok("if (first) card.classList.toggle('min', minWanted());" in js, "и вспоминает выбор, когда окошко появляется на новой странице")
ok("+LIVE.cid !== +st.cid" in js and "v === null ? away()" in js, "в чужой кампании без выбора игрока окошко свёрнуто")
ok("card.classList.toggle('min'); place(true)" not in js, "свернуть и развернуть можно только с запоминанием")
print("ALL OK")
