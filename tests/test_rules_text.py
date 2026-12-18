"""Тексты умений: разметка в данных аккуратная, рендер безопасен и понимает таблицы, списки и заголовки."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from turntables import rules_text as R
from tools.format_reference import format_text, format_plain

# --- рендер ---
html = str(R.render("**Ярость.** Вы <script> получаете +2 к урону на 1 минуту.\n**Подзаголовок**\n- раз\n- два\n| к4 | Эффект |\n| 1 | огонь [fire] |"))
assert "<script>" not in html and "&lt;script&gt;" in html
assert "<b>Ярость.</b>" in html and '<p class="rt-h">Подзаголовок</p>' in html
assert "<ul><li>раз</li><li>два</li></ul>" in html
assert "<th>к4</th>" in html and '<span class="rt-en">[fire]</span>' in html
assert "<b>+2</b>" in html and "<b>1 минуту</b>" in html
assert str(R.render("от 5 до 6,5 футов")).endswith("<b>6,5 футов</b></p>")
assert R.plain("**А.** б\n| x | y |\n- п") == "А. б\nx — y\n• п"

# --- нормализация обрывков ---
raw = "Вы можете совершать\nРывок\nили\nУклонение\n.\nЗаговоры\n.\nВы знаете три\nзаговора\n:\nволшебная рука [mage hand]\nи два других."
assert format_text(raw) == "Вы можете совершать Рывок или Уклонение.\n**Заговоры.** Вы знаете три заговора: волшебная рука [mage hand] и два других."
assert format_plain("за полным укрытием , даже если\nвы ослеплены .") == "за полным укрытием, даже если вы ослеплены."

# --- данные ---
data = json.loads((ROOT / "static" / "class_reference.json").read_text(encoding="utf-8"))
texts = {f"{s}/{k}": v["text"] for s in ("classes", "subclasses") for k, v in data[s].items()}
assert len(texts) == 766
for key, text in texts.items():
    assert text == format_text(text), key                      # повторная нормализация ничего не меняет
    assert "  " not in text and not re.search(r" [,.;:)»]", text), key
    for line in text.split("\n"):
        assert line.strip() == line and line, key
        assert not re.fullmatch(r"[\d\-–]+", line), (key, line)   # нет «потерянных» ячеек таблиц
    rows = [l for l in text.split("\n") if l.startswith("|")]
    if rows:
        tables, cur = [], []
        for l in text.split("\n") + [""]:
            if l.startswith("|"):
                cur.append(l.count("|"))
            elif cur:
                tables.append(cur); cur = []
        assert all(len(set(t)) == 1 and len(t) >= 3 for t in tables), key
for name in ("race_reference.json", "option_reference.json", "background_reference.json"):
    raw = (ROOT / "static" / name).read_text(encoding="utf-8")
    assert not re.search(r"[^\s\\] +[,.;:)»](?=[\s\"])", raw.replace("\\n", "\n")), name
print("ALL OK")
