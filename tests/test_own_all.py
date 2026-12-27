"""«Всё своё» (/ref/own, turntables/own_all.py): в списке есть запись каждого вида, созданная через его форму; имя и кнопка
открываются; черновики и предложения игроков помечены; чужая учебная кампания не видна; страница — только Мастеру."""
from own_kit import *  # noqa: F401,F403
from turntables import own_all

pl = client("pl", create=False)
page = lambda: gm.get("/ref/own").get_data(as_text=True)          # noqa: E731


def rows(html):
    """{вид: [(имя, адрес, метка)]} и {вид: (адрес кнопки, подпись)}."""
    items, new = {}, {}
    for id_, body in re.findall(r'<li class="oa-row[^"]*" id="(\w+)">(.*?)</li>\s*(?=<li class="oa-row|</ul>\s*</section>)', html, re.S):
        items[id_] = [(re.sub(r"\s*<.*", "", t, flags=re.S).strip(), u.replace("&amp;", "&"), (re.findall(r'hb-mark[^>]*>([^<]+)', t) or [""])[0])
                      for u, t in re.findall(r'<a class="chip" href="([^"]+)">(.*?)</a>', body, re.S)]
        b = re.search(r'oa-new" href="([^"]+)">.*?</svg> ([^<]+)</a>', body, re.S)
        new[id_] = (b[1].replace("&amp;", "&"), b[2]) if b else None
    return items, new


ok(pl.get("/ref/own").status_code in (302, 403) and "/ref/own" not in pl.get("/ref").get_data(as_text=True), "страница и плитка — только Мастеру")
ok("/ref/own" in gm.get("/ref").get_data(as_text=True) and "/ref/own#races" in gm.get("/ref/races").get_data(as_text=True), "плитка на главной справочника и кнопка в разделе")
items, new = rows(page())
ok(set(items) == set(own_all.NEW) == set(ALL) and not any(items.values()), f"виды — все из словаря названий, пока пусто: {set(own_all.NEW) ^ set(items)}")
ok({k: v and v[1] for k, v in new.items()} == own_all.NEW, "кнопка у каждого вида, подпись — из словаря")
for k, (u, _) in new.items():
    ok(gm.get(u.split("#")[0]).status_code == 200, f"кнопка «{own_all.NEW[k]}» открывается")

fill()
items, new = rows(page())
for k, name in ALL.items():
    got = items[k]
    ok([n for n, _, _ in got] == [name], f"{k}: {got}")
    ok(gm.get(got[0][1].split("#")[0]).status_code == 200, f"{k}: ссылка с имени открывается")
ok(items["classes"][0][2] == "черновик" and items["subclasses"][0][2] == "", "черновик помечен, готовое — без метки")
ok(gm.get("/ref/own").status_code == 200 and "Рунный" not in page(), "книжное и homebrew сайта сюда не попадают")

# ---- предложение игрока, вторая кампания, чужая учебная
x("INSERT INTO own_spells (data, status, created_at, updated_at) VALUES (?, 'draft', ?, ?)", (json.dumps({"name": "Искра", "level": 0, "offer": "pending", "by": 2, "by_name": "pl"}, ensure_ascii=False), A.now(), A.now()))
ok(("Искра", "ждёт Мастера") in [(n, s) for n, _, s in rows(page())[0]["spells"]], "предложенное игроком — «ждёт Мастера»")
if not q("SELECT 1 FROM campaigns WHERE id != ? AND sandbox_user IS NULL", (cid,)):
    x("INSERT INTO campaigns (number, name, status, created_at) VALUES (9, 'Вторая', 'finished', ?)", (A.now(),))
two = q("SELECT id, name FROM campaigns WHERE id != ? AND sandbox_user IS NULL LIMIT 1", (cid,))[0]
x("INSERT INTO affliction_own (campaign_id, kind, name, data, created_at) VALUES (?, 'ill', 'Зимний кашель', '{}', ?)", (two["id"], A.now()))
html = page()
ok("Зимний кашель" in html and re.search(r"Зимний кашель <small class=\"muted\">" + re.escape(two["name"]), html), "запись другой кампании — с её названием")
u = next(u for n, u, _ in rows(html)[0]["ills"] if n == "Зимний кашель")
ok(u.startswith(f"/campaign/{two['id']}") and "#aff=own-ill:" in u, "и ведёт в неё")
x("INSERT INTO campaigns (name, status, sandbox_user, created_at) SELECT 'Учебная', 'current', id, ? FROM users WHERE username = 'pl'", (A.now(),))
sand = q("SELECT id FROM campaigns WHERE name = 'Учебная'")[0]["id"]
x("INSERT INTO affliction_own (campaign_id, kind, name, data, created_at) VALUES (?, 'ill', 'Учебная хворь', '{}', ?)", (sand, A.now()))
ok("Учебная хворь" not in page(), "чужая учебная кампания не видна")
for i in range(14):
    spell(f"Заклинание {i:02}")
html = page()
ok("<summary>Ещё 4</summary>" in html and 'class="oa-n">16<' in html, "длинный список: двенадцать сразу, остальные под «Ещё»")
print("ALL OK")
