"""Ритуал сбора, пол участника: база имён, подстановка пола по имени, выбор Мастера, «готов» и «готова» на телевизоре."""
import json
import pathlib
import re
import subprocess
from common import A, client, ok, q, tok, x
from turntables import accounts, people_names as P

# --- база имён
words = {"m": P.MALE, "f": P.FEMALE}
ok(len({P.fold(n) for names in words.values() for n in names}) > 15000, "в базе больше 15000 имён")
ok(all(accounts.FORM.fullmatch(n) for names in words.values() for n in names), "любое имя из базы сайт примет")
ok(all(len(names) == len({P.fold(n) for n in names}) for names in words.values()), "внутри списка имена не повторяются")
for name, sex in {"Катя": "f", "Дима": "m", "Никита": "m", "Любовь": "f", "АРТЕМ": "m", "алёна": "f", "Саша": "m", "Женя": "m",
                  "Катя Б.": "f", "Илья-2": "m", "Anna": "f", "Sasha": "m", "Тенебра": "f", "Зург": "m",
                  "Гульназ": "f", "Gulnaz": "f", "Мстислав": "m", "Mstislav": "m", "Charlotte": "f", "Шарлотта": "f", "Юлька": "f",
                  "Ян": "m", "Ия": "f", "Эд": "m", "Ed": "m", "Jo": "f", "ая": "f"}.items():
    ok(P.gender(name) == sex, f"{name} — {sex}")
ok((P.known("Саша"), P.known("Катя"), P.known("Зург")) == ("mf", "f", ""), "имя для обоих полов и незнакомое имя различаются")

# браузер определяет пол так же, как сервер
static = pathlib.Path(__file__).resolve().parent.parent / "static"
probe = words["m"] + words["f"] + ["Катя Б.", "Илья-2", "АРТЕМ", "Тенебра", "Зург", "Luna2", "ночной_кот", "  Нина "]
js = ("const fs=require('fs'),names=JSON.parse(fs.readFileSync(0,'utf8'));globalThis.window={addEventListener(){}};globalThis.document={addEventListener(){}};"
      "for(const f of process.argv.slice(1))(0,eval)(fs.readFileSync(f,'utf8'));"
      "console.log(JSON.stringify({sex:names.map(window.RitualNames.gender).join(''),hints:window.SUGGEST_LISTS['ritual-names']().names}))")
out = subprocess.run(["node", "-e", js, str(static / "people-names.js"), str(static / "ritual-names.js")], input=json.dumps(probe).encode(), capture_output=True, check=True)
out = json.loads(out.stdout)
ok(out["sex"] == "".join(map(P.gender, probe)), "ritual-names.js и people_names.py дают один ответ")
hints = [(P.fold(h["v"]), h["note"]) for h in out["hints"]]
ok(len(hints) == len(set(hints)) == len({P.fold(n) for names in words.values() for n in names}), "каждое имя — в подсказках, и по одному разу")
ok(all(note == {"m": "м", "f": "ж", "mf": "м · ж"}[P.known(name)] for name, note in hints), "пометка в подсказке — пол имени")

# --- сбор
gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def genders():
    return [r["gender"] for r in q("SELECT s.gender FROM ritual_seat s JOIN ritual_run r ON r.id=s.rid WHERE r.phase!='done' ORDER BY s.uid")]


page = gm.get("/admin/ritual").text
ok(page.count('<input name="names"') == 8 and 'data-suggest="names"' in page and "people-names.js?v=" in page, "восемь строк с подсказками из базы")
r = manage("prepare", cid=cid, names=["Саша", "", "Женя", "Нина"], gender0="f", gender1="m", gender2="m", gender3="f")
ok(r.status_code == 400 and "Сейчас имён: 3" in r.text, "пустые строки не считаются")
ok(re.search(r'name="gender0" value="f"[^>]*checked', r.text), "после ошибки выбранный пол остаётся")
ok(manage("prepare", cid=cid, names=["Саша", "", "Женя", "Нина", "Никита"], gender0="f", gender1="m", gender2="m", gender3="f").status_code == 302, "сбор подготовлен")
ok(genders() == ["f", "m", "f", "m"], "пол — выбранный Мастером в своей строке, а без выбора — по имени")
rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
ids = [s["uid"] for s in q("SELECT uid FROM ritual_seat WHERE rid=? ORDER BY uid", (rid,))]
tickets = re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S)
ok(manage("start", rid=rid, **{f"name{ids[1]}": "Женя", f"gender{ids[1]}": "f", f"name{ids[3]}": "Вера"}).status_code == 302, "сбор начат")
ok(genders() == ["f", "f", "f", "f"], "перед началом пол меняется вместе с именем и отдельно от него")
manage("rename", rid=rid, uid=ids[3], name="Тимур", hint="")
ok(genders()[3] == "m", "новое имя места приносит свой пол")
manage("rename", rid=rid, uid=ids[0], name="Валя", hint="")
ok(genders()[0] == "f", "имя, подходящее обоим, выбор не сбрасывает")

state = {p["id"]: p for p in gm.get("/ritual/state").json["players"]}
ok(state[str(ids[0])]["gender"] == "f" and state[str(ids[3])]["gender"] == "m", "Мастер видит пол всех мест")
players = []
for alias, password in tickets:
    c = A.app.test_client()
    if len(players) == 1:
        seen = {p["id"]: p["gender"] for p in players[0].get("/ritual/state").json["players"]}
        ok(seen[str(ids[0])] == "f" and seen[str(ids[1])] == "", "пол того, кто ещё не вошёл, остальным не виден — как и имя")
    page = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=password), follow_redirects=True).text
    c.t = tok(page)
    players.append(c)
x("UPDATE ritual_run SET finale=0")
gm.get("/ritual/state")
for c, name in zip(players, ("Валя", "Борис", "Ночной_Кот", "Тимур")):
    ok(c.post("/ritual", data=dict(action="learn", csrf_token=c.t, name=name)).status_code == 302, f"{name} подтвердил имя")
ok(genders() == ["f", "m", "f", "m"], "игрок сменил имя: знакомое меняет пол, прозвище оставляет прежний")
ok(manage("gender", rid=rid, uid=ids[2], gender="m").status_code == 302 and genders()[2] == "m", "Мастер меняет пол и во время обучения")
ok(manage("gender", rid=rid, uid=ids[2], gender="x").status_code == 400 and genders()[2] == "m", "другие значения не принимаются")
x("UPDATE ritual_seat SET gender='' WHERE uid=?", (ids[0],))
ok({p["id"]: p["gender"] for p in gm.get("/ritual/state").json["players"]}[str(ids[0])] == "m", "место без выбранного пола — по имени")
print("ALL OK")
