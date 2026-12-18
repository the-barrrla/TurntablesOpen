"""Сцены гибели, воскрешения и стабилизации: повтор отсекается по состоянию героя, а не по времени (Node.js, без базы)."""
import pathlib
import subprocess

subprocess.run(["node", str(pathlib.Path(__file__).with_name("fx_life.cjs"))], check=True)
# случайные последовательности: карточки догоняют героя вразнобой, бой начинается посреди игры, страница перезагружается
subprocess.run(["node", str(pathlib.Path(__file__).with_name("fx_life_fuzz.cjs")), "300", "60"], check=True)

# окно героя открыто: снимок для анимаций берётся по свежему трекеру и по странице, а сцена встаёт поверх окна
root = pathlib.Path(__file__).parent.parent / "static"
live = (root / "live.js").read_text(encoding="utf-8")
assert "function peek()" in live and "pending = true; peek(); return;" in live, "при открытом окне снимки для анимаций не обновляются"
assert "fxCopy(el, nt)" in live, "плитка героя не получает снимок свежего трекера"
assert "dialog[open] .tracker[id][data-fx-key]" in live, "трекер в открытом окне не обновляется после изменений снаружи"
fx = (root / "fx.js").read_text(encoding="utf-8")
assert "el.showPopover && doc.querySelector('dialog[open]')" in fx, "сцена окажется под открытым окном"
assert ".fxs[popover]" in (root / "fx.css").read_text(encoding="utf-8"), "у сцены поверх окна нет сброса стилей"
print("OK test_fx_life")
