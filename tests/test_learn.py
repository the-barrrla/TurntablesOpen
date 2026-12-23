"""Обучение: каждая глава игрока и Мастера проходится до конца настоящими формами сайта.
Решения шагов — learn_solver.py; то же самое в настоящем браузере — browser_learn.py. Одна глава: python test_learn.py gm fight."""
import json
import re
import sys
from common import *
import seed
import learn_solver as L
from flask import g
from turntables import learn
from turntables.campaign_sign import mark_of
from turntables.ritual_live import drawn_mark

args = sys.argv[1:]
roles = [args[0] == "gm"] if args and args[0] in ("gm", "pl") else [False, True]
only = [a for a in args if a not in ("gm", "pl")]
SEARCH = ("wiki.search", "ref.find")


def walk(c, uid, ch, hand, solve, visits):
    """Проходит главу. Возвращает список замечаний (пусто — всё хорошо)."""
    def send(url, **data):
        return c.post(url, data={"csrf_token": c.t, **data})

    def state(path):
        return c.get("/tutorial/state", query_string={"path": path}).get_json()

    def acted():
        return json.loads(q("SELECT learn FROM users WHERE id = ?", (uid,))[0]["learn"]).get("acted", [])

    bad = []
    r = send("/tutorial/start", ch=ch["key"])
    if r.status_code != 302:
        return [f"не начинается: {r.status_code}"]
    path = r.headers["Location"]
    if c.get(path, follow_redirects=True).status_code != 200:
        bad.append(f"первая страница {path} не открывается")
    for _ in range(60):
        st = state(path)
        key = st.get("key")
        if not st["on"] or st["kind"] == "outro":
            break
        if st["url"]:
            if c.get(st["url"], follow_redirects=True).status_code != 200:
                bad.append(f"{key}: страница {st['url']} не открывается")
            if not re.search(st["at"], st["url"].split("#")[0]) and st["page"] not in ("refsec", "article"):
                bad.append(f"{key}: сайт не узнаёт страницу шага {st['url']}")
            path = st["url"].split("#")[0]
        before = (key, st["act"])
        if st["act"] and key not in acted():
            if send("/tutorial/step", action="act", key=key, path=path).status_code != 200:
                return bad + [f"{key}: действие за Мастера не сработало"]
            if key in acted():
                continue
        elif key in solve:
            solve[key](hand)
        elif key not in visits:
            send("/tutorial/step", action="next", key=key, path=path)
        if key in visits:
            with A.app.test_request_context():
                g.user = dict(A.get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
                path = "/search?q=щит" if key in SEARCH else A.LEARN_PAGES[visits[key]][0](learn.World(A, hand.cid, {}))
        after = state(path)
        if (after.get("key"), after.get("act")) == before:
            return bad + [f"{key}: сделано, а шаг не засчитан"]
    else:
        bad.append("шаги ходят по кругу")
    st = state(path)
    if st.get("kind") != "outro":
        bad.append(f"глава не дошла до конца: {st.get('key')}")
    return bad


def post_for(c):
    def post(url, **data):
        r = c.post(url, data={"csrf_token": c.t, **data})
        assert r.status_code < 400, (url, r.status_code, data)
        return r
    return post


for gm in roles:
    user = "gm" if gm else "pl"
    c, uid = client(user, admin=gm, create=False), seed.uid[user]
    hand = L.Hand(post_for(c), q, uid)
    solve, visits = L.book(gm)
    who = "Мастер" if gm else "игрок"
    chapters = learn.GM if gm else learn.PLAYER
    keys = {s["key"] for ch in chapters for s in learn.steps_of(ch)}
    ok(not (set(solve) | set(visits)) - keys, f"{who}: в решениях нет лишних шагов {sorted((set(solve) | set(visits)) - keys)}")
    ok(len({ch["key"] for ch in chapters}) == len({ch["camp"] for ch in chapters}) == len({ch["title"] for ch in chapters}) == len(chapters),
       f"{who}: глав {len(chapters)}, у каждой своё название и своя кампания")
    ok(all(drawn_mark(json.dumps(mark_of(None, ch["sign"]))) for ch in chapters), f"{who}: у каждой учебной кампании есть рисунок знака")
    ok(len({ch["sign"] for ch in chapters}) == len(chapters), f"{who}: знаки учебных кампаний не повторяются")
    icons = open(os.path.join(A.app.static_folder, "icons.svg"), encoding="utf-8").read()
    lost = [ch["icon"] for ch in chapters if f'id="{ch["icon"]}"' not in icons]
    ok(not lost, f"{who}: значки глав есть в наборе сайта {lost}")
    for ch in chapters:
        if only and ch["key"] not in only:
            continue
        bad = walk(c, uid, ch, hand, solve, visits)
        ok(not bad, f"{who}: глава «{ch['title']}» проходится до конца" + "".join("\n      " + b for b in bad))
print("ALL OK")
