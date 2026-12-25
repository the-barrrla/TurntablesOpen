"""Ритуал сбора, заставка и комната ожидания: Мастер выбирает их отдельно при подготовке и меняет до начала сбора;
телевизор, свитки и планшеты получают выбор; каждая сцена из списка сервера есть на диске и подключена."""
import importlib.util
import os

from common import A, client, ok, q
from turntables import ritual_live as R

gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]
static = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
lab = open(os.path.join(os.path.dirname(static), "animation-lab", "ritual.html"), encoding="utf-8").read()
scrolls = open(os.path.join(static, "ritual-scrolls.js"), encoding="utf-8").read()


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def chosen():
    row = q("SELECT intro,room FROM ritual_run WHERE phase!='done'")[0]
    return row["intro"], row["room"]


intros, rooms = list(R.INTROS), list(R.ROOMS)
ok(intros[0] == "stars" and rooms[0] == "banners", "первыми идут созвездие и знамёна — они встроены в сцену")
ok(all(k in R.SCENE_ICONS for k in intros + rooms), "у каждой заставки и комнаты есть значок для плитки")
ok(set(R.READY_TEXT) == set(rooms), "у каждой комнаты свои слова для того, кто уже готов")
ok(all(len(R.THEMED_PHRASES.get(k, ())) == len(R.STAR_PHRASES) for k in intros[1:]), "у каждой новой заставки свои фразы вместо «звёздных»")
ok("stars" not in R.THEMED_PHRASES, "у созвездия фразы прежние")
for key in intros[1:]:
    name = f"ritual-intro-{key}.js"
    text = open(os.path.join(static, name), encoding="utf-8").read() if os.path.isfile(os.path.join(static, name)) else ""
    painted = f"P.intro('{key}'" in text      # заставка из рисунков SceneKit регистрируется через общую часть
    ok(painted or f"registerIntro('{key}'" in text, f"{name}: заставка есть и называет себя так же, как сервер")
    ok(f"../static/{name}" in lab, f"{name}: подключена в лаборатории")
    ok(f"scrolls.{key} = " in scrolls, f"у заставки «{R.INTROS[key][0]}» свой рисунок на свитке")
# касание на планшете игрока: у каждой заставки свой предмет; в лаборатории его можно потрогать на планшете рядом с телевизором
tablet = open(os.path.join(os.path.dirname(static), "animation-lab", "ritual-tablet.html"), encoding="utf-8").read()
for key in intros[1:]:
    name = f"ritual-touch-{key}.js"
    text = open(os.path.join(static, name), encoding="utf-8").read() if os.path.isfile(os.path.join(static, name)) else ""
    ok(f".{key} = function" in text, f"{name}: предмет касания есть и называет себя так же, как сервер")
    ok(f"../static/{name}" in tablet, f"{name}: подключён к планшету в лаборатории")
ok(tablet.index("ritual-tablet.js") < tablet.index("../static/ritual-touch.js") and 'id="tablet"' in lab and "ritual-tablet.html" in open(
    os.path.join(os.path.dirname(static), "animation-lab", "ritual-lab.js"), encoding="utf-8").read(), "репетиция показывает экран игрока")
ok('value="phone"' in lab and 'value="desk"' in lab and 'id="wide"' in lab, "экран игрока — телефон или планшет и ПК; шаблоны сворачиваются")
for key in rooms[1:]:
    name = f"ritual-room-{key}.js"
    text = open(os.path.join(static, name), encoding="utf-8").read() if os.path.isfile(os.path.join(static, name)) else ""
    ok(f"registerRoom('{key}'" in text or f"P.room('{key}'" in text, f"{name}: комната есть и называет себя так же, как сервер")
    ok(f"../static/{name}" in lab, f"{name}: подключена в лаборатории")
# Плитки лаборатории: кадр каждой сцены и тот же список названий, описаний и значков, что у Мастера.
previews = os.path.join(os.path.dirname(static), "animation-lab", "ritual-previews")
spec = importlib.util.spec_from_file_location("ritual_previews", os.path.join(os.path.dirname(static), "tools", "ritual_previews.py"))
RP = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RP)
ok(open(os.path.join(previews, "scenes.js"), encoding="utf-8").read() == RP.manifest(),
   "список сцен лаборатории совпадает с сервером — обновить: python tools/ritual_previews.py --list")
ok("ritual-previews/scenes.js" in lab, "лаборатория подключает список сцен")
missing = [f"{kind}-{key}.webp" for kind, keys in (("intro", intros), ("room", rooms)) for key in keys
           if not os.path.isfile(os.path.join(previews, f"{kind}-{key}.webp"))]
ok(not missing, f"у каждой заставки и комнаты есть кадр для плитки (снять: python tools/ritual_previews.py {' '.join(m.split('-', 1)[1][:-5] for m in missing)})")
live = open(os.path.join(os.path.dirname(static), "templates", "tv.html"), encoding="utf-8").read()
for where, page in (("лаборатория", lab), ("телевизор", live)):
    order = [page.index(f) for f in ("scene-kit.js", "ritual.js", "ritual-paint.js", "ritual-intro-orrery.js" if page is lab else "ritual_scene_files")]
    ok(order == sorted(order), f"{where}: общая часть рисованных заставок подключена раньше самих заставок")
ok("../static/ritual-geo.js" in lab and "ritual-geo.js" in gm.get("/admin/ritual/invites").text + open(os.path.join(os.path.dirname(static), "templates", "ritual_invites.html"), encoding="utf-8").read(),
   "общая геометрия сцен подключена в лаборатории и на странице свитков")
ok(R.scene_files() == [f"ritual-intro-{k}.js" for k in intros[1:]] + [f"ritual-room-{k}.js" for k in rooms[1:]], "телевизор грузит все сцены, кроме встроенных")
tv = gm.get("/tv").text if hasattr(gm.get("/tv"), "text") else ""
ok(all(name in tv for name in R.scene_files()) or "ritual.js" not in tv, "страница телевизора подключает сцены")

page = gm.get("/admin/ritual").text
ok('name="intro" value="stars" checked' in page and 'name="room" value="banners" checked' in page, "при подготовке выбраны созвездие и знамёна")
ok(all(f'name="intro" value="{k}"' in page for k in intros) and all(f'name="room" value="{k}"' in page for k in rooms), "все заставки и комнаты есть на плитках")
ok(all(R.INTROS[k][0] in page for k in intros) and all(R.ROOMS[k][0] in page for k in rooms), "с названиями")
ok("data-ritual-preview" in page and "/lab/ritual.html" in page, "выбранное можно посмотреть в репетиции")
intro, room = intros[-1], rooms[-1]
stored = lambda key, known: "" if key == known[0] else key      # первая хранится пустой строкой
ok(manage("prepare", cid=cid, names="Федя\nТоня\nЕва\nНина\nРита", intro=intro, room=room).status_code == 302, "сбор подготовлен с заставкой и комнатой")
rid = q("SELECT id FROM ritual_run")[0]["id"]
ok(chosen() == (stored(intro, intros), stored(room, rooms)), "выбор сохранён")
state = gm.get("/ritual/state").json
ok(state["intro"] == intro and state["room"] == room, "телевизор получает заставку и комнату вместе с состоянием сбора")
ok(state["trail"] == R.trail(A.TUTORIAL_PLAYER) and len(state["trail"]) == 8 and all(state["trail"]),
   "и значки дел по делениям обучения — их вышивает комната «Вышитый фриз»")
ok(R.trail([{"doing": ("", icon, "")} for icon in ("world", "fight", "fight", "loot", "star")], 2) == ["fight", "loot"],
   "значок деления — самое частое дело отрезка, без общего «мира» и без повтора соседнего")
page = gm.get("/admin/ritual").text
ok(f'name="intro" value="{intro}" checked' in page and f'name="room" value="{room}" checked' in page and '<form method="post" data-scenes-submit>' in page,
   "в черновике выбор виден и его можно сменить")
ok(manage("scenes", rid=rid, intro="stars", room=room).status_code == 302 and chosen() == ("", stored(room, rooms)), "заставка меняется отдельно от комнаты")
ok(manage("scenes", rid=rid, intro=intro, room="banners").status_code == 302 and chosen() == (stored(intro, intros), ""), "и комната — отдельно от заставки")
ok(manage("scenes", rid=rid, intro="<b>x</b>", room="no-such-room").status_code == 302 and chosen() == ("", ""), "непонятные имена не сохраняются — останутся созвездие и знамёна")
state = gm.get("/ritual/state").json
ok(state["intro"] == "stars" and state["room"] == "banners", "пустой выбор телевизор получает как созвездие и знамёна")
manage("scenes", rid=rid, intro=intro, room=room)
inv = gm.get("/admin/ritual/invites").text
ok(f'RitualScrolls.fill(document.querySelectorAll(\'.scroll\'), "{intro}", "")' in inv and "ritual-scrolls.js" in inv, "свитки рисуют фрагмент выбранной заставки")
ok(manage("start", rid=rid).status_code == 302, "ритуал начат")
manage("scenes", rid=rid, intro="stars", room="banners")
ok(chosen() == (stored(intro, intros), stored(room, rooms)), "после начала заставку и комнату уже не сменить")
page = gm.get("/admin/ritual").text
ok('<form method="post" data-scenes-submit>' not in page and R.INTROS[intro][0] in page and R.ROOMS[room][0] in page, "во время сбора выбор только показан")
ok(manage("rewind", rid=rid).status_code == 302 and chosen() == (stored(intro, intros), stored(room, rooms)), "при возврате к началу выбор остаётся")

# планшет: слова про звёзды — только у созвездия; «готов» — по комнате
ok(R.phrase_for("", 13) == R.PHRASES[13] and R.phrase_for("stars", 0) == R.PHRASES[0], "у созвездия фразы планшета прежние")
for key in intros[1:]:
    themed = [R.phrase_for(key, i) for i in range(len(R.PHRASES))]
    ok(all(themed[i] != R.PHRASES[i] for i in R.STAR_PHRASES) and all(themed[i] == R.PHRASES[i] for i in range(len(R.PHRASES)) if i not in R.STAR_PHRASES),
       f"«{R.INTROS[key][0]}»: «звёздные» фразы заменены, остальные общие")
    ok(not any(word in " ".join(themed[i] for i in R.STAR_PHRASES).lower() for word in ("звезд", "звёзд", "созвезд", "небо")), f"«{R.INTROS[key][0]}»: в её фразах нет звёзд")
manage("cancel", rid=rid)
ok(manage("prepare", cid=cid, names="Федя\nТоня\nЕва\nНина").status_code == 302 and chosen() == ("", ""), "без выбора — созвездие и знамёна")
pl = client("player")
ok(pl.post("/admin/ritual", data=dict(action="scenes", csrf_token=pl.t, rid=1, intro=intro, room=room)).status_code == 403, "игрок заставку сменить не может")

# репетиция в лаборатории: этапы комнаты — главы настоящего туториала, как их получит телевизор
import json, re  # noqa: E402
html = gm.get("/lab/ritual.html").get_data(as_text=True)
path = json.loads(re.search(r"window\.LAB_UI = (\{.*?\});</script>", html).group(1))["ritual_path"]
stops = path["stops"]
ok(len(stops) == len(A.learn.PLAYER) + 2 and stops[0]["label"] == "Выбирает имя" and stops[-1]["label"] == "Выбирает пароль", "репетиция: имя, все главы игрока, пароль")
ok([s["progress"] for s in stops] == sorted(s["progress"] for s in stops) and stops[-1]["progress"] == 1, "доля пройденного растёт к паролю")
ok(stops[1]["title"].startswith("1. ") and all(s["label"] and s["icon"] for s in stops), "у каждого этапа название, подпись и значок")
ok(path["trail"] == R.trail(A.TUTORIAL_PLAYER) and len(path["trail"]) == 8, "значки восьми делений — как на телевизоре")
lab_js = open(os.path.join(os.path.dirname(static), "animation-lab", "ritual-lab.js"), encoding="utf-8").read()
ok("segments: 8" in lab_js and "Знакомится с миром" not in lab_js, "в репетиции восемь делений и нет старого списка этапов")
page = gm.get("/lab/ritual-tablet.html").get_data(as_text=True)
ok("/static/ritual-touch.js?v=" in page and "/static/ritual-touch-forge.js?v=" in page and 'id="touch"' in page, "планшет репетиции открывается с сайта со свежими скриптами")
print("ALL OK")
