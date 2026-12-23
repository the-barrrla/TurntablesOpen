import io, zipfile
from common import *
import seed  # noqa: F401
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
existing = {a["id"]: a for a in q("SELECT * FROM articles")}
png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("Vault/Development/География/Поселения/Каменный Брод.md",
               "---\naliases: [Брод]\n---\nГородок у реки. ![[brod.png]]\n\nСм. [[Барон Штейн#Тайна|барона]].\n\n%% тут логово культа %%\n\n"
               "> [!secret] Правда\n> Барон — оборотень.\n\n> [!note] Слухи\n> Говорят, по ночам воют.\n")
    z.writestr("Vault/Development/Фракции и NPC/NPC/Барон Штейн.md", "Местный правитель.")
    z.writestr("Vault/Development/Мастерская/Черновики/Идеи.md", "Совсем секретно")
    z.writestr("Vault/Templates/Шаблон НПС.md", "{{title}}")
    z.writestr("Vault/.obsidian/workspace.json", "{}")
    z.writestr("Vault/attachments/brod.png", png)
buf.seek(0)
r = gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": A.OBSIDIAN_SKIP,
                                   "archive": (buf, "vault.zip")}, content_type="multipart/form-data")
ok(r.status_code == 302, "импорт архива")
arts = {a["title"]: a for a in q("SELECT * FROM articles") if a["id"] not in existing}
ok(all(a == existing[a["id"]] for a in q("SELECT * FROM articles") if a["id"] in existing), "импорт не меняет существующий справочник")
ok(set(arts) == {"Каменный Брод", "Барон Штейн", "Идеи"}, "импортированы заметки, шаблоны и .obsidian пропущены")
ok(all(a["is_secret"] for a in arts.values()), "всё импортированное скрыто")
ok(arts["Каменный Брод"]["category"] == "География / Поселения" and arts["Барон Штейн"]["category"] == "Фракции и NPC / NPC", "разделы по папкам")
ok("/uploads/obs-" in arts["Каменный Брод"]["content"], "картинка загружена и вставлена")
ok(any(b.startswith("Создано") or True for b in [A.list_backups()[0]["reason"]]) and "импортом" in A.list_backups()[0]["reason"], "перед импортом — копия базы")
ok(pl.get("/wiki/Каменный Брод").status_code == 404, "игрок скрытую статью не видит")
ok("Каменный Брод" not in pl.get("/search?q=Брод").get_data(as_text=True), "и в поиске тоже")
h = gm.get("/wiki/publish").get_data(as_text=True)
ok("Каменный Брод" in h and "тайное" in h and "скрыта" in h, "панель: скрытые статьи с пометкой «тайное»")
# опубликовать две
ids = [arts["Каменный Брод"]["id"], arts["Барон Штейн"]["id"]]
gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "publish", "aid": [str(i) for i in ids]})
ok(not q("SELECT is_secret FROM articles WHERE id=?", (ids[0],))[0]["is_secret"], "опубликовано")
hp = pl.get("/wiki/Каменный Брод").get_data(as_text=True)
ok("Городок у реки" in hp and "оборотень" not in hp and "логово культа" not in hp, "игрок не видит тайных кусков")
ok('class="callout-title"' in hp and "<span>Слухи</span>" in hp and "[!note]" not in hp, "обычная выноска — с заголовком")
ok('href="/wiki/' in hp and "барона" in hp, "ссылка с #заголовком ведёт на статью")
ok("Каменный Брод" not in pl.get("/search?q=оборотень").get_data(as_text=True).split("<main")[1], "поиск игрока не находит тайное")
hg = gm.get("/wiki/Каменный Брод").get_data(as_text=True)
ok("оборотень" in hg and "Только Мастеру" in hg and "логово культа" in hg, "Мастер видит тайное с пометкой")
hpv = gm.get("/wiki/Каменный Брод?as=player").get_data(as_text=True)
ok("оборотень" not in hpv and "Так статью видят игроки" in hpv, "Мастер может посмотреть как игрок")
# повторный импорт с изменением
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("Vault/Development/Фракции и NPC/NPC/Барон Штейн.md", "Местный правитель. Хромает.")
    z.writestr("Vault/Development/Мастерская/Черновики/Идеи.md", "Совсем секретно")
buf.seek(0)
gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": "", "archive": (buf, "v.zip")},
        content_type="multipart/form-data")
b = q("SELECT * FROM articles WHERE title='Барон Штейн'")[0]
ok("Хромает" in b["content"] and not b["is_secret"], "повторный импорт обновил текст, опубликованная осталась опубликованной")
ok(any("обновление" in r["comment"] for r in q("SELECT comment FROM revisions WHERE article_id=?", (b["id"],))), "старая версия — в истории")
gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "hide", "one": str(b["id"])})
ok(q("SELECT is_secret FROM articles WHERE id=?", (b["id"],))[0]["is_secret"] == 1, "скрыть одной кнопкой")
ok(pl.get("/wiki/publish").status_code == 403, "игроку панель недоступна")
# выбор папки: страница отправляет всё, что понимает импорт
import re
js = gm.get("/wiki/publish").get_data(as_text=True)
sent = [re.compile(m, re.I) for m in re.findall(r"(?:NOTES|IMAGES|MEDIA) = /(.+?)/i", js)]
exts = {"md", "canvas", *A.ALLOWED_IMAGE_EXT, *A.MEDIA_EXT, *(e[1:] for e in A.sheets.IMPORT_EXTS + A.bases.IMPORT_EXTS)}
lost = [e for e in sorted(exts) if not any(r.search("файл." + e) for r in sent)]
ok(len(sent) == 3 and not lost, f"папка целиком: базы, PDF, звук и видео тоже отправляются ({lost})")
ok("ONE = 150 * 1024 * 1024" in js and A.MEDIA_MAX_BYTES == 150 * 1024 * 1024, "предел одного файла на странице — как на сервере")
print("ALL OK")
