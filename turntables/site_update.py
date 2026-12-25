"""Обновление сайта прямо с сайта (только Мастеру и только когда сайт запущен окном запуска: Turntables.exe или «Запустить.bat»).

Сайт сам раз в 3,5 минуты смотрит, не вышла ли новая версия: архив — последний выпуск на GitHub (файл UPDATE_REPO рядом с app.py),
копия из git — git fetch. Если вышла, на кнопке «Перезапустить сайт» загорается зелёный «!», а Мастеру всплывает окошко
«Обновление доступно» (static/site-update.js). «Обновить»: сайт скачивает новую версию сам, пока работает (видно, сколько
скачано), и выходит с кодом перезапуска. Окно запуска (tools/start.ps1) находит .update/ready.json, без вопросов меняет файлы
программы и запускает уже новую версию; папку data не трогает. Если замена сорвалась, окно запуска пишет data/update_result.json,
и сайт показывает Мастеру ошибку.

Качается не весь архив, а только изменённые файлы: оглавление zip-архива на GitHub хранит размер и CRC32 каждого файла,
сайт читает его кусками (HTTP Range), сверяет со своими файлами и скачивает из архива лишь новые и изменённые. Файлы, которых
в новой версии нет, окно запуска удаляет — только внутри папок программы (static, templates, python…), не в data и не рядом.
Если изменилась бо́льшая часть архива или GitHub не отдаёт его кусками — качается архив целиком (размер, SHA-256).
DND_NO_UPDATE_CHECK=1 — не проверять; DND_UPDATE_API — свой адрес вместо api.github.com (для проверки).
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
import zipfile
import zlib

CHECK_EVERY = 210         # раз в 3,5 минуты: 17 запросов из 60, которые GitHub разрешает в час с одного адреса
FIRST_CHECK_AFTER = 10    # первая проверка — через несколько секунд после запуска, чтобы не задерживать его
READY_FILE = "ready.json"
RESULT_FILE = "update_result.json"
KEEP_ON_UPDATE = {"data", ".update", ".venv", ".git"}     # не трогаются никогда (то же — $KeepOnUpdate в start.ps1)
BLOCK = 256 * 1024        # мелкие чтения оглавления — кусками по 256 КБ
MERGE_GAP = 128 * 1024    # соседние изменённые файлы архива качаются одним запросом, если между ними меньше этого
DELTA_MAX_SHARE = 0.5     # если изменённое весит больше половины архива — проще скачать архив целиком


def parse_version(text):
    """«11» → (11, 0), «16.1» → (16, 1); старые выпуски-даты «2026.12.18.2» → (2026, 12, 18, 2); не номер — None."""
    text = str(text or "").strip().lstrip("vV")
    if not re.fullmatch(r"\d+(\.\d+)*", text):
        return None
    parts = tuple(int(p) for p in text.split("."))
    return parts + (0,) if len(parts) == 1 else parts


def is_newer(new, have):
    """Новее ли выпуск new установленного have. Выпуски-даты (до перехода на номера) старше любого номера."""
    n, h = parse_version(new), parse_version(have)
    if n is None:
        return False
    if h is None:
        return True
    n_date, h_date = n[0] >= 2000, h[0] >= 2000
    if h_date and not n_date:
        return True
    if n_date and not h_date:
        return False
    return n > h


def item(it):
    """Пункт «Что нового»: {"text": общий пункт, "more": [подробности для подсказки]} — из строки или такого же словаря."""
    if isinstance(it, dict):
        return {"text": str(it.get("text") or ""), "more": [str(m) for m in it.get("more") or [] if m]}
    return {"text": str(it), "more": []}


def whats_new(body):
    """Пункты раздела «Что нового» из описания выпуска на GitHub. Вложенный список под пунктом — его подробности."""
    items, inside = [], False
    for line in str(body or "").splitlines():
        if re.match(r"\s*#+\s*Что нового", line):
            inside = True
            continue
        if not inside:
            continue
        if re.match(r"\s*#", line):
            break
        m = re.match(r"(\s*)[-*•]\s+(.+)$", line)
        if m and len(m.group(1).expandtabs(4)) >= 2 and items:
            items[-1]["more"].append(m.group(2).strip())
        elif m:
            items.append({"text": m.group(2).strip(), "more": []})
        elif line.strip() and items:
            break
    return items


def version_title(v):
    return f"версия {v}"


def http_range(url):
    """fetch(a, b) → байты [a, b) файла по адресу url (HTTP Range); с sink — пишет в файл, сообщая progress(сколько)."""
    def fetch(a, b, sink=None, progress=None):
        req = urllib.request.Request(url, headers={"User-Agent": "Turntables", "Range": f"bytes={a}-{b - 1}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            if r.status != 206:
                raise ValueError("сервер не отдаёт архив кусками")
            if sink is None:
                data = r.read()
                if len(data) != b - a:
                    raise ValueError("кусок архива пришёл не целиком")
                return data
            got = 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                sink.write(chunk)
                got += len(chunk)
                if progress:
                    progress(len(chunk))
            if got != b - a:
                raise ValueError("кусок архива пришёл не целиком")
    return fetch


class RangeFile(io.RawIOBase):
    """Архив на GitHub как обычный файл для zipfile: читаются только нужные куски. Заранее скачанные куски (prefetch)
    лежат во временном файле spool, остальное (оглавление) берётся по сети блоками."""

    def __init__(self, size, fetch, spool=None):
        super().__init__()
        self.size, self.fetch, self.pos, self.spool = size, fetch, 0, spool
        self.blocks, self.spans = {}, []

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        base = 0 if whence == 0 else self.pos if whence == 1 else self.size
        self.pos = max(0, base + off)
        return self.pos

    def prefetch(self, a, b, progress=None):
        at = self.spool.seek(0, 2)
        self.fetch(a, b, sink=self.spool, progress=progress)
        self.spans.append((a, b, at))

    def _block(self, i):
        blk = self.blocks.get(i)
        if blk is None:
            blk = self.fetch(i * BLOCK, min(self.size, (i + 1) * BLOCK))
            if len(self.blocks) > 32:
                self.blocks.pop(next(iter(self.blocks)))
            self.blocks[i] = blk
        return blk

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        a, b = self.pos, min(self.size, self.pos + n)
        if a >= b:
            return b""
        data = None
        for s, e, at in self.spans:
            if s <= a and b <= e:
                self.spool.seek(at + a - s)
                data = self.spool.read(b - a)
                break
        if data is None:
            if b - a > BLOCK:
                data = self.fetch(a, b)
            else:
                out, p = bytearray(), a
                while p < b:
                    i, off = divmod(p, BLOCK)
                    take = self._block(i)[off:off + (b - p)]
                    out += take
                    p += len(take)
                data = bytes(out)
        self.pos = b
        return data

    def readinto(self, buf):
        data = self.read(len(buf))
        buf[:len(data)] = data
        return len(data)


def crc32_file(path):
    crc = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            crc = zlib.crc32(chunk, crc)
    return crc


def plan_delta(root, zf):
    """Что скачать и что удалить. Файлы архива (без общей верхней папки) сверяются со своими по размеру и CRC32;
    удаляются только файлы внутри папок, которые есть в архиве (static, python…), кроме __pycache__."""
    entries = [e for e in zf.infolist() if not e.is_dir()]
    heads = {e.filename.split("/", 1)[0] for e in entries}
    prefix = heads.pop() + "/" if len(heads) == 1 and all("/" in e.filename for e in entries) else ""
    fold = (lambda x: x.lower()) if os.name == "nt" else (lambda x: x)
    want, changed = set(), []
    for e in entries:
        rel = e.filename[len(prefix):]
        parts = rel.split("/")
        if not rel or parts[0] in KEEP_ON_UPDATE or ".." in parts or rel.startswith("/") or ":" in rel:
            continue
        if "__pycache__" in parts:      # скомпилированное Python пересоберёт сам; качать его незачем
            continue
        want.add(fold(rel))
        local = os.path.join(root, *parts)
        if not (os.path.isfile(local) and os.path.getsize(local) == e.file_size and crc32_file(local) == e.CRC):
            changed.append((rel, e))
    gone = []
    for top in sorted({r.split("/", 1)[0] for r in want if "/" in r}):
        for dirpath, dirs, files in os.walk(os.path.join(root, top)):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                rel = os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, "/")
                if fold(rel) not in want:
                    gone.append(rel)
    # куски архива: у каждого файла — от его заголовка до начала следующего; соседние сливаются в один запрос
    starts = sorted(e.header_offset for e in entries) + [zf.start_dir]
    end_of = dict(zip(starts, starts[1:]))
    spans = []
    for a in sorted(e.header_offset for _, e in changed):
        b = end_of[a]
        if spans and a - spans[-1][1] < MERGE_GAP:
            spans[-1][1] = b
        else:
            spans.append([a, b])
    return {"changed": changed, "gone": gone, "spans": [tuple(x) for x in spans], "bytes": sum(b - a for a, b in spans)}


class Updater:
    def __init__(self, root, data_dir, restart_code, exit_fn=None, api=None):
        self.root = root
        self.data_dir = data_dir
        self.update_dir = os.path.join(root, ".update")
        self.restart_code = restart_code
        self.exit_fn = exit_fn or os._exit
        self.lock = threading.Lock()
        self.info = None          # что вышло: {"version", "title", "items", "size", "url", "digest", "name"} или git
        self.progress = None      # {"state": download|ready|error, "done", "total", "error"}
        self.checked = None
        self.failed = None        # окно запуска не смогло заменить файлы: {"version", "why", "at"}
        self._etag = None
        self._cached = None
        self._quiet_until = 0     # лимит запросов GitHub кончился: до этого времени не спрашивать
        self.plan = None          # что качать по файлам для info["version"] (plan_delta) или None — тогда архив целиком
        self.range_fetch = http_range
        repo_file = os.path.join(root, "UPDATE_REPO")
        repo = ""
        if os.path.isfile(repo_file):
            with open(repo_file, encoding="utf-8") as f:
                repo = f.read().strip()
        self.api = api or os.environ.get("DND_UPDATE_API") or (f"https://api.github.com/repos/{repo}/releases/latest" if repo else "")
        if os.path.isfile(os.path.join(root, "python", "python.exe")):
            self.kind = "portable" if self.api else None
        elif os.path.isdir(os.path.join(root, ".git")) and shutil.which("git"):
            self.kind = "git"
        else:
            self.kind = None
        self.have = ""
        version_file = os.path.join(root, "VERSION")
        if os.path.isfile(version_file):
            with open(version_file, encoding="utf-8") as f:
                self.have = f.read().strip()
        self._read_failure()

    # ---------- что вышло ----------
    def _get_json(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": "Turntables", "Accept": "application/vnd.github+json"})
        if self._etag:
            req.add_header("If-None-Match", self._etag)    # «не изменилось» GitHub не засчитывает в лимит запросов
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode("utf-8"))
                self._etag, self._cached = r.headers.get("ETag"), data
                return data
        except urllib.error.HTTPError as e:
            if e.code == 304 and self._cached is not None:
                return self._cached
            self._rate_limited(e)
            raise

    def _rate_limited(self, e):
        """Лимит GitHub общий на все компьютеры за одним адресом: кончился — ждём срока из ответа, но не дольше часа."""
        if e.code not in (403, 429):
            return
        h = e.headers or {}
        try:
            if h.get("Retry-After"):
                wait = int(h["Retry-After"])
            elif h.get("X-RateLimit-Remaining") == "0":
                wait = int(h["X-RateLimit-Reset"]) - time.time()
            else:
                return
        except (KeyError, ValueError, TypeError):
            wait = 3600
        self._quiet_until = time.time() + max(60, min(wait, 3600))

    def _check_portable(self):
        rel = self._get_json(self.api)
        new = str(rel.get("tag_name") or "").strip().lstrip("vV")
        if not new or not is_newer(new, self.have):
            return None
        asset = next((x for x in rel.get("assets") or [] if str(x.get("name", "")).lower().endswith(".zip")), None)
        if not asset or not asset.get("browser_download_url"):
            return None
        m = re.fullmatch(r"sha256:([0-9a-fA-F]{64})", str(asset.get("digest") or ""))
        return {"kind": "portable", "version": new, "title": version_title(new), "items": whats_new(rel.get("body")),
                "size": int(asset.get("size") or 0), "url": asset["browser_download_url"], "name": os.path.basename(asset["name"]),
                "digest": m.group(1).lower() if m else ""}

    def _git(self, *args, timeout=60):
        r = subprocess.run(["git", "-C", self.root, *args], capture_output=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode, r.stdout.decode("utf-8", "replace").strip()

    def _check_git(self):
        code, _ = self._git("-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=10", "fetch", "--quiet")
        if code:
            return None
        code, behind = self._git("rev-list", "--count", "HEAD..@{u}")
        if code or not behind.isdigit() or int(behind) == 0:
            return None
        _, last = self._git("log", "-1", "--format=%s", "@{u}")
        items, title = [], "новые изменения"
        code, remote = self._git("show", "@{u}:turntables/updates.json")
        if not code:
            try:
                def number(r):
                    return parse_version(r["version"]) or ()
                with open(os.path.join(self.root, "turntables", "updates.json"), encoding="utf-8") as f:
                    local_top = max((number(r) for r in json.load(f)), default=())
                fresh = sorted((r for r in json.loads(remote) if number(r) > local_top), key=number, reverse=True)
                if fresh:
                    title = version_title(fresh[0]["version"])
                    items = [item(i) for r in fresh for i in r.get("items", [])]
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return {"kind": "git", "version": f"git-{behind}", "title": title, "items": items or ([item(last)] if last else []),
                "behind": int(behind), "size": 0}

    def check(self):
        if not self.kind or time.time() < self._quiet_until:
            return
        try:
            info = self._check_portable() if self.kind == "portable" else self._check_git()
        except Exception:      # нет интернета, GitHub не отвечает, лимит запросов — молча, проверим в следующий раз
            return
        plan = self.plan if info and self.plan and self.plan.get("version") == info.get("version") else None
        if info and info["kind"] == "portable" and plan is None:
            plan = self._make_plan(info)
        with self.lock:
            if not (self.progress and self.progress["state"] in ("download", "ready")):
                self.info, self.plan = info, plan
            self.checked = time.time()

    def _make_plan(self, info):
        """Оглавление архива — несколько небольших запросов; свои файлы сверяются по CRC32 (секунда-другая)."""
        try:
            with zipfile.ZipFile(RangeFile(info["size"], self.range_fetch(info["url"]))) as zf:
                plan = plan_delta(self.root, zf)
        except Exception:      # noqa: BLE001 — не вышло по файлам — скачается архив целиком
            return None
        plan["version"] = info["version"]
        if not plan["changed"] or plan["bytes"] > DELTA_MAX_SHARE * info["size"]:
            return {"version": info["version"], "full": True}
        return plan

    def run_forever(self):
        time.sleep(FIRST_CHECK_AFTER)
        while True:
            self.check()
            time.sleep(CHECK_EVERY)

    # ---------- ошибка прошлой замены (её пишет окно запуска) ----------
    def _read_failure(self):
        # файл читается один раз, при запуске сайта; окошко показывается в каждом браузере Мастера один раз (по "at")
        path = os.path.join(self.data_dir, RESULT_FILE)
        try:
            at = int(os.path.getmtime(path))
            with open(path, encoding="utf-8-sig") as f:
                data = json.load(f)
            os.remove(path)
        except (OSError, ValueError):
            return
        if isinstance(data, dict) and not data.get("ok"):
            self.failed = {"version": str(data.get("version") or ""), "why": str(data.get("why") or ""), "at": at}

    # ---------- «Обновить» ----------
    def status(self):
        with self.lock:
            info = dict(self.info) if self.info else None
            prog = dict(self.progress) if self.progress else None
            plan = self.plan
        out = {"enabled": bool(self.kind), "available": bool(info), "progress": prog, "failed": self.failed, "checked": self.checked}
        if info:
            delta = bool(plan and not plan.get("full") and plan.get("changed"))
            size = plan["bytes"] if delta else info["size"]
            out.update({"version": info["version"], "title": info["title"], "items": info["items"], "kind": info["kind"],
                        "delta": delta, "size": size, "size_mb": -(-size // (1024 * 1024)) if size else 0})
        return out

    def _write_ready(self, data):
        os.makedirs(self.update_dir, exist_ok=True)
        tmp = os.path.join(self.update_dir, READY_FILE + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, os.path.join(self.update_dir, READY_FILE))

    def _restart_soon(self):
        threading.Timer(1.5, self.exit_fn, args=(self.restart_code,)).start()

    def start(self):
        with self.lock:
            if self.progress and self.progress["state"] in ("download", "ready"):
                return True, None
            info = self.info
            if not info:
                return False, "Обновлений нет: у вас последняя версия."
            if info["kind"] == "git":
                self._write_ready({"kind": "git"})
                self.progress = {"state": "ready", "done": 0, "total": 0}
                self._restart_soon()
                return True, None
            plan = self.plan if self.plan and self.plan.get("version") == info["version"] and not self.plan.get("full") else None
            self.progress = {"state": "download", "done": 0, "total": plan["bytes"] if plan else info["size"]}
        work = (lambda: self._download_delta(info, plan)) if plan else (lambda: self._download(info))
        threading.Thread(target=work, daemon=True).start()
        return True, None

    def _download_delta(self, info, plan):
        """Только изменённые файлы: куски архива во временный файл, файлы — в .update/delta (zipfile сверяет CRC32 каждого).
        Не вышло (GitHub перестал отдавать кусками, оборвалась связь) — архив целиком."""
        stage = os.path.join(self.update_dir, "delta")
        spool_path = os.path.join(self.update_dir, "delta.part")
        try:
            shutil.rmtree(stage, ignore_errors=True)
            os.makedirs(stage, exist_ok=True)
            with open(spool_path, "w+b") as spool:
                rf = RangeFile(info["size"], self.range_fetch(info["url"]), spool)

                def step(n):
                    with self.lock:
                        self.progress["done"] += n
                for a, b in plan["spans"]:
                    rf.prefetch(a, b, progress=step)
                with zipfile.ZipFile(rf) as zf:
                    for rel, e in plan["changed"]:
                        target = os.path.join(stage, *rel.split("/"))
                        os.makedirs(os.path.dirname(target), exist_ok=True)
                        with zf.open(e.filename) as src, open(target, "wb") as out:
                            shutil.copyfileobj(src, out, 1 << 20)
            os.remove(spool_path)
            self._write_ready({"kind": "delta", "version": info["version"],
                               "files": [rel for rel, _ in plan["changed"]], "delete": plan["gone"]})
        except Exception:      # noqa: BLE001
            shutil.rmtree(stage, ignore_errors=True)
            try:
                os.remove(spool_path)
            except OSError:
                pass
            with self.lock:
                self.progress = {"state": "download", "done": 0, "total": info["size"]}
            self._download(info)
            return
        with self.lock:
            self.progress = {"state": "ready", "done": self.progress["done"], "total": self.progress["total"]}
        self._restart_soon()

    def _download(self, info):
        part = os.path.join(self.update_dir, info["name"] + ".part")
        final = os.path.join(self.update_dir, info["name"])
        try:
            os.makedirs(self.update_dir, exist_ok=True)
            req = urllib.request.Request(info["url"], headers={"User-Agent": "Turntables"})
            sha, done = hashlib.sha256(), 0
            with urllib.request.urlopen(req, timeout=30) as r, open(part, "wb") as out:
                total = int(r.headers.get("Content-Length") or 0) or info["size"]
                with self.lock:
                    self.progress["total"] = total
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
                    sha.update(chunk)
                    done += len(chunk)
                    with self.lock:
                        self.progress["done"] = done
            if info["size"] and done != info["size"]:
                raise ValueError("архив скачался не целиком")
            if info["digest"] and sha.hexdigest() != info["digest"]:
                raise ValueError("архив повреждён: контрольная сумма не совпала с GitHub")
            os.replace(part, final)
            self._write_ready({"kind": "portable", "version": info["version"], "zip": info["name"], "size": done})
        except Exception as e:     # noqa: BLE001 — любую ошибку Мастер увидит в окошке
            try:
                os.remove(part)
            except OSError:
                pass
            why = str(e.reason if isinstance(e, urllib.error.URLError) else e) or e.__class__.__name__
            with self.lock:
                self.progress = {"state": "error", "done": 0, "total": 0, "error": why}
            return
        with self.lock:
            self.progress = {"state": "ready", "done": done, "total": done}
        self._restart_soon()


def install(a):
    """Подключение к app.py: проверка в фоне, маршруты /admin/update/*, данные для значка и окошка в шаблонах."""
    app = a.app
    off = os.environ.get("DND_NO_UPDATE_CHECK", "").strip().lower() in ("1", "true", "yes", "on", "да")
    by_launcher = os.environ.get("DND_ALLOW_RESTART") == "1"
    upd = Updater(a.BASE_DIR, a.DATA_DIR, a.RESTART_EXIT_CODE)
    if off or not by_launcher:
        upd.kind = None
    app.extensions["site_update"] = upd
    if upd.kind:
        threading.Thread(target=upd.run_forever, name="site-update", daemon=True).start()

    @app.context_processor
    def _site_update():
        return {"site_upd": upd.status() if upd.kind and a.is_admin() else None}

    @app.route("/admin/update/status")
    @a.admin_required
    def site_update_status():
        return upd.status()

    @app.route("/admin/update/start", methods=["POST"])
    @a.admin_required
    def site_update_start():
        if not upd.kind:
            return {"ok": False, "error": "Обновление с сайта работает, когда сайт запущен через Turntables.exe или «Запустить.bat»."}, 400
        ok, err = upd.start()
        return ({"ok": True} if ok else {"ok": False, "error": err}), (200 if ok else 400)

    return upd
