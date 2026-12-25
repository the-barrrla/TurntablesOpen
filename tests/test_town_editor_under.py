"""Редактор города открывается и после постройки «Ходов под городом» (F-111). План ходов записан за городом как
«<карта>:under», а редактор у каждого плана города читал номер дома — и падал с ошибкой 500 насовсем, пока ходы существуют."""
import gzip
import io

from vtt_util import *
import seed  # noqa: F401
from plan_util import make, send, town

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
NEW = f"/campaign/{cid}/plan"
MAKE = "TOWN.make({size: 'town', seed: 3, water: 'river', wall: 1, castle: 1})"
w = town(MAKE)
inn = next(b["i"] for b in w["b"] if b["k"] == "tavern")
data = {"csrf_token": gm.t, "title": "Трибор", "style": "color", "places": "[]", "known": "[]"}
mid = gm.post(f"/campaign/{cid}/town", data={**data, "town": (io.BytesIO(gzip.compress(json.dumps(w, ensure_ascii=False).encode())), "t.town")}, headers=FETCH, content_type="multipart/form-data").get_json()["mid"]
EDIT = f"/map/{mid}/town"


def opens(url, c=gm):
    """Код ответа; в проверках ошибка сервера приходит исключением."""
    try:
        return c.get(url).status_code
    except Exception as e:          # noqa: BLE001
        return f"{type(e).__name__}: {e}"


def top():
    return json.loads(gm.get(EDIT).get_data(as_text=True).split("data-tm-cfg>")[1].split("</script>")[0])["top"]


ok(opens(EDIT) == 200 and top() == 0, "до постройки редактор города открывается, домов с планом нет")

# ---------- ходы под городом ----------
SETUP = f"PLAN.TOWNS['{mid}'] = {{w: {MAKE}, title: 'Трибор', names: {{}}}}"
plan, F = make(f"({SETUP}, PLAN.sewer({{seed: 16, town: '{mid}', size: 'small', depth: 'deep'}}))")
j = send(gm, NEW, plan, F, title="Под городом: Трибор", heroes="4", level="3", house=f"{mid}:under").get_json()
ok(j["ok"] and q("SELECT house FROM map_plans WHERE id = ?", (j["pid"],))[0]["house"] == f"{mid}:under", "ходы под городом построены и записаны за городом")
ok(opens(EDIT) == 200, f"«Изменить город» открывает редактор и после постройки ходов: {opens(EDIT)}")
ok(opens(f"{EDIT}?house={inn}") == 200, f"«Изменить» в карточке дома — тоже: {opens(f'{EDIT}?house={inn}')}")
ok(top() == 0, "ходы — не дом: номер дома с планом остался нулевым")
ok(opens(f"/campaign/{cid}/map?m={mid}") == 200 and opens(f"/map/{mid}/town.json") == 200 and opens(f"/map/{mid}/under") == 302, "карта города, её файл и сами ходы открываются как прежде")
ok(opens(EDIT, pl) in (302, 403), "игроку редактор города не открыть")

# ---------- дом с планом изнутри по-прежнему считается ----------
plan, F = make(f"PLAN.house({{site: PLAN.siteOf({MAKE}, {inn}), seed: 5, floors: 1}})")
j = send(gm, NEW, plan, F, title="Пьяный грифон", heroes="4", level="3", house=f"{mid}:{inn}").get_json()
ok(j["ok"] and opens(EDIT) == 200 and top() == inn, f"дом с планом изнутри свой номер новому дому не отдаст: {top()} (дом {inn})")
print("ALL OK")
