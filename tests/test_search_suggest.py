"""Подсказки поиска шапки: до шести совпадений, начинающиеся с запроса — первыми, секретные статьи — только Мастеру."""
from common import client, x, ok, A

GM = client("sugg_gm", admin=True)
PL = client("sugg_pl")

# уникальные названия, чтобы справочные статьи не мешали проверке
for title, secret in [("Zqvx one", 0), ("Zqvx two", 0), ("Zqvx three", 0), ("Secret zqvx", 1)]:
    x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at) VALUES (?, ?, '', '', ?, ?, ?)",
      (title, title.casefold(), secret, A.now(), A.now()))

gm = GM.get("/search/suggest?q=zqvx")
ok(gm.status_code == 200, "подсказки отдаются")
titles = [d["title"] for d in gm.get_json()]
ok(titles == ["Zqvx one", "Zqvx three", "Zqvx two", "Secret zqvx"],
   f"мастер: начинающиеся с запроса первыми, по алфавиту, затем остальные (получено {titles})")
ok(len(GM.get("/search/suggest?q=a").get_json()) <= 6, "подсказок не больше шести")

pl = [d["title"] for d in PL.get("/search/suggest?q=zqvx").get_json()]
ok(pl == ["Zqvx one", "Zqvx three", "Zqvx two"], f"игрок: те же три, без секретной (получено {pl})")

ok([d["title"] for d in GM.get("/search/suggest?q=secret").get_json()] == ["Secret zqvx"],
   "мастер видит секретную статью")
ok(PL.get("/search/suggest?q=secret").get_json() == [], "игрок не получает секретную статью")
ok(GM.get("/search/suggest?q=").get_json() == [], "пустой запрос даёт пустой список")
ok(GM.get("/search/suggest?q=ничего-такого-нет").get_json() == [], "без совпадений — пустой список")
ok(gm.get_json()[0]["href"].startswith("/"), "у подсказки есть адрес перехода")
print("ALL OK")
