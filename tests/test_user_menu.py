"""Меню под именем — только личное (18.12.2026): у Мастера «Аккаунт», «Админка», «Обучение», «Выйти»;
у игрока ещё «Мои заметки» и «Тайные послания». Всё для игры у Мастера — в админке, раздел «Игра».
«Обучение» ведёт на свою страницу (/learn). Вопросы «На решение» — число на кружке с именем и у «Админки»."""
from common import *
import seed  # noqa: F401

gm = client("gm", admin=True, create=False)
pl = client("pl", create=False)
x("UPDATE users SET tutorial_seen=1")
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def menu(h):
    return h.split('class="dropdown um-list"')[1].split("</details>")[0]


h = gm.get("/").get_data(as_text=True)
m = menu(h)
for word in ("Аккаунт", "Админка", "Обучение", "Выйти"):
    ok(word in m, f"у Мастера в меню есть «{word}»")
for word in ("Картинки рас", "Пульт телевизора", "Музыка и звуки", "Таблицы случайностей", "Справочник правил",
             "Заметки игроков", "Тайные послания", "Экскурсия", "Туториал", "Участники"):
    ok(word not in m, f"у Мастера в меню больше нет «{word}»")
ok('href="/rulings"' not in m and 'action="/tutorial/start"' not in m, "у Мастера в меню больше нет «На решение» и кнопки туториала")
ok('class="rul-badge"' not in h, "отдельного значка ⚠ в шапке больше нет")
ok('href="/learn"' in m and h.count('href="/learn"') == m.count('href="/learn"') + h.split('id="welcome-dlg"')[-1].count('href="/learn"') * ('id="welcome-dlg"' in h),
   "«Обучение» — своя страница, и ведёт на неё только меню под именем")
ok('class="um-alert" data-rulings-badge' in h and 'class="um-n" data-rulings-badge' in h, "места для числа вопросов: кружок и «Админка»")
ok(h.count("um-alert") and 'aria-label="На решение: 0" hidden' in h, "вопросов нет — числа не видно")

h = pl.get("/").get_data(as_text=True)
m = menu(h)
for word in ("Аккаунт", "Мои заметки", "Тайные послания", "Обучение", "Выйти"):
    ok(word in m, f"у игрока в меню есть «{word}»")
for word in ("Админка", "Справочник правил", "Экскурсия", "Туториал"):
    ok(word not in m, f"у игрока в меню нет «{word}»")
ok("um-alert" not in h and "data-rulings-badge" not in h, "у игрока нет числа вопросов")
tb = h.split('class="tabbar"')[1].split("</nav>")[0]
ok('class="menu tb-more"' in tb and "/ref" in tb and "3D-галерея" in tb, "у игрока на телефоне: «Ещё» — справочник и 3D")

# два вопроса «На решение» — число на кружке и у «Админки», золотая плитка в админке
for _ in range(2):
    x("INSERT INTO rulings (campaign_id, character_id, user_id, kind, mode, place, items, status, created_at)"
      " VALUES (?, ?, NULL, 'sheet', 'a', 'Лист героя', '[]', 'pending', '2026-12-18 10:00:00')", (cid, torin))
h = gm.get("/").get_data(as_text=True)
import re  # noqa: E402
ok(len(re.findall(r'data-rulings-badge[^>]*aria-label="На решение: 2"[^>]*><b>2</b>', h)) == 2, "число 2 на кружке и у «Админки»")
a = gm.get("/admin").get_data(as_text=True)
ok("<h1>Админка</h1>" in a and 'href="#adm-game"' in a, "страница называется «Админка», первый раздел — «Игра»")
game = a.split('id="adm-game"')[1].split("</section>")[0]
for path, word in (("/rulings", "На решение · 2"), ("/notes", "Заметки игроков"), ("/messages", "Тайные послания"),
                   ("/tables", "Таблицы случайностей"), ("/tv/remote", "Пульт телевизора"), ("/admin/art", "Картинки рас и классов")):
    ok(word in game and f'href="{path}"' in game, f"в разделе «Игра» есть «{word}» ({path})")
ok('class="gp-tile need"' in game, "плитка «На решение» выделена, пока есть вопросы")
for path in ("/rulings", "/notes", "/admin/art"):
    ok(gm.get(path).status_code == 200, f"{path} открывается")
print("ALL OK")
