from common import A, client, ok, q, tok, x


def html(response):
    return response.get_data(as_text=True)


gm = A.app.test_client()
second = A.app.test_client()
start = gm.get("/", follow_redirects=True)
ok(start.request.path == "/register" and "Добро&nbsp;пожаловать, Мастер!" in html(start)
   and "Turntables" in html(start), "пустая база открывает регистрацию Мастера")
second_token = tok(html(second.get("/register")))
credentials = {"username": "master", "password": "secret12", "password2": "secret12"}
reg = gm.post("/register", data={**credentials, "first_user": "1", "csrf_token": tok(html(start))},
              follow_redirects=True)
ok(reg.request.path == "/setup/world" and "Как называется ваш мир?" in html(reg)
   and "Имя можно изменить в настройках." in html(reg)
   and q("SELECT is_admin FROM users WHERE username <> 'tvuser'") == [{"is_admin": 1}], "первый аккаунт — Мастер")

stale = second.post("/register", data={**credentials, "username": "second", "first_user": "1",
                                      "csrf_token": second_token})
ok(stale.location == "/login" and len(q("SELECT id FROM users WHERE username <> 'tvuser'")) == 1,
   "устаревшая форма Мастера не создаёт второй аккаунт")
ok(gm.get("/").location == "/setup/world", "незавершённая настройка открывается снова")
resume = second.post("/login?next=/wiki", data={**credentials, "csrf_token": tok(html(second.get("/login")))})
ok(resume.location == "/setup/world", "Мастер может продолжить настройку после повторного входа")

data = {"csrf_token": tok(html(reg))}
for name in ("   ", "А" * 81, "123", "Два\nмира"):
    invalid = gm.post("/setup/world", data={**data, "world_name": name})
    ok("Введите название мира" in html(invalid) and gm.get("/").location == "/setup/world",
       f"некорректное название {name!r} отклонено")
done = gm.post("/setup/world", data={**data, "world_name": "  Лунные берега  "}, follow_redirects=True)
ok(done.request.path == "/" and '<span class="brand-name">Лунные берега</span>' in html(done)
   and html(done).count("Лунные берега · летопись нашей партии") == 1,
   "главная показывает имя мира в логотипе и подпись только в подвале")
ok("Вики мира Лунные берега" in html(gm.get("/wiki"))
   and gm.get("/manifest.webmanifest").get_json()["name"] == "Лунные берега",
   "новое имя сразу видно в вики и манифесте")

admin = gm.get("/admin")
rename = {"csrf_token": tok(html(admin)), "action": "world_name", "world_name": "Aster's Reach"}
ok("Поменять имя мира" in html(admin) and gm.post("/admin", data=rename).location == "/admin#world-name",
   "Мастер может переименовать мир в админке")
player = client("player")
ok(player.post("/admin", data={**rename, "csrf_token": player.t, "world_name": "Wrong"}).status_code == 403
   and player.get("/manifest.webmanifest").get_json()["name"] == "Aster's Reach",
   "игрок видит новое название, а смена имени требует прав Мастера")
ok(gm.post("/setup/world", data={**data, "world_name": "Wrong"}).location == "/"
   and gm.get("/manifest.webmanifest").get_json()["name"] == "Aster's Reach",
   "повторная отправка старой формы не меняет имя")
A.init_db()
ok(gm.get("/manifest.webmanifest").get_json()["name"] == "Aster's Reach",
   "перезапуск сохраняет выбранное имя")

x("DROP TABLE world_settings")
A.init_db()
ok(gm.get("/").status_code == 200 and '<span class="brand-name">Turntables</span>' in html(gm.get("/")),
   "старая база сохраняет название без повторной настройки")
gm.post("/admin", data=rename)
ok(gm.get("/manifest.webmanifest").get_json()["name"] == "Aster's Reach",
   "переименование доступно после обновления старой базы")
print("ALL OK")
