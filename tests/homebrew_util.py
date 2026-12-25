"""Общая проверка архетипов homebrew одного класса (turntables/homebrew_archetypes): данные, расчёт 1–20 со всеми вариантами,
повышение 1 → 20 через обработчик, лист, печать, справочник и окно «Действие». Зовут tests/test_homebrew_<класс>.py."""
import re

import test_class_progression as P
from test_class_progression import *  # noqa: F401,F403
from turntables import combat_rules as CR
from turntables import book_rules as B
from turntables import briefs
from turntables import class_options as CO
from turntables import homebrew_archetypes as HA
from turntables import proficiencies as PR
from turntables import subclass_mech as SM
from turntables import subclasses_data as S

ECON = {"action", "bonus", "reaction", "free"}
AB = {"str": 14, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 14}
LV = {"wizard": (2, 6, 10, 14), "cleric": (1, 2, 6, 8, 17), "druid": (2, 6, 10, 14)}


def open_all():
    """Включить в кампании все книги homebrew."""
    x("UPDATE campaigns SET books_off = ? WHERE id = ?", (json.dumps({"hb": sorted(HA.BOOK_NAMES), "v": B.VERSION}), P.cid))


def subs_of(cls):
    return [s for s in S.SUBCLASSES[cls] if s.get("hb")]


def check_data(cls):
    """Тексты, книги, ссылки, ключи счётчиков, известные сайту заклинания и владения."""
    known, spells = {r["name"].lower() for r in PR.catalog()}, {(s.get("en") or "").lower() for s in D.SPELLS}
    names = [s["name"] for s in S.SUBCLASSES[cls]]
    for s in subs_of(cls):
        who = f"{cls}/{s['id']}"
        assert names.count(s["name"]) == 1, f"{who}: имя «{s['name']}» уже занято"
        assert s["src"] in HA.BOOKS and s["url"].startswith("https://dnd.su/class/"), f"{who}: книга и ссылка"
        assert [f[0] for f in s["features"]] == sorted(f[0] for f in s["features"]), f"{who}: умения по уровням"
        assert s["features"][0][0] == D.CLASSES_BY_ID[cls]["subclass_level"], f"{who}: первое умение — на уровне выбора подкласса"
        assert len({f[1] for f in s["features"]}) == len(s["features"]), f"{who}: у умений разные имена"
        for lvl, name, text, meta in s["features"]:
            brief = S.BRIEF[(cls, s["id"], lvl, name)]
            assert 10 <= len(brief) <= 230, f"{who} «{name}»: краткая строка {len(brief)}"
            assert len(text) >= len(brief) * .8 and "_brief" not in meta, f"{who} «{name}»: полный текст"
            for one in CO._fx_list(meta.get("fx")):
                check_words(f"{who} «{name}»", one, known, spells)
            for p in meta.get("picks", []):
                spec = CO.OPTIONS[p["set"]]
                for it in spec.get("items") or []:
                    for one in CO._fx_list(it.get("fx")):
                        check_words(f"{p['set']}/{it['id']}", one, known, spells)
                for en in spec.get("names") or []:
                    assert en.lower() in spells, f"{p['set']}: заклинания {en} на сайте нет"


def check_words(who, one, known, spells):
    for w in one.get("prof") or []:
        assert w.lower() in known or w.startswith(("Один ", "Одни ", "Два ")) or "язык" in w.lower(), f"{who}: владения «{w}» сайт не знает"
    lists = [one.get("cantrips") or []] + [v for k in ("spells", "always", "expanded") for v in (one.get(k) or {}).values() if isinstance(v, (list, tuple))]
    for en in (n for lst in lists for n in lst if isinstance(n, str)):
        assert en.lower() in spells, f"{who}: заклинания {en} на сайте нет"


def choice_sets(sub):
    """Все варианты наборов подкласса: по одному герою на каждый."""
    out = [{}]
    for f in sub["features"]:
        for p in f[3].get("picks", []):
            out += [{p["set"]: [it["id"]]} for it in CO.OPTIONS[p["set"]].get("items") or []]
    return out


def check_calc(cls):
    """Расчёт на каждом уровне; у каждой механики — счётчик, который она тратит, и понятное «как применяется»."""
    n = 0
    for s in subs_of(cls):
        rounds = [(lv, {}) for lv in range(1, 21)] + [(20, c) for c in choice_sets(s)[1:]]
        for lv, choices in rounds:
            calc = D.compute({"race": "human", "level": lv, "abilities_base": AB, "class": cls, "subclass": s["id"], "choices": choices})
            who, fx = f"{cls}/{s['id']} {lv} ур. {choices or ''}", calc.get("fx") or {}
            have = {r[0] for r in D.resource_presets({}, calc)}
            feats = {f[1] for f in s["features"]} | {o["name"] for v in choices for o in CO.OPTIONS[v]["items"]}
            keys = [x_["key"] for kind in ("act", "stance") for x_ in fx.get(kind) or []]
            assert len(keys) == len(set(keys)), f"{who}: повтор ключа {keys}"
            for kind in ("act", "stance", "react", "on_hit", "trigger"):
                for x_ in fx.get(kind) or []:
                    if x_.get("res") and not SM.is_hd(x_["res"]):
                        assert x_["res"] in have, f"{who}: «{x_['name']}» тратит {x_['res']}, а такого счётчика нет: {sorted(have)}"
                    if kind in ("act", "stance"):
                        assert x_.get("econ") in ECON or str(x_.get("with_")).startswith(("spend:", "slay")), f"{who}: «{x_['name']}» — econ {x_.get('econ')}"
                        assert (x_.get("feat") or x_["name"]) in feats or x_.get("src") not in feats, f"{who}: «{x_['name']}» не привязано к умению: {x_.get('feat')}"
                    tm = x_.get("tmark") if isinstance(x_.get("tmark"), dict) else {}
                    for tok in " ".join(str(v or "") for v in (x_.get("rf"), tm.get("rf"))).split():
                        side, _, rest = tok.partition(":")
                        assert side in ("adv", "dis") and rest.split(":")[0] in ("all", "by", "atk", "ab", "sv", "sk"), f"{who}: «{x_['name']}» — сайт не знает пометку {tok}"
                    assert set((x_.get("resist") or "").split("+")) <= set(CR.DTYPE_RU) | {"", "opt", "spell"}, f"{who}: «{x_['name']}» — вид урона {x_['resist']}"
                    n += 1
            SM.public(calc)
    return n


def check_walk(cls):
    for s in subs_of(cls):
        data = P.walk(cls, s["id"])
        calc = D.compute(data)
        assert calc["level"] == 20 and calc["subclass"]["id"] == s["id"], s["id"]
        ch = q("SELECT MAX(id) m FROM characters")[0]["m"]
        x("UPDATE characters SET status = 'active' WHERE id = ?", (ch,)) if "status" in q("SELECT * FROM characters LIMIT 1")[0].keys() else None
        page = P.gm.get(f"/character/{ch}").get_data(as_text=True)
        paper = P.gm.get(f"/character/{ch}/print")
        act = P.gm.get(f"/campaign/{P.cid}/action?actor=pc:{ch}")
        assert paper.status_code == 200 and act.status_code == 200, (s["id"], paper.status_code, act.status_code)
        act, paper = plain(act), plain(paper)
        for f in s["features"]:
            assert f[1] in plain_text(page), f"{s['id']}: на листе нет «{f[1]}»"
            assert f[1] in paper, f"{s['id']}: в печати нет «{f[1]}»"
        for name in SM.public(calc):
            assert name in act, f"{s['id']}: в окне «Действие» нет «{name}»"


def plain_text(html):
    import html as H
    return H.unescape(re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), html))


def plain(resp):
    return plain_text(resp.get_data(as_text=True))


def check_ref(cls):
    page = plain(P.gm.get(f"/ref/classes/{cls}"))
    for s in subs_of(cls):
        assert f'id="sub-{s["id"]}"' in page and s["url"] in page, f"справочник: {s['id']}"
        for f in s["features"]:
            assert f[1] in page and briefs.key_feature("subclasses", f"{cls}/{s['id']}", f[0], f[1]) if hasattr(briefs, "key_feature") else f[1] in page, (s["id"], f[1])


def run(cls):
    total = len(subs_of(cls))
    listed = json.load(open(os.path.join(os.path.dirname(A.__file__), "docs", "reports", "homebrew-archetypes", "sources.json"), encoding="utf-8"))
    want = {(r["anchor"], r["book"]) for r in listed if r["cls"] == cls and r["kind"] == "hb"}
    have = {s["url"].split("#")[1] for s in subs_of(cls)}
    books = {(s["url"].split("#")[1], HA.BOOK_IDS[s["src"]][3:]) for s in subs_of(cls)}
    assert not books - {(a.split("#")[-1], b) for a, b in want}, f"книга не та, что в источнике: {books - {(a.split('#')[-1], b) for a, b in want}}"
    assert {a.split("#")[-1] for a, _ in want} == have, f"не из списка или пропущены: {sorted({a.split('#')[-1] for a, _ in want} ^ have)}"
    ok(True, f"{cls}: все {total} архетипов из списка источника на сайте")
    check_data(cls)
    ok(True, "у каждого — книга, ссылка, краткая строка и полный текст; заклинания и владения сайту знакомы")
    n = check_calc(cls)
    ok(n, f"расчёт на уровнях 1–20 и со всеми вариантами: {n} описаний механики, счётчики на месте")
    open_all()
    check_walk(cls)
    ok(True, "повышение 1 → 20 через обработчик; лист, печать и окно «Действие» показывают умения")
    check_ref(cls)
    ok(True, "справочник: архетипы, умения и ссылка на источник")
    print("ALL OK")
