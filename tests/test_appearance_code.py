"""Код оформления (решение Мастера 21.12.2026): строка TT1-… повторяет вид на другом аккаунте.

Кодирование и разбор — tests/appearance_code.cjs (Node.js) на настоящих списках страницы; здесь — страница и сохранение.
Предпросмотр, «Применить» и «Вернуть как было» в браузере — tests/browser_appearance_code.py."""
import json
import pathlib
import re
import subprocess

from common import A, client, ok

a, b = client("code-anna"), client("code-boris")
page = a.get("/appearance").get_data(as_text=True)
lists = json.loads(re.search(r'<script type="application/json" id="ap-code-lists">(.*?)</script>', page, re.S)[1])
ok([s["id"] for s in lists["styles"]] == [s["id"] for s in A.STYLES] and len(lists["families"]) == len(A.fonts_mod.FAMILIES),
   "на странице — списки всех стилей и шрифтов для разбора кода")
ok(all(b.get(s[k]).status_code == 200 for s in lists["styles"][:3] for k in ("css", "fonts_css")), "файлы стилей для предпросмотра отдаются")
section = page.split('id="ap-code"', 1)[1].split("</section>", 1)[0]
ok("code-anna" not in section and "Имени, героев и кампании в нём нет" in section and "Живой фон" in section, "рядом сказано, чего в коде нет; имени в нём нет")
ok("ap-code" not in a.get("/lab/themes.html").get_data(as_text=True), "в лаборатории раздела нет")
guest = A.app.test_client().get("/appearance").get_data(as_text=True)
ok("data-code-mine" in guest and "data-code-apply" in guest, "код есть и у гостя")

r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("appearance_code.cjs"))], input=json.dumps(lists),
                   capture_output=True, text=True, encoding="utf-8")
ok(r.returncode == 0, "код туда и обратно, обрезанный, испорченный и чужой (appearance_code.cjs):\n" + r.stderr[-3000:])
out = json.loads(r.stdout)
ok(out["n"] > 1000, f"проверено сочетаний: {out['n']}")


def look(c):
    html = c.get("/appearance").get_data(as_text=True)
    return re.search(r"<html[^>]*>", html)[0], re.search(r'<style id="ui-font-roles">(.*?)</style>', html)[1]


def save(c, v):
    d = {"csrf_token": c.t, "style": v["style"], "theme": "custom" if v["colors"] else v["theme"], "font": v["font"], "scale": v["scale"],
         "font_roles": json.dumps(v["roles"])}
    if v["colors"]:
        d["custom_theme"] = json.dumps({"base": v["theme"], **v["colors"]})
    assert c.post("/appearance", data=d).status_code == 204


for s in out["samples"]:
    v = s["view"]
    # Анна настраивает по одному, как на странице; Борис применяет код одним запросом поверх прежних своих шрифтов
    a.post("/appearance", data={"csrf_token": a.t, "style": v["style"]})
    a.post("/appearance", data={"csrf_token": a.t, "font": v["font"]})
    a.post("/appearance", data={"csrf_token": a.t, "font_roles": json.dumps(v["roles"])})
    a.post("/appearance", data={"csrf_token": a.t, "scale": v["scale"]})
    a.post("/appearance", data={"csrf_token": a.t, "theme": "custom" if v["colors"] else v["theme"],
                                **({"custom_theme": json.dumps({"base": v["theme"], **v["colors"]})} if v["colors"] else {})})
    b.post("/appearance", data={"csrf_token": b.t, "style": v["style"]})
    b.post("/appearance", data={"csrf_token": b.t, "font_roles": json.dumps({"head": "caveat", "num": "ptmono"})})
    save(b, v)
    assert look(a) == look(b), (s["code"], look(a), look(b))
    assert f'data-style="{v["style"]}"' in look(b)[0] and f'data-scale="{v["scale"]}"' in look(b)[0]
ok(True, "вид второго аккаунта совпадает с первым: стиль, тема, своя палитра, набор, шрифты ролей, размер")
print("ALL OK")
