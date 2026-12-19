"""Граф статей вики, как «Граф» в Obsidian: точки — статьи, линии — ссылки [[…]] между ними.

Сервер отдаёт только данные (/wiki-graph.json): статьи, разделы с цветом и пары связанных статей.
Раскладку считает и рисует static/wiki-graph.js на холсте; готовую раскладку браузер помнит, пока граф тот же.
Данные считаются один раз, пока статьи не менялись, и отдаются с ETag: повторная загрузка — пустой ответ 304.
Игрок видит только открытые статьи и только связи из открытого текста (не из %%тайного%% и > [!secret])."""
import hashlib
import json
import threading

from flask import Response, request

A = None
_CACHE = {}
_LOCK = threading.Lock()


def stamp(admin):
    where = "" if admin else " WHERE is_secret = 0"
    return tuple(A.get_db().execute(f"SELECT COUNT(*), MAX(updated_at), MAX(id), SUM(is_secret) FROM articles{where}").fetchone())


def build(admin):
    """{"n": [[название, раздел]], "c": [[раздел, цвет]], "e": [i, j, i, j, …], "v": версия}."""
    rows = A.get_db().execute("SELECT id, title, title_key, category, content, kind FROM articles"
                              + ("" if admin else " WHERE is_secret = 0") + " ORDER BY id").fetchall()
    idx = {r["title_key"]: i for i, r in enumerate(rows)}
    for i, r in enumerate(rows):                            # [[Псевдоним]] ведёт на статью, как в Obsidian
        if not r["kind"]:
            for name in A.article_aliases(r["content"]):
                idx.setdefault(A.key_of(name), i)
    cats, cat_i, nodes, edges = [], {}, [], set()
    for i, r in enumerate(rows):
        top = (r["category"] or "").split(A.CATEGORY_SEP, 1)[0].strip()
        if top not in cat_i:
            cat_i[top] = len(cats)
            cats.append([top or "Без раздела", A.wiki_tone(top)[1]])
        nodes.append([r["title"], cat_i[top]])
        mod = A.special(r["kind"])
        if mod:
            text = mod.links_of(r["content"]) if admin or not mod.secrets_of(r["content"]) else ""
        else:
            text = r["content"] if admin else A.player_text(r["content"] or "")
        for k in A.extract_link_keys(text or ""):
            j = idx.get(k)
            if j is not None and j != i:
                edges.add((i, j) if i < j else (j, i))
    flat = [x for e in sorted(edges) for x in e]
    data = {"n": nodes, "c": cats, "e": flat}
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    data["v"] = hashlib.sha1(body.encode()).hexdigest()[:12]
    return data


def data(admin):
    key = stamp(admin)
    with _LOCK:
        hit = _CACHE.get(admin)
        if hit and hit[0] == key:
            return hit[1]
    d = build(admin)
    body = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    with _LOCK:
        _CACHE[admin] = (key, (d, body))
    return d, body


def install(a):
    global A
    A = a

    @a.app.route("/wiki-graph.json")
    @a.login_required
    def wiki_graph():
        admin = a.is_admin() and request.args.get("as") != "player"
        d, body = data(admin)
        resp = Response(body, mimetype="application/json")
        resp.set_etag(d["v"] + ("m" if admin else "p"))
        resp.headers["Cache-Control"] = "private, no-cache"
        return resp.make_conditional(request)

    @a.app.template_global()
    def wiki_graph_size():
        """(статей, связей) для подписи над графом."""
        d = data(a.is_admin() and not a.g.get("as_player"))[0]
        return len(d["n"]), len(d["e"]) // 2

    return wiki_graph
