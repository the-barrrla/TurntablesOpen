"""Раздел 12 (R25): статблоки спутников и призванных существ в листе героя — с числами по листу; умения — краткой
строкой с раскрываемым полным описанием, книгой-источником и типом активации."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import classes_data as C
from turntables import companions as K
from turntables import dnd_data as D

gm = seed.gm
pl2 = client("pl2")
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
sid = lambda en: D.spell_by_en(en)["id"]      # noqa: E731


def comp(**data):
    data = dict({"abilities_base": {"str": 10, "dex": 14, "con": 14, "int": 18, "wis": 16, "cha": 14}}, **data)
    return {i["key"]: i for i in K.for_hero(D.compute(data), data)}


def prop(sb, name):
    return dict(sb["props"]).get(name, "")


# --- стальной защитник: КД, хиты и атака — по уровню, ИНТ и бонусу мастерства
c = comp(**{"class": "artificer", "subclass": "battlesmith", "level": 5})
sb = c["steel-defender"]["sb"]
ok(sb["ac"] == 15 and sb["hp"] == 2 + 4 + 25 and sb["hd"] == "5к8" and prop(sb, "Спасброски") == "ЛОВ +4, ТЕЛ +5",
   "стальной защитник 5 ур.: КД 15, хиты 2 + ИНТ + 5 × уровень, спасброски с бонусом мастерства")
ok("+7 к попаданию" in sb["actions"][0]["l"] and "1к8 +3" in sb["actions"][0]["l"], "атака защитника — с бонусом атаки заклинанием героя")
sb = comp(**{"class": "artificer", "subclass": "battlesmith", "level": 15})["steel-defender"]["sb"]
ok(sb["ac"] == 17 and "1к4 +4" in sb["reactions"][0]["l"], "с 15 уровня: +2 к КД и урон «Отражением атаки»")
ok("steel-defender" not in comp(**{"class": "artificer", "subclass": "battlesmith", "level": 2}), "до 3 уровня защитника нет")

# --- пушка, гомункул
sb = comp(**{"class": "artificer", "subclass": "artillerist", "level": 9})["eldritch-cannon"]["sb"]
ok(sb["ac"] == 18 and sb["hp"] == 45 and "3к8" in sb["actions"][0]["l"] and any("Взрыв" in a["n"] for a in sb["actions"]),
   "волшебная пушка 9 ур.: 5 × уровень хитов, урон 3к8, взрыв")
c = comp(**{"class": "artificer", "level": 6, "infusions": ["homunculus"]})
ok(c["homunculus"]["sb"]["hp"] == 1 + 4 + 6 and "homunculus" not in comp(**{"class": "artificer", "level": 6}),
   "слуга-гомункул — только с выученной инфузией")

# --- следопыт: зверь из бестиария, первичный спутник, дрейк
c = comp(**{"class": "ranger", "subclass": "beastmaster", "level": 5})
ok(c["ranger-companion"]["sb"] is None and "20 (4 × уровень" in c["ranger-companion"]["note"]
   and any(f["ref"] == "wolf" for f in c["ranger-companion"]["forms"]), "спутник следопыта: правила прибавок и звери бестиария")
c = comp(**{"class": "ranger", "subclass": "beastmaster", "level": 5, "choices": {"tce_ranger": ["primal_companion"], "primal_companion": ["sky"]}})
ok(list(c) == ["primal-sky"] and c["primal-sky"]["sb"]["hp"] == 24 and c["primal-sky"]["sb"]["ac"] == 16, "первичный спутник: выбранный зверь неба")
c = comp(**{"class": "ranger", "subclass": "beastmaster", "level": 5, "choices": {"tce_ranger": ["primal_companion"]}})
ok(set(c) == {"primal-land", "primal-sea", "primal-sky"}, "вид первичного спутника не выбран — показаны все три")
sb = comp(**{"class": "ranger", "subclass": "drakewarden", "level": 7, "choices": {"drake_type": ["fire"]}})["drake"]["sb"]
ok(sb["ac"] == 17 and sb["hp"] == 40 and "летая" in sb["speed"] and "огонь" in prop(sb, "Иммунитет к урону") and "(огонь)" in sb["actions"][0]["l"],
   "дрейк 7 ур.: полёт, стихия — иммунитет и урон укуса")

# --- друид, воин, чародей
ok(comp(**{"class": "druid", "subclass": "wildfire", "level": 4})["wildfire-spirit"]["sb"]["hp"] == 25, "дух дикого огня: 5 + 5 × уровень")
ok(comp(**{"class": "fighter", "subclass": "echo_knight", "level": 5})["echo"]["sb"]["ac"] == 17, "эхо: КД 14 + бонус мастерства")
c = comp(**{"class": "sorcerer", "subclass": "shadow", "level": 8})
ok(c["hound"]["forms"][0]["ref"] == "dire-wolf" and "4 временными" in c["hound"]["note"], "гончая дурного знамения: лютый волк с половиной уровня временных хитов")

# --- заклинания: фамильяр (у Договора цепи — особые формы), призывы
c = comp(**{"class": "warlock", "level": 9, "choices": {"pact": ["chain"]}, "spell_ids": [sid("Summon Fey")]})
ok({"imp", "pseudodragon", "quasit", "sprite", "owl"} <= {f["ref"] for f in c["familiar"]["forms"]}, "фамильяр Договора цепи: бес, псевдодракон, квазит, спрайт")
ok(c["summon-fey"]["sb"]["ac"] == "12 + кр." and c["summon-fey"]["sb"]["bonus"], "дух феи: КД и хиты — формулой от круга, бонусное действие")
c = comp(**{"class": "wizard", "level": 9, "spell_ids": [sid("Find Familiar"), sid("Animate Dead")], "prepared_ids": [sid("Animate Dead")]})
ok("imp" not in {f["ref"] for f in c["familiar"]["forms"]} and [f["ref"] for f in c["animate-dead"]["forms"]] == ["skeleton", "zombie"],
   "обычный фамильяр — без форм договора; «Восставший труп» — скелет и зомби")
ok(all(K.summon(s, K._ctx(D.compute({"class": "wizard", "level": 9}))) for s in K.SUMMON_SPELLS), "у каждого заклинания призыва есть статблок духа")
c = comp(**{"class": "paladin", "level": 13, "spell_ids": [sid("Find Steed"), sid("Find Greater Steed")]})
ok([f["ref"] for f in c["find-steed"]["forms"]] == list(K.STEEDS) and {"griffon", "pegasus"} <= {f["ref"] for f in c["find-greater-steed"]["forms"]},
   "«Поиск скакуна» и «Поиск высшего скакуна» — облики скакуна из бестиария")
ok(comp(**{"class": "fighter", "level": 5}) == {}, "у героя без спутников блока нет")

# --- лист: карточки и статблок из бестиария только для своего героя
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps({"race": "human", "class": "warlock", "level": 9, "choices": {"pact": ["chain"]},
                                                              "abilities_base": {"cha": 18}, "spell_ids": [sid("Summon Fey")]}), hero))
html = gm.get(f"/character/{hero}").get_data(as_text=True)
ok('id="companions"' in html and "Дух феи" in html and f"/character/{hero}/companion/imp" in html, "лист: блок спутников со статблоком и формами фамильяра")
r = gm.get(f"/character/{hero}/companion/imp")
ok(r.status_code == 200 and "Бес" in r.get_data(as_text=True) and "Опасность" in r.get_data(as_text=True), "статблок формы фамильяра открывается из листа")
ok(gm.get(f"/character/{hero}/companion/aboleth").status_code == 404, "существо не из списка героя не открывается")
ok(pl2.get(f"/character/{hero}/companion/imp").status_code == 404, "чужой игрок статблок не видит")
# --- ссылка на существо из описания заклинания: игрок видит своего фамильяра и призванных, остальной бестиарий закрыт
pl = client("pl", create=False)
r = pl.get("/bestiary/m/srd:imp")
page = r.get_data(as_text=True)
ok(r.status_code == 200 and "Существо вашего героя" in page and "Фамильяр" in page and f"/character/{hero}#companions" in page and "Добавить в бой" not in page,
   "свой игрок: статблок беса — форма фамильяра его героя, без кнопок Мастера")
ok(pl.get("/bestiary/m/srd:aboleth").status_code == 403 and pl.get("/bestiary/m/srd:zombie").status_code == 403, "существо не из списка героя — по-прежнему только Мастеру")
ok(pl2.get("/bestiary/m/srd:imp").status_code == 403, "чужой игрок того же беса не видит")
r = gm.get("/bestiary/m/srd:imp")
ok(r.status_code == 200 and "Сделать своего на основе" in r.get_data(as_text=True) and "Существо вашего героя" not in r.get_data(as_text=True), "Мастер — обычная страница бестиария")

# --- умения: краткая строка, книга, активация
calc = D.compute({"class": "barbarian", "subclass": "berserker", "level": 3})
cards = {f[1]: C.feature_card("barbarian", calc["subclass"], f) for f in C.features_up_to("barbarian", "berserker", 3)}
rage = cards["Ярость"]
ok(rage["brief"] and len(rage["brief"]) < len(rage["desc"]) and rage["src"] == "PHB" and rage["act"] == "бонусное действие",
   "«Ярость»: краткая строка короче полного текста, книга и тип активации")
ok(cards["Защита без доспехов"]["act"] == "пассивное" and cards["Бешенство"]["is_sub"], "пассивное умение и умение подкласса отмечены")
calc = D.compute({"class": "artificer", "subclass": "armorer", "level": 3})
ok(all(C.feature_card("artificer", calc["subclass"], f)["src"] == "TCoE" for f in C.features_up_to("artificer", "armorer", 3)),
   "источник умений изобретателя — Tasha's Cauldron of Everything")
every = [(c, None, f[0], f[1]) for c, fs in C.FEATURES.items() for f in fs] + [(c, s["id"], f[0], f[1]) for c, subs in C.subclasses_data.SUBCLASSES.items() for s in subs for f in s["features"]]
ok(len(every) >= 766 and all(C.BRIEF.get(k) for k in every), f"краткая строка есть у всех {len(every)} умений классов и подклассов")
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps({"race": "human", "class": "barbarian", "subclass": "berserker", "level": 3}), hero))
html = gm.get(f"/character/{hero}").get_data(as_text=True)
ok('class="feat-brief' in html and "Полное описание" in html and 'class="src-tag"' in html and "act-tag" in html,
   "лист: умение — краткой строкой с раскрываемым полным описанием и источником")
print("ALL OK: спутники и краткие умения")
print("ALL OK")
