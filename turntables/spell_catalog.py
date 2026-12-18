"""Versioned spell catalogue, grouped by the book controlling availability."""
import json
from pathlib import Path


CATALOG_DIR = Path(__file__).resolve().parents[1] / "static" / "spells"


def load_catalog(directory=CATALOG_DIR):
    index = json.loads((directory / "index.json").read_text(encoding="utf-8"))
    if index["schema_version"] != 1:
        raise ValueError("Unsupported spell catalogue version")
    spells = []
    ids = set()
    books = {}
    for book in index["books"]:
        book_id = book["id"]
        if book_id in books or book["file"] != book_id + ".json":
            raise ValueError(f"Invalid book entry: {book_id}")
        books[book_id] = book
        data = json.loads((directory / book["file"]).read_text(encoding="utf-8"))
        if data["schema_version"] != 1 or data["book_id"] != book_id:
            raise ValueError(f"Invalid book file: {book_id}")
        if len(data["spells"]) != book["count"]:
            raise ValueError(f"Wrong spell count: {book_id}")
        for spell in data["spells"]:
            if spell["id"] in ids or spell["book_id"] != book_id:
                raise ValueError(f"Duplicate or misplaced spell: {spell['id']}")
            ids.add(spell["id"])
            spells.append(spell)
    return books, spells
