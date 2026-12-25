"""Вид частей трекера героя и маркера хода (11.12.2026): выбор в «Все настройки оформления» → «Трекер и бой».
По умолчанию — полоса хитов, звезда-самоцвет, кружки ячеек, кубики костей хитов, сердца и черепа, нить концентрации и песочные часы;
выбор у каждого свой и сохраняется; штриховку урона рисует static/fx.js."""
import json
import re
from pathlib import Path

import seed  # noqa: F401
from common import A, client, ok, q, tok, x

cid = seed.cid
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
pl, gm = client("pl", create=False), seed.gm
party = lambda c: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
HP = {"bar": 'class="hpbar big"', "gauge": "hpbar big hp-gauge", "heart": 'class="hp-heart', "chain": 'class="hp-chain"'}
INSP = {"gem": "gm-star", "star": "☆", "coin": "cs-socket", "candle": "cd-wax"}

# по умолчанию: прежняя полоса (теперь со штриховкой урона) и звезда-самоцвет
page = party(pl)
ok('trk-hp hpv-bar' in page and HP["bar"] in page and 'hp-gauge' not in page, "по умолчанию у хитов — прежняя полоса")
ok('inspo-star insp-gem insp-art' in page and INSP["gem"] in page, "по умолчанию вдохновение — звезда-самоцвет")
ok('aria-label="Вдохновение: нет"' in page and 'class="inspo-star insp-gem insp-art" data-op="inspiration"' in party(gm),
   "у вдохновения прежняя кнопка (Мастер нажимает) и подпись для чтения с экрана")

# страница оформления: новый раздел внизу, по четыре вида, у выбранного — нажата
ap = pl.get("/appearance").get_data(as_text=True)
ok('<section id="ap-parts"' in ap and ap.index('id="ap-parts"') > ap.index('class="ap-show"'), "раздел «Трекер и бой» — внизу страницы")
ok(re.findall(r'data-ui="hpbar" data-value="([a-z]+)"', ap) == list(HP) and re.findall(r'data-ui="insp" data-value="([a-z]+)"', ap) == list(INSP),
   "в разделе — по четыре вида хитов и вдохновения")
ok('data-ui="hpbar" data-value="bar" aria-pressed="true"' in ap and 'data-ui="insp" data-value="gem" aria-pressed="true"' in ap, "отмечены виды по умолчанию")
ok('href="#ap-parts"' in ap, "в оглавлении страницы есть ссылка на раздел")

# каждый вид сохраняется и рисуется в трекере; чужое значение не сохраняется
for hp in HP:
    for insp in INSP:
        assert pl.post("/appearance", data={"csrf_token": pl.t, "hpbar": hp, "insp": insp}).status_code == 204
        row = q("SELECT ui_hpbar, ui_insp FROM users WHERE username = 'pl'")[0]
        assert (row["ui_hpbar"], row["ui_insp"]) == (hp, insp), row
        page = party(pl)
        assert f"trk-hp hpv-{hp}" in page and HP[hp] in page, (hp, insp)
        assert f"inspo-star insp-{insp}" in page and INSP[insp] in page, (hp, insp)
ok(True, "все 16 сочетаний сохраняются и показываются в трекере")
pl.post("/appearance", data={"csrf_token": pl.t, "hpbar": "rainbow", "insp": "<b>"})
row = q("SELECT ui_hpbar, ui_insp FROM users WHERE username = 'pl'")[0]
ok((row["ui_hpbar"], row["ui_insp"]) == ("chain", "candle"), "неизвестный вид не сохраняется")

# выбор у каждого свой: Мастер видит тот же трекер по умолчанию, а ответ на его удар — в его виде
ok('trk-hp hpv-bar' in party(gm) and 'insp-gem' in party(gm), "у Мастера свой выбор — по умолчанию")
gm.post("/appearance", data={"csrf_token": gm.t, "hpbar": "heart"})
r = gm.post(f"/character/{hero}/track", data={"csrf_token": gm.t, "op": "set_hp", "n": "0"}, headers={"X-Requested-With": "fetch"})
body = r.get_json()["html"]      # ответ — JSON: разметку смотреть в раскодированном виде
ok(r.status_code == 200 and "hpv-heart" in body and 'class="hp-heart zero"' in body, "обновлённый трекер приходит в виде Мастера; на нуле сердце треснуло")
chain = party(pl).split('class="hp-chain"', 1)[1].split("</span>", 1)[0]
ok(chain.count('class="off"') == 10, "на нуле все звенья цепи пустые")
gm.post(f"/character/{hero}/track", data={"csrf_token": gm.t, "op": "heal", "n": "999"}, headers={"X-Requested-With": "fetch"})
gm.post(f"/character/{hero}/track", data={"csrf_token": gm.t, "op": "inspiration"}, headers={"X-Requested-With": "fetch"})
page = party(pl)
ok('insp-candle insp-art on' in page and "cd-flame" in page and 'aria-label="Вдохновение: есть"' in page, "с вдохновением свеча горит")

# гость: выбор живёт в куки
guest = A.app.test_client()
t = tok(guest.get("/login", follow_redirects=True).get_data(as_text=True))
ok(guest.post("/appearance", data={"csrf_token": t, "insp": "coin"}).status_code == 204
   and 'data-ui="insp" data-value="coin" aria-pressed="true"' in guest.get("/appearance").get_data(as_text=True), "гостю выбор запоминается на устройстве")

# штриховка урона и стили: функция в fx.js, движение выключается при «меньше движения»
fx = Path(A.app.static_folder, "fx.js").read_text(encoding="utf-8")
css = Path(A.app.static_folder, "screens.css").read_text(encoding="utf-8")
ok("FX.hpGhost = function" in fx and "FX.hpGhost(el, po, pn)" in fx, "fx.js рисует штриховку снятого урона")
ok(all(s in css for s in (".hp-ghost", ".hh-ghost", ".hp-chain i.lost", ".hero-dlg .trk-hp > :is(.hp-heart, .hp-chain) { display: none; }")),
   "стили штриховки и видов есть; в окне героя остаётся кольцо")
still = " ".join(re.findall(r"@media \(prefers-reduced-motion: reduce\) \{\s*([^{}]+?)\{ animation: none; \}", css))
ok(all(s in still for s in (".hp-ghost", ".hh-ghost", '.trk-hp[data-hp="low"] .hp-heart', ".gm-glint", ".cd-flame")),
   "при «меньше движения» штриховка, сердцебиение, блеск и огонь не двигаются")
# ---------- ячейки, кости хитов, спасброски, концентрация, маркер хода ----------
MORE = {"slots": ["pip", "crystal", "seal", "rune"], "hitdice": ["cube", "counter", "flask", "face"], "deathsv": ["icons", "pip", "scale", "ring"],
        "concv": ["thread", "line", "orb", "sigil"], "turnmark": ["glass", "arrow", "flag", "sword"]}
ap = pl.get("/appearance").get_data(as_text=True)
ok(all(re.findall(rf'data-ui="{k}" data-value="([a-z]+)"', ap) == v for k, v in MORE.items()), "в разделе — по четыре вида ячеек, костей, спасбросков, концентрации и маркера хода")
ok(all(f'data-ui="{k}" data-value="{v[0]}" aria-pressed="true"' in ap for k, v in MORE.items()), "отмечены виды по умолчанию: кружки, кубики, сердца и черепа, нить, песочные часы")
tiles = re.findall(r'<button type="button" class="hv-tile".*?</button>', ap, re.S)
ok(len(tiles) == 48 and not any("<button" in t[1:] for t in tiles), "в образцах нет кнопок внутри плиток-кнопок (кнопка в кнопке ломает страницу)")

elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
pl2 = client("pl2", create=False)
T = lambda **d: gm.post(f"/character/{elara}/track", data=dict(d, csrf_token=gm.t), headers={"X-Requested-With": "fetch"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [hero, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
T(op="conc_start", spell="Огненный щит", rounds="10")
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (elara,))[0]["data"])
ok({k: st["conc"][k] for k in ("spell", "rounds", "of")} == {"spell": "Огненный щит", "rounds": 10, "of": 10} and st["conc"].get("id"),
   "концентрация помнит, сколько раундов было в начале, и несёт свою метку (по ней её узнают состояния, которые она держит)")
st["conc"]["rounds"] = 8      # как после двух раундов боя
x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps(st, ensure_ascii=False), elara))
T(op="slot", level="1", idx="3")
T(op="hd", used="2")

page = party(pl2)
mine = lambda html: html.split(f'id="trk-pc-{elara}"', 1)[1].split("</section>", 1)[0]      # трекер Элары
ok("trk-slots slv-pip" in page and 'class="pip slot" data-op' not in page and 'class="pip slot used"' in page and "sv-svg" not in page, "по умолчанию ячейки — прежние кружки")
dice = re.findall(r'<button type="button" class="hdk-die( used)?" data-op="hd" data-used="(\d+)"', mine(party(gm)))
ok("trk-hd hdv-cube" in page and dice == [("", "3"), (" used", "1"), (" used", "1")], "кости хитов — кубики: полный тратит кость, пустой возвращает")
ok("cvv-thread" in page and "--k: 0.8" in page and "осталось 8 раундов из 10" in page and page.count('<i class="off"></i>') == 2,
   "концентрация — нить на 8 из 10 и десять отметок раундов, две погасли")
pub = page.split('class="table combat-table cb-pub tm-glass"', 1)[1].split("</table>", 1)[0]
ok(pub.count('<td class="turn-mark"><svg class="tm-svg"') >= 1 and "hg-sand" in pub and "▶" not in pub, "маркер хода — песочные часы")

T(op="set_hp", n="0"); T(op="death", kind="s", value="1"); T(op="death", kind="f", value="2")
page = party(pl2)
ds = mine(page)
ok("death-saves dsv-icons" in ds and ds.count("h-body") == 3 and ds.count("k-bone") == 3 and ds.count("pip death-s on ds-ico") == 1
   and ds.count("pip death-f on ds-ico") == 2, "спасброски — сердца и черепа: одно сердце и два черепа отмечены")
ok('class="pip death-s on ds-ico" data-op="death" data-kind="s" data-value="0"' in mine(party(gm)), "Мастер отмечает спасброски нажатием на сердце или череп")

for i in range(4):
    vals = {k: v[i] for k, v in MORE.items()}
    assert pl2.post("/appearance", data=dict(vals, csrf_token=pl2.t)).status_code == 204
    row = q("SELECT ui_slots, ui_hitdice, ui_deathsv, ui_concv, ui_turnmark FROM users WHERE username = 'pl2'")[0]
    assert tuple(row.values()) == tuple(vals.values()), (row, vals)
    page = party(pl2)
    for cls in (f"trk-slots slv-{vals['slots']}", f"trk-hd hdv-{vals['hitdice']}", f"death-saves dsv-{vals['deathsv']}", f"tm-{vals['turnmark']}"):
        assert cls in page, (cls, i)
ok(True, "все четыре набора видов сохраняются и показываются у игрока")
page = party(pl2)      # последний набор: руны, грань кости, кольцо, печать, клинок
ok(page.count('class="pip slot sv-art') >= 6 and "r-glyph" in page and "hdk-face" in page and "ds-ring-box" in page and "sw-blade" in page, "руны, грань кости, кольцо и клинок рисуются")
gpage = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok('combat-table tm-glass' in gpage, "у Мастера свой маркер хода — по умолчанию песочные часы")
pl2.post("/appearance", data={"csrf_token": pl2.t, "deathsv": "scale", "turnmark": "arrow", "slots": "<b>", "concv": "bonfire"})
page = party(pl2)
scale = page.split('class="ds-scale-art"', 1)[1].split("</svg>", 1)[0]
ok("dsv-scale" in page and not re.search(r"\d\.\d{3,}", scale) and scale.count('class="sc-bad"') == 2, "весы: перевешивают провалы, координаты без хвостов")
ok(">▶</td>" in page and "slv-rune" in page, "треугольник — как было")
row = q("SELECT ui_slots, ui_concv FROM users WHERE username = 'pl2'")[0]
ok(tuple(row.values()) == ("rune", "sigil"), "неизвестный вид ячеек и концентрации не сохраняется")

hp_css = Path(A.app.static_folder, "hero-parts.css").read_text(encoding="utf-8")
base = Path(A.app.root_path, "templates", "base.html").read_text(encoding="utf-8")
ok("asset('hero-parts.css')" in base, "стили видов подключены на всех страницах")
still = re.search(r"@media \(prefers-reduced-motion: reduce\) \{([^}]*)\{ animation: none; \}", hp_css)
ok(still and all(s in still.group(1) for s in (".cv-thread::after", ".g-spin", ".hg-stream", ".fl-cloth")) and ":root.fx-reduced" in hp_css,
   "при «меньше движения» нить, печать, песок и вымпел не двигаются")
print("ALL OK")
