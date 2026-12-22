"""Ссылки на другие заклинания в описаниях: «рассеиванием магии [dispel magic]» ведут на страницу заклинания,
английское название в скобках остаётся; книга — сокращением, полное название при наведении."""
from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import dnd_data as D

gm = seed.gm
refs = [(t, sp["id"]) for s in D.SPELLS for f in ("desc", "higher") for t, sp in D.spell_refs(s[f]) if sp]
ok(len(refs) >= 80 and all(t.endswith("]") and "[" in t for t, _ in refs), f"в описаниях {len(refs)} ссылок на заклинания, у каждой — английское в скобках")
parts = D.spell_refs(D.SPELLS_BY_ID["forcecage"]["desc"])
ok(("рассеиванием магии [dispel magic]", "dispel-magic") in [(t, sp["id"]) for t, sp in parts if sp]
   and "".join(t for t, _ in parts) == D.SPELLS_BY_ID["forcecage"]["desc"], "склонённое название целиком в ссылке, текст не теряется")
ok(not any(sp for t, sp in D.spell_refs("Призывает [zombie] и [lich].")), "скобки с существами — не ссылки на заклинания")
page = gm.get("/spell/forcecage").get_data(as_text=True)
ok('href="/ref/spells/dispel-magic"' in page and "рассеиванием магии [dispel magic]</a>" in page, "страница заклинания: ссылка работает")
ok('<abbr class="spell-book" title="Player&#39;s Handbook (2014)">PHB</abbr>' in page, "книга сокращением, полное название при наведении")
ok(gm.get("/spell/dispel-magic").status_code == 200 and gm.get("/spell/net-takogo").status_code == 404, "ссылка ведёт на существующую страницу")
# существа: ссылка в бестиарий; игроку — страница «только Мастеру»
mon = [(t, o["id"]) for s in D.SPELLS for f in ("desc", "higher") for t, k, o in D.desc_refs(s[f]) if k == "monster"]
ok(len(mon) >= 30 and ("зомби [zombie]", "zombie") in mon, f"в описаниях {len(mon)} ссылок на существ бестиария")
page = gm.get("/spell/animate-dead").get_data(as_text=True)
ok('href="/bestiary/m/srd:zombie"' in page, "ссылка на существо ведёт в бестиарий")
pl = client("pl", create=False)
r = pl.get("/bestiary/m/srd:zombie")
ok(r.status_code == 403 and "только Мастеру" in r.get_data(as_text=True) and "Зомби" in r.get_data(as_text=True), "игроку — понятная страница: бестиарий только для Мастера")
ok(gm.get("/bestiary/m/srd:zombie").status_code == 200, "Мастер видит существо")
# правки карточек: списки, лишние надписи и первый абзац Acquisitions Incorporated
rd = D.SPELLS_BY_ID["raise-dead"]["desc"]
ok("•" not in rd and "- воскрешение [resurrection]" in rd and 'href="/ref/spells/resurrection"' in gm.get("/spell/raise-dead").get_data(as_text=True),
   "«Заклинания, возвращающие к жизни» — вертикальный список со ссылками и английскими названиями")
ok(all("Путешествие в другие миры" not in D.SPELLS_BY_ID[i]["desc"] for i in ("teleport", "teleportation-circle"))
   and "сформулированы неоднозначно" not in D.SPELLS_BY_ID["clairvoyance"]["desc"], "лишние надписи убраны")
ok(all("Джим" not in D.SPELLS_BY_ID[i]["desc"].split(chr(10) * 2)[0] for i in ("gift-of-gab", "jims-glowing-coin", "jims-magic-missile")),
   "у заклинаний Джима нет первого художественного абзаца")
AI = [s for s in D.SPELLS if s["book_id"] == "ai"]
ok(len(AI) == 7 and not any(w in s["desc"] + s["higher"] for s in AI for w in
                            ("авторских отчислений", "франшиз", "Acquisitions", "Волнат", "Омин", "безглютеновых", "осьминога", "трудовые договоры")),
   "Acquisitions Incorporated: без франшиз, отчислений, цитат и шуток")
ok(all(D.SPELLS_BY_ID[i]["material"].startswith(f"монеты на {gp} зм, расходуемые заклинанием") and "М" in D.SPELLS_BY_ID[i]["components"]
       for i, gp in (("gift-of-gab", 2), ("jims-glowing-coin", 2), ("jims-magic-missile", 1))),
   "плата золотом — материальный компонент «монеты на N зм, расходуемые заклинанием»")
ALIEN = ("Катберт", "Морадин", "Диспатер", "Медный город", "Медном городе", "Торил", "Кринн", "Эберрон", "Путешествие в другие миры",
         "Димир", "Финик", "Волнат")
ok(not [(s["id"], w) for s in D.SPELLS for w in ALIEN if w in s["desc"] + s["higher"]],
   "без чужих миров, богов и подписей: Равника, Торил, Кринн, Эберрон, Катберт, Морадин, Медный город, Диспатер")
ok("например, Тор известен своим молотом" in D.SPELLS_BY_ID["spiritual-weapon"]["desc"]
   and "Этого заговора нет в списках классов: взять его можно только с разрешения Мастера." in D.SPELLS_BY_ID["encode-thoughts"]["desc"]
   and "дворец архидьявола в Девяти Преисподних" in D.SPELLS_BY_ID["plane-shift"]["desc"],
   "Тор с молотом остался примером, «Кодировка мыслей» — с разрешения Мастера, «Уход в иной мир» — без имён")
print("ALL OK")
