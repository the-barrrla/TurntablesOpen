"""Копия базы в один файл: пишется рядом, проверяется и только потом получает своё имя. И полный архив папки data/.

Кончилось место или сервер выключили на середине — недописанный файл не остаётся в списке копий. Негодную копию
(такие могли остаться от прошлых версий сайта) список показывает без «Восстановить», и восстановить из неё нельзя.
"""
import errno
import os
import pathlib
import sqlite3
import time
import zipfile
from contextlib import closing

PART = ".part"          # недописанная копия; в списке таких имён нет
# В полный архив идут все папки data/, кроме этих: новая папка попадёт туда сама, дописывать её нигде не надо
NOT_IN_ZIP = {"backups", "tls", "cache"}
PACKED = (".webp", ".jpg", ".jpeg", ".png", ".gif", ".avif", ".mp3", ".ogg", ".opus", ".m4a", ".aac", ".flac", ".mp4", ".webm", ".zip", ".woff2")


def whole(path, deep=False):
    """Годна ли копия: файл дописан, внутри база сайта и в ней есть Мастер — иначе после восстановления никто не войдёт.
    deep — прочитать всю базу (после записи и перед восстановлением); без него — быстрый взгляд для списка."""
    try:
        with open(path, "rb") as f:
            head = f.read(100)
        if len(head) < 100 or head[:16] != b"SQLite format 3\0":
            return False
        page = int.from_bytes(head[16:18], "big")
        if os.path.getsize(path) < (65536 if page == 1 else page) * int.from_bytes(head[28:32], "big"):
            return False
        with closing(sqlite3.connect(pathlib.Path(path).resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as con:
            if con.execute("SELECT 1 FROM users WHERE is_admin = 1 LIMIT 1").fetchone() is None:
                return False
            return not deep or con.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok"
    except (OSError, sqlite3.Error):
        return False


def drop(path):
    for tail in ("", "-journal", "-wal", "-shm"):
        if os.path.exists(path + tail):
            os.remove(path + tail)


def save(base, path):
    """Копирует базу base в файл path (безопасно и во время записи). Не вышло — исключение, и файла нет."""
    part = path + PART
    drop(part)
    try:
        with closing(sqlite3.connect(base)) as src, closing(sqlite3.connect(part)) as dst:
            with dst:
                src.backup(dst)
        if not whole(part, deep=True):
            raise sqlite3.DatabaseError("копия не прошла проверку")
        for left in range(9, -1, -1):
            try:
                os.replace(part, path)
                break
            except PermissionError:          # Windows: новый файл на миг держит антивирус
                if not left:
                    raise
                time.sleep(0.1)
    finally:
        drop(part)


def pack(base, data, path):
    """Полный архив в файл path: база и все файлы Мастера из папки data. Не вышло — исключение, и файла нет."""
    copy = path + ".db"
    try:
        save(base, copy)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(copy, "wiki.db")
            for sub in sorted(e.name for e in os.scandir(data) if e.is_dir() and e.name not in NOT_IN_ZIP):
                for folder, _, files in os.walk(os.path.join(data, sub)):
                    for name in files:
                        full = os.path.join(folder, name)
                        # музыка и картинки уже сжаты: кладём как есть, так в разы быстрее
                        kind = zipfile.ZIP_STORED if name.lower().endswith(PACKED) else zipfile.ZIP_DEFLATED
                        try:
                            z.write(full, os.path.relpath(full, data), kind)
                        except FileNotFoundError:       # файл удалили, пока архив собирался
                            pass
    except BaseException:
        if os.path.exists(path):
            os.remove(path)
        raise
    finally:
        drop(copy)


def why(e):
    """Почему копия не сохранилась — словами для Мастера."""
    full = getattr(e, "errno", None) == errno.ENOSPC or "disk is full" in str(e)
    return "на диске кончилось место" if full else "подробности в консоли сервера"
