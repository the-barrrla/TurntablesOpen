"""Сводная таблица отряда у Мастера (F-041): в столбце «КД» — тот же КД, что на листе героя, с доспехом, щитом и эффектами."""
import re

from common import *
import seed  # noqa: F401

gm = client("gm", admin=True, create=False)
cid = seed.cid
heroes = q("SELECT id, name FROM characters WHERE campaign_id = ? ORDER BY id", (cid,))


def table_ac(html):
    """{имя героя: текст ячейки «КД»} из сводной таблицы."""
    body = html[html.index('id="summary"'):]
    body = body[:body.index("</table>")]
    head = re.findall(r"<th[^>]*>(.*?)</th>", body[:body.index("</thead>")], re.S)
    col = [re.sub(r"<[^>]+>", "", h).strip() for h in head].index("КД")
    out = {}
    for row in re.findall(r"<tr class=\"status-[^\"]*\">(.*?)</tr>", body, re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        name = re.search(r"<b>([^<]+)</b>", cells[0]).group(1)
        out[name] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cells[col])).strip()
    return out


def sheet_ac(chid):
    with A.app.test_request_context():
        return A.character_ac(A.get_character(chid))["value"]


got = table_ac(gm.get(f"/campaign/{cid}/party").get_data(as_text=True))
want = {h["name"]: str(sheet_ac(h["id"])) for h in heroes}
ok(got and all(got[n].split()[0] == want[n] for n in want), f"в таблице тот же КД, что на листе: {got} против {want}")
ok(all(v != "—" for v in got.values()), "прочерков в столбце «КД» нет")

# щит от заклинания на герое — число в таблице меняется вместе с листом
torin = heroes[0]["id"]
before = int(sheet_ac(torin))
with A.app.test_request_context():
    st = A.load_char_state(torin)
    st.setdefault("ac_effects", []).append({"key": "custom", "label": "Проверка", "value": 2, "source": ""})
    A.save_char_state(torin, st)
    A.get_db().commit()
after = int(sheet_ac(torin))
got = table_ac(gm.get(f"/campaign/{cid}/party").get_data(as_text=True))
ok(after == before + 2 and got[heroes[0]["name"]].split()[0] == str(after), f"эффект на КД виден и в таблице: было {before}, стало {got[heroes[0]['name']]}")
print("ALL OK")
