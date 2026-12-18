"""Вид состояний, ресурсов и истощения в трекере, скрытых хитов врагов и инициативы в таблице боя (11.12.2026):
выбор в «Все настройки оформления» → «Трекер и бой». По умолчанию — печати, жетоны, шесть ступеней, вуаль и кость к20;
прежний вид у каждого остаётся вариантом («Плашки», «Счётчик», «Строкой», «Словом», «Число»).
Ресурсов и костей хитов больше десяти — один жетон (кубик) и «−» / «+» вместо длинного ряда."""
import json
import re
from pathlib import Path

import seed  # noqa: F401
from common import A, client, ok, q, x

from turntables import dnd_data

cid = seed.cid
gm = seed.gm
pl2 = client("pl2", create=False)
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
T = lambda **d: gm.post(f"/character/{elara}/track", data=dict(d, csrf_token=gm.t), headers={"X-Requested-With": "fetch"})
party = lambda c: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
mine = lambda html: html.split(f'id="trk-pc-{elara}"', 1)[1].split("</section>", 1)[0]      # трекер Элары
KINDS = {"cond": ["seal", "chip", "card", "ribbon"], "res": ["token", "counter", "bar", "tile"], "exh": ["steps", "line", "candle", "stone"],
         "hphide": ["veil", "text", "fog", "shield"], "ini": ["d20", "num", "scroll", "medal"]}

ok(all(c.get("brief") for c in dnd_data.CONDITIONS), "у каждого состояния есть короткая подпись для карты")

gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [hero, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
goblin = next(n for n in rows if n.startswith("Гоблин"))
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Торин']}": "17", f"ini_{rows['Элара']}": "11", f"ini_{rows[goblin]}": "-12"})
T(op="effects", cond=["poisoned", "prone", "stunned"], cond_rounds_poisoned="3", cond_rounds_stunned="1", exhaustion="2")
T(op="res_add", name="Зелье лечения", max="3", reset="none")
T(op="res_add", name="Ки", max="14", reset="short")
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (elara,))[0]["data"])
potion = next(i for i, r in enumerate(st["resources"]) if r["name"] == "Зелье лечения")
T(op="res_set", idx=str(potion), cur="2")

# страница оформления: по четыре вида, первый отмечен
ap = pl2.get("/appearance").get_data(as_text=True)
ok(all(re.findall(rf'data-ui="{k}" data-value="([a-z0-9]+)"', ap) == v for k, v in KINDS.items()), "в разделе — по четыре вида состояний, ресурсов, истощения, скрытых хитов и инициативы")
ok(all(f'data-ui="{k}" data-value="{v[0]}" aria-pressed="true"' in ap for k, v in KINDS.items()), "отмечены виды по умолчанию: печати, жетоны, ступени, вуаль, к20")

# по умолчанию
page = party(pl2)
trk = mine(page)
ok('class="cond-seals"' in trk and trk.count('class="cv-seal') == 3 and 'style="--h: var(--cond-poisoned)"' in trk and "cw-art" in trk,
   "состояния — сургучные печати своего цвета")
ok("последний раунд" in trk and "3 р." in trk and "пока не снимут" in trk, "под печатью — сколько ещё длится")
ok('class="exh-now exv exk-steps"' in trk and trk.count("<i class=\"on\"") == 2 and "Истощение <b>2</b> из 6" in trk
   and "Помеха на проверки характеристик" in trk and '<span class="cur">Скорость уменьшена вдвое</span>' in trk,
   "истощение — шесть ступеней, две пройдены; видны оба действующих эффекта, текущий выделен")
ok("trk-res rsv-token" in trk and trk.count('class="rs-tok') >= 4 and "rs-pack" in trk, "ресурсы — жетоны; у «Ки» на 14 — один жетон и счётчик")
gm_trk = mine(party(gm))
tok_btn = re.findall(r'<button type="button" class="rs-tok( used)?" data-op="res_set" data-idx="(\d+)" data-cur="(\d+)"', gm_trk)
ok([t for t in tok_btn if t[1] == str(potion)] == [("", str(potion), "1"), ("", str(potion), "1"), (" used", str(potion), "3")],
   "жетон нажимается: полный тратит заряд, пустой возвращает")
ki = gm_trk.split('class="counter rs-pack"', 1)[1].split('class="chip-x"', 1)[0]
ok(gm_trk.count("rs-pack") == 1 and ki.count('data-op="res_set"') == 2 and ki.count("rs-coin") == 1, "у «Ки» вместо четырнадцати жетонов — один и «−» / «+»")
pub = page.split("combat-table cb-pub", 1)[1].split("</table>", 1)[0]
gob = pub.split(goblin, 1)[1].split("</tr>", 1)[0]
ok(gob.index("hph-track") < gob.index("hph-eye") and '<span class="sr-only">скрыто</span>' in gob, "скрытые хиты — пустая полоса, за ней перечёркнутый глаз (как число у видных)")
ok(pub.count("ini-art ini-d20") == 3 and pub.count("ini-d20 cur") >= 1 and 'aria-label="Инициатива -12"' in pub
   and sorted({float(v) for v in re.findall(r'font-size="([\d.]+)"', pub)}) == [9.8, 12.5], "инициатива — кость к20; у ходящего грань ярче, «-12» мельче")
d20 = pub.split("ini-art ini-d20", 1)[1].split("</svg>", 1)[0]
ok('<text x="16" y="17.1"' in d20 and 'M16 1 29 8.5V23.5L16 31 3 23.5V8.5Z' in d20, "к20 — правильный шестиугольник, число по центру передней грани")

# каждый набор сохраняется и рисуется
for i in range(4):
    vals = {k: v[i] for k, v in KINDS.items()}
    assert pl2.post("/appearance", data=dict(vals, csrf_token=pl2.t)).status_code == 204
    row = q("SELECT ui_cond, ui_res, ui_exh, ui_hphide, ui_ini FROM users WHERE username = 'pl2'")[0]
    assert tuple(row.values()) == tuple(vals.values()), (row, vals)
    page = party(pl2)
    trk, pub = mine(page), page.split("combat-table cb-pub", 1)[1].split("</table>", 1)[0]
    assert (f'class="cond-{vals["cond"]}s"' in trk) == (vals["cond"] != "chip"), vals
    assert f"trk-res rsv-{vals['res']}" in trk, vals
    assert (f"exk-{vals['exh']}" in trk) == (vals["exh"] != "line"), vals
    assert ("ini-" + vals["ini"] in pub) == (vals["ini"] != "num"), vals
ok(True, "все четыре набора видов сохраняются и показываются у игрока")

pl2.post("/appearance", data={"csrf_token": pl2.t, "cond": "chip", "res": "counter", "exh": "line", "hphide": "text", "ini": "num"})
page = party(pl2)
trk, pub = mine(page), page.split("combat-table cb-pub", 1)[1].split("</table>", 1)[0]
ok('class="cond-chip' in trk and "cond-seals" not in trk and "Истощение <b>2</b> / 6: Скорость уменьшена вдвое" in trk, "«Плашки» и «Строкой» — как было")
ok('<span class="cnt-val"><b>2</b> / 3</span>' in trk and "rs-coin" not in trk, "«Счётчик» — как было")
ok('<span class="unknown">скрыто</span>' in pub and "<b>17</b>" in pub and "ini-art" not in pub, "«Словом» и «Число» — как было")

pl2.post("/appearance", data={"csrf_token": pl2.t, "cond": "card", "res": "bar", "exh": "candle", "hphide": "fog", "ini": "medal"})
trk = mine(party(pl2))
ok("помеха на атаки и проверки" in trk and "ещё 3 р." in trk and "недееспособен" in trk, "карта: чем мешает, сколько ещё и «недееспособен» у ошеломлённого")
ok("--m: 3" in trk and "--m: 14" in trk and "rs-bar" not in trk and "flame" in trk, "шкала: по делению на заряд у зелья и «Ки»; свеча горит")
T(op="res_add", name="Наложение рук", max="40", reset="long")
trk = mine(party(pl2))
ok("--m: 40" not in trk and trk.count('class="rs-bar"') == 1 and "width: 100%" in trk.split('class="rs-bar"', 1)[1][:80], "больше двадцати — сплошная полоса вместо делений")
T(op="effects", exhaustion="6")
ok("smoke" in mine(party(pl2)) and "flame" not in mine(party(pl2)), "на шестой ступени свеча гаснет")
pl2.post("/appearance", data={"csrf_token": pl2.t, "exh": "stone", "res": "tile"})
trk = mine(party(pl2))
ok(trk.count('class="ck on"') == 6 and "rs-tile" in trk and "rs-dots" in trk, "камень: шесть трещин; плитки с точками")

pl2.post("/appearance", data={"csrf_token": pl2.t, "cond": "<b>", "res": "rainbow", "exh": "", "hphide": "x", "ini": "d100"})
row = q("SELECT ui_cond, ui_res, ui_ini FROM users WHERE username = 'pl2'")[0]
ok(tuple(row.values()) == ("card", "tile", "medal"), "неизвестный вид не сохраняется")

# кости хитов: больше десяти — один кубик и счётчик
x("UPDATE characters SET data = json_set(data, '$.level', 12) WHERE id = ?", (elara,))
T(op="hd", used="3")
for kind in ("cube", "flask"):
    pl2.post("/appearance", data={"csrf_token": pl2.t, "hitdice": kind})
    trk = mine(party(pl2))
    assert f"counter hdk-pack hdk-{kind}" in trk and 'class="hdk-die' not in trk and "<b>9</b>" in trk.split("hdk-pack", 1)[1].split("</div>", 1)[0], kind
gm_hd = mine(party(gm)).split("hdk-pack", 1)[1].split("</div>", 1)[0]
ok('data-op="hd" data-used="4"' in gm_hd and 'data-op="hd" data-used="2"' in gm_hd, "двенадцать костей — один кубик (колба), «9 / 12», «−» и «+»")
x("UPDATE characters SET data = json_set(data, '$.level', 5) WHERE id = ?", (elara,))
ok(mine(party(pl2)).count('class="hdk-die') == 5, "пять костей — по-прежнему рядом кубиков")

css = Path(A.app.static_folder, "hero-parts.css").read_text(encoding="utf-8")
still = re.search(r"@media \(prefers-reduced-motion: reduce\) \{([^}]*)\{ animation: none; \}", css)
ok(still and ".exv-candle .flame" in still.group(1) and ".hph-fog > i" in still.group(1) and ".exv-candle .flame" in css.split(":root.fx-reduced", 1)[1],
   "при «меньше движения» огонь свечи и туман не двигаются")
print("ALL OK")
