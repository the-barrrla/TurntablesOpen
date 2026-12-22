"""Поле: страницы и телевизор — вкладки «Карта мира · Поля», страница поля для Мастера и игрока, «Глазами игрока»,
чип «Поле» на «Отряде», экран ТВ (только поле на ТВ, без спрятанного), пульт, камера, затемнение, полный архив."""
import io
import zipfile

from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
G = lambda c, url: c.get(url).get_data(as_text=True)  # noqa: E731


def data_of(html):
    """Состояние поля, вшитое в страницу (JSON внутри <script data-vtt-json>), — текстом с русскими буквами."""
    import re
    raw = re.search(r'<script type="application/json" data-vtt-json>(.*?)</script>', html, re.S).group(1)
    return json.dumps(json.loads(raw), ensure_ascii=False)



# ---------- вкладки и библиотека ----------
h = G(gm, f"/campaign/{cid}/map?tab=fields")
ok("Полей пока нет" in h and 'id="vtt-new"' in h and "Карта мира" in h, "пустая библиотека: Мастеру — «Новое поле» и вкладки")
ok("Мастер пока не показал поле" in G(pl, f"/campaign/{cid}/map?tab=fields") and 'id="vtt-new"' not in G(pl, f"/campaign/{cid}/map?tab=fields"),
   "игрок видит пустой экран без загрузки")
mid = new_field(gm, cid, "Логово культа", name="Логово 10x7.png")
hid_f = new_field(gm, cid, "Тайный зал")
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
g_vis, g_hid = add(gm, mid, [["mon", "srd:goblin", 2]], x=420, y=280)
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g_hid]), hidden="1", note="главарь с ключом")
h = G(gm, f"/campaign/{cid}/map")
ok("Карты пока нет" in h and "Поля (2)" in h and "Логово культа" not in h, "поле — не карта мира: во вкладке «Карта мира» его нет, счётчик полей — на вкладке")
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (png(), "m.png")}, content_type="multipart/form-data")
world = q("SELECT id FROM campaign_maps WHERE kind = 'world'")[0]["id"]
ok(state(gm, world).status_code == 404 and P(gm, f"/map/{world}/token", action="add").status_code == 404, "у карты мира нет состояния поля и фишек")
h = G(gm, f"/campaign/{cid}/map?tab=fields")
ok("Логово культа" in h and "Тайный зал" in h and "3 фишки" in h and "скрыто от игроков" in h, "библиотека Мастера: карточки, число фишек, пометка «скрыто»")

# ---------- страница поля ----------
h = G(gm, f"/campaign/{cid}/map?f={mid}")
ok('data-mode="gm"' in h and "vtt-tools.js" in h and "главарь с ключом" in data_of(h) and "data-vtt-meta" in h, "Мастеру — полный интерфейс поля и все данные")
ok(pl.get(f"/campaign/{cid}/map?f={mid}").status_code == 404, "игрок не открывает непоказанное поле (404)")
ok("field-chip" not in G(pl, f"/campaign/{cid}/party"), "чипа «Поле» на «Отряде» нет, пока поле скрыто")
P(gm, f"/map/{mid}/edit", action="publish", on="1")
h = G(pl, f"/campaign/{cid}/map?f={mid}")
ok('data-mode="player"' in h and "vtt-tools.js" not in h and "data-vtt-meta" not in h, "игроку — поле без инструментов Мастера")
ok(all(w not in h and w not in data_of(h) for w in ("главарь с ключом", "srd:goblin", "Тайный зал", "Гоблин 2")) and "Гоблин 1" in data_of(h),
   "в странице игрока нет спрятанной фишки, заметок, ссылок на статблоки и чужих полей")
ok("field-chip" in G(pl, f"/campaign/{cid}/party") and "field-chip" not in G(pl2, f"/campaign/{cid}/party"),
   "чип «Поле» на «Отряде» — у игрока, чей герой стоит на показанном поле")
ok("Логово культа" in G(pl, f"/campaign/{cid}/map?tab=fields") and "Тайный зал" not in G(pl, f"/campaign/{cid}/map?tab=fields"), "в библиотеке игрока — только показанные поля")
ok(pl.get(f"/campaign/{cid}/map?f={hid_f}").status_code == 404 and gm.get(f"/campaign/{cid + 999}/map?f={mid}").status_code == 404, "чужое и скрытое поле не открываются")
h = G(gm, f"/campaign/{cid}/map?f={mid}&as=tv")
ok('data-mode="player"' in h and 'data-as="tv"' in h and "главарь с ключом" not in data_of(h) and "Гоблин 2" not in data_of(h) and "Гоблин 1" in data_of(h) and "Выйти из вида ТВ" in h,
   "«Глазами игрока»: Мастер получает страницу и данные как у телевизора")

# ---------- телевизор ----------
tv = tv_client(gm)
ok(P(gm, f"/map/{mid}/tv", action="view", cx="100", cy="100", w="500", h="300").status_code == 409, "камеру ТВ нельзя двигать, пока поля нет на ТВ")
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "map", "arg": str(mid)}, headers=FETCH)
ok(r.get_json()["ok"] and q("SELECT page, arg FROM tv_screen")[0] == {"page": "map", "arg": str(mid)}, "пульт: кнопка «Поле на ТВ»")
ok("Поле: Логово культа" in G(gm, "/tv/remote") and "Карта: Побережье" in G(gm, "/tv/remote"), "в пульте — карты и поля кампании")
frame = tv.get("/tv/frame").get_json()["html"]
ok("tv-field" in frame and 'data-mode="tv"' in frame and "data-keep" in frame and "Гоблин 1" in data_of(frame), "на телевизоре — поле (постоянный контейнер)")
ok('<header class="tv-top under-field">' in frame, "шапка с названием кампании — под полем: не ложится на полосу ходов")
css = open(os.path.join(A.app.static_folder, "vtt.css"), encoding="utf-8").read()
chip = css.split("*/\n.vtt-tvstrip .vs-chip {")[1].split("}")[0]
ok("color: inherit" in chip and ".vtt-tvstrip .vs-chip.next { border-color: currentColor; }" in css,
   "полоса ходов на ТВ: имена и рамка следующего — цветом поля, видны и в светлой теме")
ok(all(w not in frame and w not in data_of(frame) for w in ("Гоблин 2", "главарь с ключом", "srd:goblin")), "в экране телевизора нет спрятанной фишки и заметок")
ok('data-as="tv"' in gm.get("/tv/frame").get_json()["html"] and "Гоблин 2" not in data_of(gm.get("/tv/frame").get_json()["html"]),
   "предпросмотр ТВ у Мастера строится и опрашивается глазами телевизора")
j = J(gm, f"/map/{mid}/tv", action="view", cx="350", cy="245", w="700", h="490")
ok(j["tv"]["view"] == {"camera": "auto", "cx": 350.0, "cy": 245.0, "w": 700.0, "h": 490.0} or j["tv"]["view"]["cx"] == 350.0, "«Показать мою область на ТВ» сохраняет область")
s = state(tv, mid, sw="1920", sh="1200").get_json()
ok(s["tv"]["on"] and s["tv"]["view"]["w"] == 700.0 and "aspect" not in s["tv"], "телевизор получает область показа")
ok(abs(state(gm, mid).get_json()["tv"]["aspect"] - 1.6) < .01, "Мастер знает форму экрана ТВ — для «рамки ТВ»")
ok(state(pl, mid).get_json()["tv"]["view"]["cx"] == 350.0, "игрок получает вид ТВ — для режима «Как на ТВ»")
for cam in ("gm", "fixed", "auto"):
    ok(J(gm, f"/map/{mid}/tv", action="camera", camera=cam)["tv"]["view"]["camera"] == cam, f"камера ТВ: {cam}")
ok(J(gm, f"/map/{mid}/tv", action="camera", camera="spin")["tv"]["view"]["camera"] == "auto", "неизвестный режим камеры не принимается")
seq = state(tv, mid).get_json()["tv"]["seq"]
ok(J(gm, f"/map/{mid}/tv", action="blackout", on="1")["tv"]["blackout"] and state(tv, mid).get_json()["tv"]["blackout"], "«Затемнить ТВ» доходит до телевизора")
ok(state(tv, mid).get_json()["tv"]["seq"] > seq, "смена вида ТВ будит опрос")
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "blackout", "on": "0"}, headers=FETCH)
ok(not state(tv, mid).get_json()["tv"]["blackout"], "затемнение снимается с пульта")
J(gm, f"/map/{mid}/tv", action="off")
ok(q("SELECT page FROM tv_screen")[0]["page"] == "party" and state(tv, mid).status_code == 403, "«Убрать с ТВ»: телевизор возвращается к отряду и поле больше не получает")
P(gm, f"/map/{world}/edit", action="tv")
ok("tv-map" in tv.get("/tv/frame").get_json()["html"] and "tv-field" not in tv.get("/tv/frame").get_json()["html"], "карта мира на ТВ показывается как раньше")
ok('<header class="tv-top">' in tv.get("/tv/frame").get_json()["html"], "на карте мира шапка видна")

# ---------- полный архив ----------
z = zipfile.ZipFile(io.BytesIO(gm.get("/admin/backup.zip").data))
m = q("SELECT file, files FROM campaign_maps WHERE id = ?", (mid,))[0]
ok("maps/" + m["file"] in z.namelist() and "maps/" + json.loads(m["files"])["thumb"] in z.namelist(), "в полном архиве — картинка поля и её копии")
print("ALL OK")
