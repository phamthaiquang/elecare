"""One-way local folder reader. Only the server-side picker can grant a root."""

import logging
import os
import stat
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response
from PIL import Image
from pydantic import BaseModel

import review

router = APIRouter(prefix="/api/inbox")
LOCK = threading.Lock()
WAKE = threading.Event()
SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".pdf"}
log = logging.getLogger(__name__)


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS inbox_config(
            id INTEGER PRIMARY KEY CHECK(id=1), root TEXT, auto INTEGER DEFAULT 1,
            scanned TEXT, error TEXT DEFAULT ''
        );
        INSERT OR IGNORE INTO inbox_config(id) VALUES(1);
        CREATE TABLE IF NOT EXISTS inbox_entries(
            id TEXT PRIMARY KEY, root TEXT NOT NULL, path TEXT NOT NULL,
            folder TEXT, signature TEXT, digest TEXT, state TEXT, detail TEXT, station TEXT,
            UNIQUE(root,path)
        );
        CREATE TABLE IF NOT EXISTS inbox_links(
            root TEXT, folder TEXT, station TEXT REFERENCES dossiers(station),
            PRIMARY KEY(root,folder)
        );
        CREATE TABLE IF NOT EXISTS inbox_receipts(
            root TEXT, folder TEXT, digest TEXT, station TEXT, item TEXT,
            PRIMARY KEY(root,folder,digest)
        );
        CREATE INDEX IF NOT EXISTS seen_images ON images(digest);
        CREATE INDEX IF NOT EXISTS seen_pdf ON documents(digest);
    """)


def config(db):
    saved = dict(db.execute("SELECT * FROM inbox_config").fetchone())
    saved["root"] = os.getenv("ELECARE_INBOX") or saved["root"]
    saved["auto"] = bool(saved["auto"])
    return saved


def check_root(path):
    import app as core

    root = Path(path).resolve(strict=True)
    data = core.DATA.resolve()
    if not root.is_dir() or root.parent == root or data.is_relative_to(root) or root.is_relative_to(data):
        raise HTTPException(422, "Chọn thư mục nhận riêng, tách khỏi ổ gốc và dữ liệu Elecare.")
    if root != Path(path).absolute():
        raise HTTPException(422, "Chọn trực tiếp thư mục nhận, không dùng liên kết.")
    return root


def safe_path(root, relative):
    p = root
    for segment in Path(relative).parts:
        if segment in ("..", ".") or Path(segment).anchor:
            raise ValueError
        p = p / segment
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) in (0xA0000003, 0xA000000C):
            raise ValueError
    if not p.resolve(strict=True).is_relative_to(root):
        raise ValueError
    return p


def signature(s):
    return f"{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}:{s.st_ino}"


def snapshot(root, relative, expected):
    import app as core

    p = safe_path(root, relative)
    listed = p.stat()
    if signature(listed) != expected:
        raise OSError
    with p.open("rb") as f:
        before = os.fstat(f.fileno())
        # Windows Python 3.12 can report different ctimes for stat and fstat
        # after a copy. Compare full signatures within each API, and match
        # the open file to the path by file ID, size and modification time.
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_ino != listed.st_ino
            or before.st_size != listed.st_size
            or before.st_mtime_ns != listed.st_mtime_ns
        ):
            raise OSError
        if before.st_size > core.MAX_SIZE:
            raise HTTPException(413, "Tệp vượt 32 MB.")
        # The staged buffer never touches the synced folder. On a crash the
        # durable pending entry survives, while no half-written file remains.
        raw = f.read(core.MAX_SIZE + 1)
        if not raw or len(raw) != before.st_size or signature(os.fstat(f.fileno())) != signature(before):
            raise OSError
    if signature(safe_path(root, relative).stat()) != expected:
        raise OSError
    return raw


def target(db, root, folder):
    link = db.execute("SELECT station FROM inbox_links WHERE root=? AND folder=?", (root, folder)).fetchone()
    if link:
        return link[0]
    name = Path(folder).name if folder != "." else Path(root).name
    match = review.Folder.fullmatch(name)
    if not match:
        return None
    code, first, last, visit = match.groups()
    rows = db.execute(
        """SELECT station FROM dossiers WHERE code=? AND first=? AND last=?
                       AND (? IS NULL OR visit=?)""",
        (code.upper(), first, last, visit, visit),
    ).fetchall()
    return rows[0][0] if len(rows) == 1 else None


def record(db, entry, state, detail="", station=None, digest=None):
    db.execute(
        "UPDATE inbox_entries SET state=?,detail=?,station=?,digest=? WHERE id=?",
        (state, detail, station, digest, entry["id"]),
    )


def process(entry, selected=None, remember=False, confirm=False):
    import app as core

    root, folder, relative = entry["root"], entry["folder"], entry["path"]
    raw = snapshot(check_root(root), relative, entry["signature"])
    digest = sha256(raw).hexdigest()
    pdf = relative.lower().endswith(".pdf")
    if selected and entry["digest"] != digest:
        raise HTTPException(409, "Tệp đã thay đổi. Quét lại trước khi chọn hồ sơ.")
    with core.WORKERS, core.connection() as db:
        prior = db.execute(
            "SELECT station,item FROM inbox_receipts WHERE root=? AND folder=? AND digest=?",
            (root, folder, digest),
        ).fetchone()
        if prior:
            table = "documents" if pdf else "images"
            existing = db.execute(f"SELECT station FROM {table} WHERE id=?", (prior["item"],)).fetchone()
            state = "imported" if existing and existing[0] == prior["station"] else "removed"
            return record(
                db,
                entry,
                state,
                "Đã nhập trước đó"
                if state == "imported"
                else "Đã chuyển hoặc xóa trong Elecare. Không nhập lại.",
                prior["station"],
                digest,
            )
        if pdf:
            review.pdf_pages(raw)
        else:
            try:
                with Image.open(BytesIO(raw), formats=("JPEG", "PNG", "WEBP", "HEIF")) as im:
                    im.verify()
                core.decode(raw)
            except Exception as exc:
                raise HTTPException(422, "Chờ tải hoặc kiểm tra lại định dạng ảnh.") from exc

        db.execute("BEGIN IMMEDIATE")
        settings = config(db)
        if settings["root"] != root:
            raise HTTPException(409, "Thư mục nhận đã thay đổi.")
        station = selected or target(db, root, folder)
        if not station or not review.dossier(db, station):
            return record(db, entry, "confirm", "Chọn đúng trạm, kỳ và lần bảo dưỡng.", None, digest)
        other = db.execute(
            """SELECT station FROM images WHERE digest=? AND station<>?
                         UNION ALL SELECT station FROM documents WHERE digest=? AND station<>? LIMIT 1""",
            (digest, station, digest, station),
        ).fetchone()
        if other and not (
            selected and confirm and entry["state"] == "confirm" and entry["station"] == station
        ):
            return record(
                db, entry, "confirm", "Nội dung đã có ở hồ sơ khác. Kiểm tra trước khi nhập.", station, digest
            )
        if not settings["auto"] and not selected:
            return record(db, entry, "new", "Đang tắt tự nhập.", station, digest)
        if selected and remember:
            db.execute("INSERT OR REPLACE INTO inbox_links VALUES(?,?,?)", (root, folder, station))
        name = Path(relative).name[:255]
        if pdf:
            result = review.add_document(db, station, name, raw)
            item = result["document"]
        else:
            result = core.add_image(db, station, name, raw)
            item = result["photo"]["id"]
        if signature(safe_path(Path(root), relative).stat()) != entry["signature"]:
            raise OSError
        db.execute("INSERT INTO inbox_receipts VALUES (?,?,?,?,?)", (root, folder, digest, station, item))
        record(db, entry, "imported", "Đã có trong hồ sơ" if result["duplicate"] else "", station, digest)


def try_entry(entry):
    import app as core

    try:
        process(entry)
        return
    except HTTPException as exc:
        detail = exc.detail
    except (ValueError, OSError):
        detail = "Tệp đang thay đổi hoặc chưa tải đủ."
    except Exception:
        log.exception("Could not process inbox entry %s", entry["id"])
        detail = "Không nhập được tệp. Hãy thử lại."
    with core.connection() as db:
        record(db, entry, "retry", detail, target(db, entry["root"], entry["folder"]))


def discover(root):
    pending = []
    errors = []
    for directory, children, names in os.walk(root, onerror=errors.append, followlinks=False):
        parent = Path(directory).relative_to(root)
        for child in children.copy():
            try:
                safe_path(root, parent / child)
            except (OSError, ValueError) as exc:
                if isinstance(exc, OSError):
                    errors.append(exc)
                children.remove(child)
        for name in sorted(names):
            if Path(name).suffix.lower() not in SUFFIXES or name.startswith((".", "~")):
                continue
            relative = parent / name
            try:
                path = safe_path(root, relative)
                st = path.stat()
                if not stat.S_ISREG(st.st_mode):
                    continue
                sig = signature(st)
            except ValueError:
                continue
            except OSError:
                sig = ""
            pending.append((relative.as_posix(), parent.as_posix(), sig))
    return pending, errors


def scan(stop=None):
    import app as core

    if not LOCK.acquire(blocking=False):
        return False
    try:
        with core.connection() as db:
            path = config(db)["root"]
        if not path:
            return True
        root = check_root(path)
        entries, errors = discover(root)
        with core.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TEMP TABLE present(path TEXT PRIMARY KEY)")
            targets = {}
            for relative, folder, sig in entries:
                if folder not in targets:
                    targets[folder] = target(db, path, folder)
                db.execute("INSERT INTO present VALUES(?)", (relative,))
                db.execute(
                    """INSERT INTO inbox_entries(id,root,path,folder,signature,station,state,detail)
                              VALUES (?,?,?,?,?,?,'waiting','')
                              ON CONFLICT(root,path) DO UPDATE SET signature=excluded.signature,
                              id=excluded.id,state='waiting',detail='',digest=NULL,station=excluded.station
                              WHERE inbox_entries.signature<>excluded.signature""",
                    (uuid4().hex, path, relative, folder, sig, targets[folder]),
                )
            if not errors:
                db.execute(
                    "DELETE FROM inbox_entries WHERE root=? AND path NOT IN (SELECT path FROM present)",
                    (path,),
                )
            db.execute(
                """UPDATE inbox_entries AS e SET state='removed',
                        detail='Đã chuyển hoặc xóa trong Elecare. Không nhập lại.'
                        WHERE root=? AND state='imported' AND NOT EXISTS(
                          SELECT 1 FROM inbox_receipts r
                          LEFT JOIN images i ON i.id=r.item AND i.station=r.station
                          LEFT JOIN documents d ON d.id=r.item AND d.station=r.station
                          WHERE r.root=e.root AND r.folder=e.folder AND r.digest=e.digest
                            AND (i.id IS NOT NULL OR d.id IS NOT NULL))""",
                (path,),
            )
            queue = []
            for r in db.execute(
                """SELECT * FROM inbox_entries WHERE root=? AND path IN (SELECT path FROM present)
                                AND state NOT IN ('imported','removed') ORDER BY path""",
                (path,),
            ):
                # Do not repeatedly download an unchanged file awaiting a user choice.
                if r["state"] in ("new", "confirm") and r["digest"]:
                    destination = target(db, path, r["folder"])
                    if destination == r["station"] and (
                        not destination or (r["state"] == "new" and not config(db)["auto"])
                    ):
                        continue
                queue.append(r)
        if queue:
            time.sleep(0.3)
        for entry in queue:
            if stop and stop.is_set():
                return False
            try_entry(entry)
        error = "Chưa đọc được một số thư mục. Elecare sẽ thử lại." if errors else ""
    except (OSError, ValueError, HTTPException):
        error = "Chưa kết nối được thư mục nhận. Kiểm tra Drive và quyền truy cập."
    finally:
        LOCK.release()
    with core.connection() as db:
        db.execute(
            "UPDATE inbox_config SET scanned=?,error=? WHERE id=1", (datetime.now(UTC).isoformat(), error)
        )
    return True


@contextmanager
def worker():
    stop = threading.Event()
    WAKE.clear()

    def run():
        while not stop.is_set():
            try:
                scan(stop)
            except Exception:
                log.exception("Drive inbox scan failed")
            WAKE.wait(60)
            WAKE.clear()

    thread = threading.Thread(target=run, daemon=True, name="Elecare-Inbox")
    thread.start()
    try:
        yield
    finally:
        stop.set()
        WAKE.set()
        thread.join(timeout=5)


@router.get("")
def status(summary: bool = False):
    import app as core

    with core.connection() as db:
        cfg = config(db)
        root = cfg.pop("root")
        records = []
        if not summary:
            rows = db.execute(
                """SELECT id,path,folder,state,station,detail FROM inbox_entries
                                WHERE root=? ORDER BY folder,path""",
                (root,),
            )
            records = [dict(r) for r in rows]
        return {
            **cfg,
            "folder": Path(root).name if root else None,
            "fixed": bool(os.getenv("ELECARE_INBOX")),
            "busy": LOCK.locked(),
            "entries": records,
        }


class Settings(BaseModel, extra="forbid"):
    action: Literal["pick", "clear", "auto", "scan"]
    auto: bool | None = None


@router.post("")
def configure(body: Settings):
    import app as core

    if body.action == "scan":
        WAKE.set()
        return {"ok": True}
    if LOCK.locked():
        raise HTTPException(409, "Đang quét thư mục. Thử lại sau.")
    if body.action == "pick":
        # Run Tk on its own main thread. The browser never supplies a path.
        script = (
            "import tkinter as tk;from tkinter import filedialog;"
            "w=tk.Tk();w.withdraw();w.attributes('-topmost',True);"
            "print(filedialog.askdirectory(parent=w,mustexist=True,title='Elecare - Inbox'))"
        )
        try:
            result = subprocess.run(
                [sys.executable, "-X", "utf8", "-c", script], capture_output=True, timeout=180, check=True
            )
            selected = result.stdout.decode("utf8").strip()
            if not selected:
                return {"ok": False}
            selected = str(check_root(selected))
        except (subprocess.SubprocessError, OSError) as exc:
            raise HTTPException(
                422, "Không mở được hộp chọn trên máy Elecare. Kiểm tra Tk hoặc cấu hình ELECARE_INBOX."
            ) from exc
    with LOCK, core.connection() as db:
        if body.action == "auto":
            db.execute("UPDATE inbox_config SET auto=?", (int(bool(body.auto)),))
        else:
            db.execute(
                "UPDATE inbox_config SET root=?,scanned=NULL,error=''",
                (selected if body.action == "pick" else None,),
            )
    WAKE.set()
    return {"ok": True}


def entry_by_id(db, key):
    row = db.execute(
        "SELECT * FROM inbox_entries WHERE id=? AND root=?", (key, config(db)["root"])
    ).fetchone()
    if not row:
        raise HTTPException(404, "Tệp không còn trong hộp nhận.")
    return row


class Choice(BaseModel, extra="forbid"):
    station: str | None = None
    remember: bool = False
    confirm: bool = False


@router.post("/{key}")
def choose(key: str, body: Choice):
    import app as core

    if LOCK.locked():
        raise HTTPException(409, "Đang quét thư mục. Thử lại sau.")
    with LOCK:
        with core.connection() as db:
            entry = entry_by_id(db, key)
        if body.station:
            if entry["state"] not in ("new", "confirm"):
                raise HTTPException(409, "Trạng thái tệp đã thay đổi. Mở lại tệp để kiểm tra.")
            try:
                process(entry, body.station, body.remember, body.confirm)
            except (ValueError, OSError) as exc:
                raise HTTPException(409, "Tệp chưa sẵn sàng. Hãy quét lại.") from exc
            with core.connection() as db:
                current = entry_by_id(db, key)
                if current["state"] != "imported":
                    return {"ok": False, "detail": current["detail"], "station": current["station"]}
        else:
            WAKE.set()
    if body.remember:
        WAKE.set()
    return {"ok": True}


@router.get("/{key}/preview")
def preview(key: str):
    import app as core

    with core.connection() as db:
        entry = entry_by_id(db, key)
        if entry["state"] == "imported":
            pdf = entry["path"].lower().endswith(".pdf")
            table, column, mime = (
                ("documents", "original", "application/pdf") if pdf else ("images", "thumb", "image/jpeg")
            )
            saved = db.execute(
                f"SELECT {column} FROM {table} WHERE station=? AND digest=?",
                (entry["station"], entry["digest"]),
            ).fetchone()
            if saved:
                return Response(saved[0], media_type=mime, headers={"Cache-Control": "no-store"})
    try:
        raw = snapshot(check_root(entry["root"]), entry["path"], entry["signature"])
        if not entry["digest"] or sha256(raw).hexdigest() != entry["digest"]:
            raise ValueError
        if entry["path"].lower().endswith(".pdf"):
            return Response(raw, media_type="application/pdf", headers={"Cache-Control": "no-store"})
        return Response(
            core.thumbnail(core.decode(raw)[0]),
            media_type="image/jpeg",
            headers={"Cache-Control": "no-store"},
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(409, "Tệp thay đổi hoặc chưa sẵn sàng.") from exc
