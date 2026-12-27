"""Форма края портрета у НПС (27.12.2026): то же окно, что у героя, — 40 клякс и восемь рамок. Выбранное видно в карточке,
на странице, в сцене, в отряде, в окне НПС, в бою и на ТВ; пока Мастер не выбрал — клякса по номеру, как раньше."""
import io
import re

from PIL import Image

import seed
from common import A, client, ok, q, x

cid, gm = seed.cid, seed.gm
pl = client("pl", create=False)


def pic():
    b = io.BytesIO()
    Image.new("RGB", (400, 400), (120, 80, 40)).save(b, "PNG")
    b.seek(0)
    return b, "p.png"


def save(nid=None, **kw):
    form = {"csrf_token": gm.t, "name": "Капитан", "campaign_id": cid, "listed": "1", "place": "scene", "hp": "20", "show_name": "1", "show_portrait": "1"}
    form.update(kw)
    r = gm.post(f"/npc/{nid}/edit" if nid else "/npc/new", data=form, content_type="multipart/form-data")
    assert r.status_code == 302, r.status_code
    return nid or q("SELECT MAX(id) i FROM npcs")[0]["i"]


row = lambda n: q("SELECT portrait, portrait_mask FROM npcs WHERE id = ?", (n,))[0]
page = lambda c, url: re.sub(r">\s+<", "><", c.get(url).get_data(as_text=True))

# сохранение
bare = save(name="Без лица", portrait_mask="103")
ok(row(bare)["portrait_mask"] == -1, "без портрета форма не сохраняется")
nid = save(portrait=pic())
auto = f"pm-{nid % 40}"
ok(row(nid)["portrait"] and row(nid)["portrait_mask"] == -1, "Мастер форму не выбирал — остаётся «авто»")
ok(re.search(rf'class="portrait {auto}"', page(gm, f"/npc/{nid}")), "«авто» — клякса по номеру НПС, как раньше")
for sent, want in (("101", 101), ("39", 39), ("107", 107), ("108", 107), ("40", 107), ("-1", 107), ("щит", 107), ("", 107), ("101", 101)):
    save(nid, portrait_mask=sent)
    assert row(nid)["portrait_mask"] == want, (sent, row(nid)["portrait_mask"])
ok(True, "сохраняются только кляксы и рамки, лишнее не портит выбранное")
save(nid, portrait=pic())
ok(row(nid)["portrait_mask"] == 101, "новая картинка без выбора формы — рамка прежняя")

# окно правки
html = page(gm, f"/npc/{nid}/edit")
ok('id="shape-dialog"' in html and re.search(r'data-shape-tab="blob" aria-pressed="true">Кляксы</button>\s*<button type="button" data-shape-tab="frame"', html)
   and 'name="portrait_mask" id="f-pmask" value="101"' in html and "portrait-edit.js" in html, "в правке НПС — окно «Форма края» с кляксами и рамками")
ok(re.search(r'id="np-img"><img class="pm-101"', html), "«Так увидят игроки» — в той же рамке")
ok('id="shape-dialog"' in page(gm, "/npc/new") and 'value="-1"' in page(gm, "/npc/new"), "у нового НПС окно тоже есть")

# где виден портрет
FRAME = r'pframe npc-framed"><img class="npf pm-101"'
ok(re.search(r'<span class="pframe pframe-box"><img class="portrait pm-101"', page(gm, f"/npc/{nid}")), "страница НПС — рамка с ободом")
ok("charcard-avatar pm-101" in page(gm, "/npcs"), "карточка в списке")
html = page(gm, f"/campaign/{cid}/party")
ok(re.search(r'<span class="scene-ava ' + FRAME, html) and re.search(r'<span class="portrait md-portrait ' + FRAME, html), "«Отряд» у Мастера: сцена и окно НПС")
ok(re.search(r'<span class="scene-ava ' + FRAME, page(pl, f"/campaign/{cid}/party")) and "portrait pm-101" in page(pl, f"/npc/{nid}"), "у игрока: сцена и страница НПС")
ok(re.search(r'<div class="tv-npc-portrait tv-npc-stage"><span class="tv-npc-frame ' + FRAME, page(gm, "/tv")), "ТВ: НПС в сцене")
save(nid, place="party")
ok(re.search(r'<span class="tv-avatar ' + FRAME, page(gm, "/tv")), "ТВ: спутник отряда")
ok("mini-avatar pm-101" in page(gm, f"/campaign/{cid}/party"), "«Отряд»: спутник")

torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "npc": [nid]})
ok(re.search(r'<span class="tv-mini ' + FRAME, page(gm, "/tv")), "ТВ: порядок ходов в бою")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# клякса и «авто»: сцена и ТВ выглядят как прежде
save(nid, place="scene", portrait_mask="7")
html = page(gm, f"/campaign/{cid}/party") + page(gm, "/tv")
ok("npc-framed" not in html and 'class="scene-ava pm-7"' in html and 'class="tv-npc-portrait pm-7"' in html, "у кляксы в сцене и на ТВ всё как было")

# скрытый портрет: игроку — силуэт, без картинки
save(nid, portrait_mask="101")
x("UPDATE npcs SET revealed = '[\"name\"]' WHERE id = ?", (nid,))
html = page(pl, f"/campaign/{cid}/party")
ok(row(nid)["portrait"] not in html and "npf pm-101 silhouette" in html, "скрытый портрет у игрока — силуэт")

# удаление портрета сбрасывает форму
save(nid, portrait_delete="1", portrait_mask="101")
ok(row(nid)["portrait"] == "" and row(nid)["portrait_mask"] == -1, "портрет удалён — форма снова «авто»")
print("ALL OK")
