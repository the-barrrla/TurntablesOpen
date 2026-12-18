"""Ритуал сбора, знак кампании: Мастер выбирает знак из библиотеки при подготовке, меняет до начала сбора,
телевизор и свитки получают выбранный знак."""
import pathlib
import subprocess

from common import client, ok, q

gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def sign():
    return q("SELECT sign FROM ritual_run WHERE phase!='done'")[0]["sign"]


page = gm.get("/admin/ritual").text
ok('<fieldset class="ritual-signs"' in page and 'name="sign"' in page and "ritual-signs.js" in page, "при подготовке сбора есть выбор знака")
ok(manage("prepare", cid=cid, names="Федя\nТоня\nЗоя\nНина\nРита", sign="sword").status_code == 302, "сбор подготовлен со знаком")
rid = q("SELECT id FROM ritual_run")[0]["id"]
ok(sign() == "sword", "выбранный знак сохранён")
page = gm.get("/admin/ritual").text
ok('name="sign" value="sword"' in page and 'data-count="5"' in page and "data-submit" in page,
   "в черновике знак можно сменить, образец считается на пять участников")
ok(manage("sign", rid=rid, sign="moon").status_code == 302 and sign() == "moon", "знак сменён до начала")
ok(manage("sign", rid=rid, sign="<b>x</b>").status_code == 302 and sign() == "", "непонятное имя знака не сохраняется — останется первый знак")
manage("sign", rid=rid, sign="anchor")
inv = gm.get("/admin/ritual/invites").text
ok('RitualScrolls.fill(document.querySelectorAll(\'.scroll\'), "stars", "anchor")' in inv and "ritual-signs.js" in inv, "свитки рисуют небо выбранного знака")
ok(gm.get("/ritual/state").json["sign"] == "anchor", "знак приходит телевизору вместе с состоянием сбора")
ok(manage("start", rid=rid).status_code == 302, "ритуал начат")
manage("sign", rid=rid, sign="key")
ok(sign() == "anchor", "после начала знак уже не меняется")
page = gm.get("/admin/ritual").text
ok('data-sign-now="anchor"' in page and '<fieldset class="ritual-signs"' not in page, "во время сбора знак только показан")
ok(manage("rewind", rid=rid).status_code == 302 and sign() == "anchor", "при возврате к началу знак остаётся")
ok(manage("sign", rid=rid, sign="key").status_code == 302 and sign() == "key", "и его снова можно сменить")
manage("cancel", rid=rid)
ok(manage("prepare", cid=cid, names="Федя\nТоня\nЗоя\nНина").status_code == 302 and sign() == "", "без выбора знак пустой — сцена возьмёт первый")

# свой знак: Мастер чертит его на странице подготовки, знак хранится на сервере и приходит телевизору и на свитки
import json
rid = q("SELECT id FROM ritual_run WHERE phase!='done'")[0]["id"]
lines = ["M0 -200 L0 200", "M-150 0 C-150 120 150 120 150 0"]
saved = manage("sign_save", name="  Герб   отряда ", strokes=json.dumps(lines))
ok(saved.status_code == 200 and saved.json == {"id": "u1", "name": "Герб отряда", "strokes": lines}, "свой знак сохранён и вернулся странице")
for bad in ("", "[]", '["<svg onload=x>"]', '["M0 0 L1 1; x"]', json.dumps(["M0 0 L1 1"] * 49), '[5]', '{"a":1}'):
    ok(manage("sign_save", name="x", strokes=bad).status_code == 400, f"непонятные линии не сохраняются: {bad[:24]!r}")
ok(len(q("SELECT 1 FROM ritual_sign")) == 1, "в базе только настоящий знак")
ok('"id": "u1"' in gm.get("/admin/ritual").text and "ritual-sign-picker.js" in gm.get("/admin/ritual").text, "страница подготовки знает свои знаки")
# правка: тот же знак с новыми линиями, чужого или удалённого не изменить
lines = lines + ["M0 -200 L80 -120"]
saved = manage("sign_save", sign="u1", name="Герб отряда", strokes=json.dumps(lines))
ok(saved.json == {"id": "u1", "name": "Герб отряда", "strokes": lines} and len(q("SELECT 1 FROM ritual_sign")) == 1, "свой знак изменён на месте")
ok(all(manage("sign_save", sign=s, name="x", strokes=json.dumps(lines)).status_code == 404 for s in ("u9", "sword", "<b>")), "изменить можно только свой знак")
page = gm.get("/admin/ritual").text
ok("ritual-sign-editor.js" in page and "ritual-sign-editor.css" in page and "data-sign-edit" in page and "data-sign-draw" not in page,
   "редактор знаков открывается окном, отдельного поля под списком больше нет")
ok(manage("sign", rid=rid, sign="u1").status_code == 302 and sign() == "u1", "свой знак выбран для сбора")
state = gm.get("/ritual/state").json
ok(state["sign"] == "u1" and state["sign_def"] == saved.json, "телевизор получает линии своего знака")
ok('RitualSigns.add({"id": "u1"' in gm.get("/admin/ritual/invites").text, "свитки тоже")
pl = client("player")
ok(pl.post("/admin/ritual", data=dict(action="sign_save", csrf_token=pl.t, name="x", strokes=json.dumps(lines))).status_code == 403, "игрок знак сохранить не может")
lab = gm.get("/lab/ritual.html").get_data(as_text=True)
ok('"ritual_signs": [{"id": "u1", "name": "Герб отряда"' in lab and '"ritual_admin": "/admin/ritual"' in lab,
   "репетиция в лаборатории знает свои знаки Мастера (их выбор открывается по ссылке «Посмотреть») и сохраняет новые туда же")
ok("ritual-sign-svg.js" in lab and "ritual-sign-svg.js" in page, "файлы SVG принимают обе страницы")
ok("ritual-sign-editor.js" in lab and "ritual-sign-editor.css" in lab and 'id="own-edit"' in lab and 'id="own-link"' not in lab, "знак чертят и прямо в лаборатории")
ok('"ritual_signs"' not in pl.get("/lab/ritual.html").get_data(as_text=True), "игроку знаки Мастера в лаборатории не показываются")
manage("start", rid=rid)
ok(manage("sign_delete", sign="u1").status_code == 409 and sign() == "u1", "знак идущего сбора не удалить")
ok(manage("sign_save", sign="u1", name="x", strokes='["M0 0 L9 9"]').status_code == 409 and gm.get("/ritual/state").json["sign_def"] == saved.json, "и не изменить")
more = manage("sign_save", name="Запасной", strokes='["M0 0 L90 90"]').json["id"]
ok(more == "u2" and manage("sign_delete", sign=more).status_code == 200, "а новый знак во время сбора добавить можно")
manage("rewind", rid=rid)
ok(manage("sign_delete", sign="u1").status_code == 200 and sign() == "" and not q("SELECT 1 FROM ritual_sign"), "в черновике свой знак удаляется, сбор возвращается к первому знаку")
ok(manage("sign_delete", sign="u1").status_code == 404 and manage("sign_delete", sign="sword").status_code == 404, "чего нет — того не удалить")
ok(gm.get("/ritual/state").json["sign_def"] is None, "у знака из библиотеки линии не пересылаются")
ids = [manage("sign_save", name=f"Знак {i}", strokes='["M0 0 L90 90"]').json["id"] for i in range(75)]
ok(len(set(ids)) == 75 and gm.get("/admin/ritual").text.count('"strokes"') == 75, "своих знаков может быть сколько угодно")

# линии своих знаков: фигуры, симметрия, места звёзд — tests/ritual_signs.cjs (Node.js)
r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("ritual_signs.cjs"))], capture_output=True, text=True, encoding="utf-8")
ok(r.returncode == 0 and "ritual_signs.cjs: OK" in r.stdout, "чертёж знака (ritual_signs.cjs):\n" + r.stdout[-2000:] + r.stderr[-3000:])
print("ALL OK")
