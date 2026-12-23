"""Рамки портрета (11.12.2026): в окнах «Форма края» две вкладки — «Кляксы» (первая, по умолчанию) и «Рамки».
Рамка — форма края 100…107: обрезает портрет везде, а у крупного портрета (.pframe) ещё рисует обод и заклёпки цветом темы."""
import re
from pathlib import Path

import seed  # noqa: F401
from common import A, client, ok, q, x
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

cid = seed.cid
pl2 = client("pl2", create=False)
elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
x("UPDATE characters SET portrait = 'frame-test.webp' WHERE id = ?", (elara,))
mask = lambda: q("SELECT portrait_mask FROM characters WHERE id = ?", (elara,))[0]["portrait_mask"]
put = lambda m: pl2.post(f"/character/{elara}/portrait", data={"csrf_token": pl2.t, "action": "mask", "mask": str(m)})
page = lambda url: pl2.get(url).get_data(as_text=True)
static = Path(A.app.static_folder)

# маски и стили
names = A.PORTRAIT_FRAMES
ok(len(names) == 8 and names[0] == "Медальон" and names[-1] == "Знамя", "восемь рамок: от медальона до знамени")
files = [static / "masks" / f"frame-{i:02d}{tail}.svg" for i in range(1, 9) for tail in ("", "-rim", "-studs")]
ok(all(f.exists() and "<svg" in f.read_text(encoding="utf-8") for f in files), "у каждой рамки есть форма, обод и заклёпки")
css = (static / "screens.css").read_text(encoding="utf-8")
block = css.split("/* frames:start */", 1)[1].split("/* frames:end */", 1)[0]
ok(all(re.search(rf"\.pm-{100 + i} \{{ --pmask: url\(masks/frame-{i + 1:02d}\.svg\?v=\w{{8}}\); \}}", block) for i in range(8)),
   "классы pm-100…pm-107 ведут на маски рамок с версией по содержимому")
ok(".pframe:has(> .pm-103) { --prim: url(masks/frame-04-rim.svg" in block and "var(--accent)" in block and "var(--accent2)" in block,
   "обод и заклёпки — цветом темы, только вокруг портрета с рамкой")
bare = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
ok(bare.count("{") == bare.count("}") and all(l.count("{") == l.count("}") == 1 for l in bare.splitlines() if l.strip()),
   "в блоке рамок каждая строка — целое правило, лишних скобок нет")
ok(re.search(r"\.hero-head:has\(> \.hero-pic > :is\([^)]*\.pm-107\)\) > \.hero-info \{ margin-left: 0;", block),
   "у портрета в рамке имя в шапке «Отряда» не заходит на портрет")
js = (static / "cropper.js").read_text(encoding="utf-8")
ok(re.search(r"var FRAMES = \[([^\]]*)\]", js).group(1) == ", ".join(f"'{n}'" for n in names), "в окне кадра те же рамки и в том же порядке")

# сохранение: клякса 0…39, рамка 100…107, остальное — «авто»
for m, want in ((104, 104), (39, 39), (107, 107), (108, -1), (40, -1), (99, -1), (-5, -1)):
    put(m)
    assert mask() == want, (m, mask())
ok(A.portrait_mask_ok(100) and A.portrait_mask_ok(0) and not A.portrait_mask_ok(100 + len(names)), "сохраняются только кляксы и рамки")

# страница героя: окно открывается на вкладке выбранной формы
put(5)
html = page(f"/character/{elara}")
dlg = html.split('id="shape-dialog"', 1)[1].split("</dialog>", 1)[0]
tabs = re.findall(r'data-shape-tab="(\w+)" aria-pressed="(\w+)">([^<]+)<', dlg)
ok(tabs == [("blob", "true", "Кляксы"), ("frame", "false", "Рамки")], "вкладки «Кляксы» (первая, выбрана) и «Рамки»")
ok(re.search(r'data-shape-set="frame"[^>]* hidden>', dlg) and not re.search(r'data-shape-set="blob"[^>]* hidden>', dlg), "у кляксы видны кляксы, рамки спрятаны")
ok(dlg.count('class="shape-opt shape-fr') == 8 and dlg.count('data-mask="') == 41 + 8, "в окне 40 клякс, «Авто» и 8 рамок с подписями")
put(106)
html = page(f"/character/{elara}")
dlg = html.split('id="shape-dialog"', 1)[1].split("</dialog>", 1)[0]
ok('data-shape-tab="frame" aria-pressed="true"' in dlg and re.search(r'data-shape-set="blob"[^>]* hidden>', dlg), "выбрана рамка — окно открыто на «Рамках»")
ok('class="shape-opt shape-fr on" type="button" data-mask="106" title="Картуш"' in dlg and '<span class="shape-cap">Картуш</span>' in dlg, "картуш отмечен и подписан")
ok(re.search(r'<span class="pframe pframe-box">\s*<img class="portrait pm-106"', html), "портрет героя — в рамке-картуше")

# шапка «Отряда» и редактор
html = page(f"/campaign/{cid}/party")
ok(re.search(r'<div class="hero-pic pframe">\s*<img class="mini-avatar pm-106"', html), "в шапке «Отряда» тоже рамка с ободом")
html = page(f"/character/{elara}/edit")
ok('<label class="portrait-pick pframe"' in html and 'id="frame-grid" data-shape-set="frame"' in html
   and re.search(r'data-shape-tab="blob" aria-pressed="true">Кляксы</button>\s*<button type="button" data-shape-tab="frame"', html),
   "в редакторе — те же вкладки, рамки строятся по списку из окна кадра")
print("ALL OK")
