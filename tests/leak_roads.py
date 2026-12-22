"""Обход всех адресов сайта, которые открываются по GET: тайна Мастера не должна найтись ни на одном.

Дороги не перечисляются руками — новая страница попадёт под проверку сама. Ответы JSON разбираются: русские слова
в сыром тексте закодированы \\uXXXX."""
import json
import re

from common import A, ok

F = {"X-Requested-With": "fetch"}


class Roads:
    def __init__(self, cid, heroes, loose=(), who=()):
        """heroes — номера героев; loose — адреса с особыми значениями; who — [(кто, клиент)], от чьего имени искать."""
        self.cid, self.who = cid, list(who)
        rules = [r for r in A.app.url_map.iter_rules() if "GET" in r.methods and r.rule not in ("/logout",) and "static" not in r.endpoint]
        out = list(loose)
        for r in rules:
            args = sorted(r.arguments)
            if not args:
                out.append(r.rule)
                continue
            for v in {cid, *heroes, 1, 2}:
                vals = {k: (v if type(r._converters.get(k)).__name__ == "IntegerConverter" else {"fmt": "json", "tkey": f"pc:{heroes[0]}", "sec": "all"}.get(k, "1")) for k in args}
                if "cid" in args and len(args) > 1:
                    vals["cid"] = cid
                try:
                    with A.app.test_request_context():
                        out.append(A.url_for(r.endpoint, **vals))
                except Exception:       # адрес требует особых значений — такие есть в loose
                    continue
        self.all = sorted(set(out))
        ok(len(self.all) > 300, f"дорог для обхода: {len(self.all)}")

    @staticmethod
    def text(c, path):
        r = c.get(path, headers=F if path.startswith("/live") else {})
        raw = r.get_data()
        r.close()
        if r.is_json:
            return r.status_code, json.dumps(r.get_json(), ensure_ascii=False)
        if r.mimetype and not re.match(r"text/|application/(json|javascript|xml)", r.mimetype):
            return r.status_code, ""
        body = raw.decode("utf-8", "replace")
        # страницы кладут JSON прямо в разметку: там русские слова тоже бывают закодированы
        return r.status_code, body + re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), body)

    def scan(self, c, *words):
        """→ [(адрес, слово)], где слово нашлось. Ответ с ошибкой сайта (500) — тоже провал."""
        bad = []
        for p in self.all:
            code, body = self.text(c, p)
            assert code != 500, p
            bad += [(p, w) for w in words if w in body]
        return bad

    def nobody(self, stage, *words, who=None):
        for title, c in who or self.who:
            bad = self.scan(c, *words)
            ok(not bad, f"{stage}, {title}: тайны нет ни на одной из {len(self.all)} дорог {bad[:6]}")
