"""Умения в файле Long Story Short и в печатном листе (turntables/lss_skills.py): группы, пересказы, счётчики, выбор галочками,
свои строки; «Обновить из LSS» не принимает то, что сайт записал сам, за новое."""
import html
import io
import json
import re
from common import *
import seed
from turntables import lss_skills as S

pl, pl2, gm = client("pl"), client("pl2"), seed.gm
AB = {"str": 10, "dex": 14, "con": 12, "int": 10, "wis": 12, "cha": 16}
bard = seed.char("Певец", seed.uid["pl"], {"class": "bard", "subclass": "eloquence", "race": "tiefling", "level": 5, "feats": ["lucky"], "abilities_base": AB})


def lss(cid, c=pl):
    r = c.get(f"/character/{cid}/export/lss")
    data = json.loads(json.loads(r.get_data(as_text=True))[0]["data"])
    r.close()
    return data


def rows(d):
    """Раздел умений: ("p", текст, жирное, подчёркнуто) и ("r", запись счётчика)."""
    out = []
    for n in d["text"]["traits"]["value"]["data"]["content"]:
        if n["type"] == "resource":
            out.append(("r", d["resources"][n["attrs"]["id"]]))
        else:
            parts = n.get("content") or []
            marks = {m["type"] for t in parts for m in t.get("marks") or []}
            out.append(("p", "".join(t["text"] for t in parts), next((t["text"] for t in parts if t.get("marks")), ""), "underline" in marks))
    return out


def picks(cid, c=pl, **kw):
    return c.post(f"/character/{cid}/skills", data={"csrf_token": c.t, "picks": json.dumps(kw, ensure_ascii=False)})


# --- файл LSS ---
d = lss(bard)
rs = rows(d)
text = [r[1] for r in rs if r[0] == "p"]
ok([r[1] for r in rs if r[0] == "p" and r[3]] == ["Классовые способности:", "Способности коллегии (Коллегия красноречия):", "Раса (Тифлинг):", "Черты:"], "группы: класс, подкласс, раса, черты")
ok("ИСПОЛЬЗОВАНИЕ ЗАКЛИНАНИЙ - от Харизмы, Сл 15, атака +7" in text, "«Использование заклинаний» — с Сл и атакой")
i = next(n for n, r in enumerate(rs) if r[0] == "p" and r[1].startswith("ВДОХНОВЕНИЕ БАРДА - "))
ok(rs[i][2] == "ВДОХНОВЕНИЕ БАРДА" and "к8" in rs[i][1] and "раз" not in rs[i][1].split("минут")[-1], f"название жирным капсом, число героя, «сколько раз» не повторяется ({rs[i][1]})")
c = rs[i + 1][1]
ok(rs[i + 1][0] == "r" and c["name"] == "Вдохновение барда" and c["max"] == c["current"] == 4 and c["isShortRest"] and c["isLongRest"] and c["location"] == "traits",
   f"счётчик — сразу под умением, полный, короткий отдых ({c})")
hell = [r[1]["name"] for r in rs if r[0] == "r"]
ok("Адское возмездие" in hell and "Тьма" in hell and "Очки удачи" in hell, f"счётчики расы и черты ({hell})")
ok(not any(t.startswith("КОЛЛЕГИЯ БАРДОВ") for t in text), "служебная строка «выбор коллегии» выключена")
ok(len({r[1]["id"] for r in rs if r[0] == "r"}) == len(hell), "у счётчиков разные номера")

# --- галочки и свои строки ---
page = pl.get(f"/character/{bard}/skills").get_data(as_text=True)
ids = {html.unescape(n): html.unescape(k) for k, n in re.findall(r'data-hsk-row="([^"]+)">.*?<b>([^<]+)</b>', page, re.S)}
ok({"Вдохновение барда", "Коллегия бардов", "Везунчик"} <= set(ids) and "data-brief-edit" not in page, "страница «Умения»: список, без карандаша у игрока")
ok("data-brief-edit" in gm.get(f"/character/{bard}/skills").get_data(as_text=True), "у Мастера — с карандашом")
ok(picks(bard, off=[ids["Песнь отдыха"]], on=[ids["Коллегия бардов"]], noc=[ids["Вдохновение барда"]], own="ДАР ФЕИ - раз в день вопрос озеру\nпросто строка").get_json() == {"ok": True}, "выбор сохраняется")
rs = rows(lss(bard))
text = [r[1] for r in rs if r[0] == "p"]
ok(not any(t.startswith("ПЕСНЬ ОТДЫХА") for t in text) and any(t.startswith("КОЛЛЕГИЯ БАРДОВ") for t in text), "снятое ушло, включённое появилось")
b = next(t for t in text if t.startswith("ВДОХНОВЕНИЕ БАРДА"))
ok("4 раза за короткий отдых" in b and "Вдохновение барда" not in [r[1]["name"] for r in rs if r[0] == "r"], f"без счётчика «сколько раз» остаётся словами ({b})")
ok(text[-2:] == ["ДАР ФЕИ - раз в день вопрос озеру", "просто строка"] and rs[-2][2] == "ДАР ФЕИ", "свои строки — в конце")
ok(picks(bard, c=pl2, off=[]).status_code == 403 and pl2.get(f"/character/{bard}/skills").status_code == 403, "чужому герою — 403")
ok(pl.post(f"/character/{bard}/skills", data={"csrf_token": pl.t, "picks": "мусор"}).status_code == 400, "мусор вместо выбора — 400")
ok(picks(bard, off="строка", own=5, zzz=1).status_code == 200 and S.clean_picks({"off": "x", "own": 5})["off"] == [], "кривые поля не ломают")
picks(bard, off=[ids["Песнь отдыха"]], own="ДАР ФЕИ - раз в день вопрос озеру")

# --- печатный лист: то же самое ---
pr = pl.get(f"/character/{bard}/print").get_data(as_text=True)
src = pr.split('<div id="flow-src"')[1]
ok('<h4 class="sl-h">Способности коллегии (Коллегия красноречия)</h4>' in src and "<b>Использование заклинаний</b> От Харизмы, Сл 15, атака +7" in src, "печать: группы и пересказы")
ins = re.search(r"<b>Вдохновение барда</b>.*?</div>", src, re.S).group(0)
ok(ins.count('class="dot ') == 4 and "короткий отдых" in ins, "печать: счётчик кружками под умением")
ok("Песнь отдыха" not in src and "ДАР ФЕИ - раз в день вопрос озеру" in src, "печать: тот же выбор и свои строки")
ok(f"/character/{bard}/skills" in pr, "печать: ссылка «какие умения печатать»")
pal = seed.char("Исцелитель", seed.uid["pl"], {"class": "paladin", "subclass": "devotion", "race": "human", "subrace": "standard", "level": 20, "abilities_base": AB})
src = pl.get(f"/character/{pal}/print").get_data(as_text=True).split('<div id="flow-src"')[1]
lay = re.search(r"<b>Наложение рук</b>.*?</div>", src, re.S).group(0)
ok("из 100" in lay and 'class="dot ' not in lay, "печать: большой запас — «____ из 100», не сотня кружков")
pd = lss(pal)
ok("Наложение рук" not in json.dumps(pd["resources"], ensure_ascii=False) and any("100 хитов" in r[1] for r in rows(pd) if r[0] == "p"), "LSS: запас 100 счётчиком не влезает — остаётся словами")

# --- «Обновить из LSS»: свой же файл — без новостей ---
for cid, nm in ((bard, "бард со своей строкой"), (pal, "паладин 20 уровня")):
    raw = pl.get(f"/character/{cid}/export/lss")
    body = raw.get_data()
    raw.close()
    p = pl.post(f"/character/{cid}/update-lss", data={"csrf_token": pl.t, "file": (io.BytesIO(body), "x.json")}, content_type="multipart/form-data").get_data(as_text=True)
    keys = re.findall(r'name="take" value="([^"]*)"', p)
    ok(not any("features" in k or "feat" in k for k in keys), f"обновление из своего файла не предлагает умения ({nm}: {keys})")
ok(S.is_group_title("Классовые способности:") and S.is_group_title("Раса (Эльф, Высший эльф):") and not S.is_group_title("Просто текст:"), "заголовки групп узнаются")
ok(S.caps_title("БОЖЕСТВЕННЫЙ КАНАЛ: СИЯНИЕ РАССВЕТА - действием") == "БОЖЕСТВЕННЫЙ КАНАЛ: СИЯНИЕ РАССВЕТА" and S.caps_title("Обычная строка - текст") is None, "строка капсом узнаётся")

# --- повторные умения не двоятся; герой удалён — выбор тоже ---
war = seed.char("Рубака", seed.uid["pl"], {"class": "fighter", "subclass": "battlemaster", "race": "dragonborn", "level": 20, "abilities_base": AB,
                                           "choices": {"maneuver": ["riposte", "parry"]}})
t = [r[1] for r in rows(lss(war)) if r[0] == "p"]
ok(sum(x.startswith("ДОПОЛНИТЕЛЬНАЯ АТАКА") for x in t) == 1 and any(x.startswith("ОТВЕТНЫЙ УДАР - ") for x in t), "«Дополнительная атака» одна, приёмы — строками")
x("DELETE FROM characters WHERE id = ?", (bard,))
ok(not q("SELECT 1 FROM lss_picks WHERE char_id = ?", (bard,)), "с героем уходит и выбор")
print("ALL OK")
