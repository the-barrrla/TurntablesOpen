"""Сборка общего static/spells.json (браузер, лаборатория эффектов, build_monsters) из файлов книг static/spells/.

Запуск: python tools/build_spell_catalog.py. После импорта карточек (tools/import_spells.py) вызывается сам.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from turntables.spell_catalog import load_catalog  # noqa: E402


def build():
    _, spells = load_catalog()
    data = {"source": "Generated from static/spells/index.json and book files.", "spells": spells}
    (ROOT / "static" / "spells.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return len(spells)


if __name__ == "__main__":
    print(f"Built {build()} spells")
