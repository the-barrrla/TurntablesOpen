"""По одной своей записи каждого вида — через настоящие формы сайта. Для test_own_all.py и browser_own_all.py."""
import re
from forge_kit import *  # noqa: F401,F403
from forge_kit import save as forge

cid = seed.cid


def made(r, what):
    ok(r.status_code in (200, 302) and "error" not in (r.get_json(silent=True) or {}), f"создано: {what} ({r.status_code})")


def send(url, **f):
    return gm.post(url, data=dict(f, csrf_token=gm.t))


def ref(sec, name, **kw):
    v = json.loads(gm.get(f"/ref/{sec}/new" + ("?tpl=blank" if sec == "magic" else "")).get_data(as_text=True).split('id="hb-init">', 1)[1].split("</script>", 1)[0])["v"]
    made(send(f"/ref/{sec}/new", data=json.dumps(dict(v, name=name, **kw), ensure_ascii=False)), name)


def spell(name):
    x("INSERT INTO own_spells (data, status, created_at, updated_at) VALUES (?, 'ready', ?, ?)",
      (json.dumps({"name": name, "level": 1, "school": "Воплощение", "desc": "Вода поёт.", "classes": ["bard"]}, ensure_ascii=False), A.now(), A.now()))


REF = {"races": "Озёрники", "feats": "Рыбак", "backgrounds": "Смотритель маяка", "languages": "Речной говор", "weapons": "Острога", "armor": "Кираса из ракушек",
       "gear": "Моток сети", "tools": "Инструменты костореза", "magic": "Жемчужина прилива"}
DESK = {"foes": "Болотный страж", "traps": "Гнилой мостик", "hazards": "Топь", "ills": "Речная лихорадка", "poisons": "Слёзы вдовы", "lycans": "Лис-оборотень",
        "boons": "Поцелуй реки", "tables": "Таверна у брода", "screen": "Наши обычаи", "rules": "Плывём без проверки, если вода спокойна."}
ALL = {"spells": "Песнь прилива", "classes": "Хранитель брода", "subclasses": "Клятва реки", **REF, **DESK}


def fill():
    spell(ALL["spells"])
    c = forge("class", klass(ALL["classes"]), status="draft")
    forge("subclass", dict(F.like_subclass("paladin", "devotion"), name=ALL["subclasses"]))
    for sec, name in REF.items():
        ref(sec, name, desc="Описание для игрока.")
    made(send("/bestiary/new", name=DESK["foes"], ac="13", hp="22", cr="1"), DESK["foes"])
    for kind, id_ in (("trap", "traps"), ("hazard", "hazards")):
        made(send("/screen/trap", id="new", c=cid, kind=kind, name=DESK[id_], text="Доски держат одного.", dc="13", ab="dex", save_dc="12", dmg="2к6", dt="bludg"), DESK[id_])
    aff = f"/campaign/{cid}/afflictions/"
    made(send(aff + "ill", name=DESK["ills"], dc="12", delay="1к4"), DESK["ills"])
    made(send(aff + "own-poison", name=DESK["poisons"], kind="contact", ab="wis", dc="19", dice="2d8", half="1"), DESK["poisons"])
    made(send(aff + "lyc-own", name=DESK["lycans"], beast="лис", ab="dex", score="16", ac="1", dc="13", walk="50", atk1="Укус", dice1="1к6", dt1="колющий", in1="both", immune="1", keen="smell"), DESK["lycans"])
    r = send(f"/campaign/{cid}/boons/act", act="own_save", body=json.dumps({"name": DESK["boons"], "kind": "blessing", "icon": "u-water", "text": "Вода расступается.", "parts": [{"k": "ac", "n": 1}]}, ensure_ascii=False))
    made(r, DESK["boons"])
    made(send(f"/campaign/{cid}/tables/new", name=DESK["tables"], die="6", cat="Город", lo=["1", "4"], hi=["3", "6"], text=["Слухи", "Драка"], act=["", ""], param=["", ""], pcond=["blinded"] * 2, pact=["other"] * 2), DESK["tables"])
    own = lambda kind, sec="", **f: send("/screen/own", c=cid, id="", kind=kind, sec=sec, all="", force="", data=json.dumps([{"key": k, "text": v, "rev": 0} for k, v in f.items()]))
    made(own("sec", title=DESK["screen"], text="Перед бродом бросаем монету."), DESK["screen"])
    made(own("rule", "travel", text=DESK["rules"]), DESK["rules"])
    return c
