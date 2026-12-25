"""Полёт, плавание, лазание и копание расы в редакторе (turntables/race_moves.py): своя раса, правка справочной, копия, подраса."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm)
from turntables import dnd_data as D
from turntables import homebrew as HB
from turntables import race_moves as RM
from turntables import speeds as S

gm = seed.gm


def text(r):
    return r.get_data(as_text=True)


def post(url, **form):
    return gm.post(url, data=dict(form, csrf_token=gm.t))


def save(url, v):
    return post(url, data=json.dumps(v, ensure_ascii=False))


# ---------- строка записи читается обратно тем же, что задали в форме ----------
for armor in RM.SAID:
    for hover in (False, True):
        for v in ("50", RM.WALK):
            val = dict(RM.EMPTY, fly=v, armor=armor, hover=hover, burrow="15")
            rec = {"name": "Гарпия (моя)"}
            RM.apply(rec, val)
            assert RM.view(rec) == val, (val, rec)
ok(True, "полёт со всеми доспехами и зависанием: форма → запись → форма")
same = [r["id"] for r in D.RACES for part in [r] + (r.get("subraces") or []) if (lambda c: (RM.apply(c, RM.view(c)), c)[1])(json.loads(json.dumps(part))) != json.loads(json.dumps(part))]
ok(not same, f"справочные расы, открытые и сохранённые без правок, не меняются {same}")
errs = []
ok(RM.clean({"fly": "50 фт.", "swim": "Как ходьба", "climb": "0", "burrow": "быстро"}, errs) == dict(RM.EMPTY, fly="50", swim=RM.WALK) and len(errs) == 1
   and "Копание" in errs[0][1], f"разбор полей и ошибка: {errs}")
AB = {"str": 10, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 10}


def speeds(race, sub="", **kw):
    c = D.compute(dict({"race": race, "subrace": sub, "class": "fighter", "level": 1, "abilities_base": AB}, **kw))
    p = S.of_hero(c)
    return {m["k"]: m["ft"] for m in S.owned(S.reckon(p)["modes"])}, S.reckon(S.of_hero(c, "medium"))["modes"]


# ---------- своя раса ----------
v = dict(HB.view("race", HB.new_record("race")), name="Гарпия", desc="Крылатая", speed=25, move=dict(RM.EMPTY, fly="50", armor="medium", climb=RM.WALK))
r = save("/ref/races/new", v)
rid = r.headers["Location"].rsplit("/", 1)[-1].split("?")[0]
ok(r.status_code == 302 and speeds(rid)[0] == {"walk": 25, "fly": 50, "climb": 25}, f"своя раса летает и лазает: {speeds(rid)[0]}")
ok(next(m for m in speeds(rid)[1] if m["k"] == "fly")["off"], "в среднем доспехе не летит")
ok(HB.view("race", D.RACES_BY_ID[rid])["move"] == v["move"], "форма открывается с теми же скоростями")
page = text(gm.get("/ref/races/" + rid))
ok("летая 50 фт." in page, "на странице расы — «летая 50 фт.»")
r = save("/ref/races/new", dict(v, name="Другая", move=dict(RM.EMPTY, swim="много")))
ok(r.status_code != 302 and "Плавание — число футов" in text(r), "ошибка — у поля")
sub = dict(HB._sub_view({"id": "sea", "name": "Морская"}, None), move=dict(RM.EMPTY, swim="40"))
save(f"/ref/races/{rid}/edit", dict(HB.view("race", D.RACES_BY_ID[rid]), subraces=[sub]))
ok(speeds(rid, "sea")[0] == {"walk": 25, "fly": 50, "climb": 25, "swim": 40}, f"подраса добавляет своё: {speeds(rid, 'sea')[0]}")

# ---------- справочная раса и копия ----------
base = HB.view("race", D.RACES_BY_ID["triton"])
ok(base["move"]["swim"] == "30", "тритон: плавание видно в форме")
save("/ref/races/triton/edit", dict(base, move=dict(base["move"], burrow="10")))
ok(speeds("triton")[0] == {"walk": 30, "swim": 30, "burrow": 10} and "дышит под водой" in json.dumps(D.RACES_BY_ID["triton"]["fx"], ensure_ascii=False).lower(),
   "добавили копание — строка про плавание и дыхание осталась")
save("/ref/races/triton/edit", dict(base, move=dict(base["move"], swim="")))
ok("swim" not in speeds("triton")[0], "плавание убрали")
post("/ref/races/triton/reset")
ok(speeds("triton")[0]["swim"] == 30, "вернули как в справочнике")
old = HB.merge("race", HB.BASE["race"]["genasi"], {"subraces": [{k: x for k, x in s.items() if k != "move"} for s in HB.view("race", HB.BASE["race"]["genasi"])["subraces"]]}, "genasi")
ok(any(RM.view(s)["swim"] == "30" for s in old["subraces"]), "правка, сохранённая до этих полей, скорости не теряет")
print("ALL OK")
