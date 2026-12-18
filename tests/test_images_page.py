"""«Картинки» и «Картинки рас»: пустое состояние с действием, удаление удержанием, код для вики кнопкой.
Картинки рас: ползунок размера — в окне настройки,
вместе с кнопками «−»/«+», «Вписать целиком» и «Заполнить рамку». Кнопки «Сохранить» по-прежнему нет: сохраняется само."""
import io
import os
from common import *
import seed  # noqa: F401
gm = client("gm", admin=True, create=False)

h = gm.get("/images").get_data(as_text=True)
ok("Картинок пока нет" in h and 'for="img-file"' in h and "Картинок пока нет.</p>" not in h, "пусто — сцена и «Выбрать картинку»")
png = io.BytesIO(bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"))
r = gm.post("/images", data={"csrf_token": gm.t, "file": (png, "map.png")}, content_type="multipart/form-data")
ok(r.status_code == 302, "картинка загружена")
h = gm.get("/images").get_data(as_text=True)
ok('data-copy="![](/uploads/' in h and "data-hold" in h and "data-sure" not in h.split('class="gallery"')[1].split("<script")[0],
   "у картинки — «Скопировать код» и удаление удержанием, без «Вы уверены?»")

# 10.20: удаление удержанием можно отменить — строка рассыпается, в уведомлении «Вернуть» (static/feedback.js)
ok('data-undo="figure"' in h, "картинка: после удаления можно «Вернуть»")
ah = gm.get("/admin").get_data(as_text=True)
ok('data-undo=".adm-card"' in ah, "участник в пульте: после удаления можно «Вернуть»")
js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static", "feedback.js"), encoding="utf-8").read()
ok("undoDelete" in js and "fb-undo-pending" in js and "getAttribute('action')" in js, "отложенное удаление не теряется при уходе со страницы")

h = gm.get("/admin/art").get_data(as_text=True)
dlg = h.split('id="art-dlg"')[1].split("</dialog>")[0]
ok('type="range"' in dlg and 'data-art-zoom="-5"' in dlg and 'data-art-zoom="5"' in dlg, "картинки рас: ползунок размера и кнопки «−»/«+» — в окне настройки")
ok(all(t in dlg for t in ("Вписать целиком", "Заполнить рамку", "По центру", "Как было", "Так увидят игроки", "Заменить картинку")),
   "картинки рас: подгонка, «Как было», превью как в конструкторе и замена файла")
ok("art-save" not in h and "Сохранить" not in dlg and 'class="art-stage" tabindex="0"' in dlg and "колёсиком" in dlg,
   "картинки рас: без кнопки «Сохранить», сцена с клавиатуры, подсказка про колёсико")
print("ALL OK")
