"""Local Elecare library for one BSS maintenance team."""

import hashlib
import json
import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from threading import BoundedSemaphore
from typing import Literal
from urllib.parse import quote
from uuid import uuid4

os.environ.setdefault("OMP_THREAD_LIMIT", "1")

from fastapi import FastAPI, HTTPException, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from pydantic import BaseModel, Field, field_validator

import inbox
import review
from classify import CATEGORIES, initialize_learning, learning_count, suggest
from export import archive, notes_csv
from updates import router as update_router
from vision import (
    apply_overlay,
    detect_overlay,
    erase,
    extract_overlay,
    recognize,
    stamp,
)

register_heif_opener()

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv("ELECARE_DATA", ROOT / "data"))
CODES = {c["id"] for c in CATEGORIES}
ANGLES = {a["id"] for c in CATEGORIES for a in c["angles"]}
WORKERS = BoundedSemaphore(2)
MAX_SIZE = 32 * 1024 * 1024
MAX_PIXELS = 40_000_000
FIELDS = "id, station, version, metadata"


@contextmanager
def connection():
    db = sqlite3.connect(DATA / "elecare.db", timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("pragma foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    DATA.mkdir(parents=True, exist_ok=True)
    review.backup_before_upgrade(DATA)
    with connection() as db:
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS stations(
                id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, demo INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS images(
                id TEXT PRIMARY KEY, station TEXT REFERENCES stations(id) NOT NULL,
                digest TEXT NOT NULL, version INTEGER DEFAULT 1,
                metadata TEXT NOT NULL, mime TEXT NOT NULL,
                original BLOB NOT NULL, current BLOB, thumb BLOB NOT NULL,
                UNIQUE(station, digest)
            );
            CREATE TABLE IF NOT EXISTS notes(
                id TEXT PRIMARY KEY, station TEXT REFERENCES stations(id) NOT NULL,
                photo TEXT REFERENCES images(id) ON DELETE SET NULL, name TEXT NOT NULL,
                text TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(photo, text)
            );
            CREATE TABLE IF NOT EXISTS note_sources(
                note TEXT PRIMARY KEY REFERENCES notes(id) ON DELETE CASCADE,
                box TEXT, width INTEGER, height INTEGER, layer BLOB
            );
            CREATE TABLE IF NOT EXISTS search_index(
                photo TEXT PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE, text TEXT NOT NULL
            );
        """)
        initialize_learning(db)
        review.initialize(db)
        inbox.initialize(db)
        # Recover the last known crop for notes saved by 1.1.x. Never use an
        # unrelated crop from a later edit on the same photo.
        db.execute("""
            INSERT OR IGNORE INTO note_sources(note, box, width, height)
            SELECT n.id, json_extract(i.metadata,'$.box'), json_extract(i.metadata,'$.width'),
                   json_extract(i.metadata,'$.height')
              FROM notes n JOIN images i ON i.id=n.photo
             WHERE n.text=json_extract(i.metadata,'$.text')
        """)
        if db.execute("INSERT OR IGNORE INTO stations VALUES ('demo','Ảnh minh họa BSS',1)").rowcount:
            samples(db)


@asynccontextmanager
async def lifespan(_app):
    initialize()
    with inbox.worker():
        yield


app = FastAPI(title="Elecare BSS", lifespan=lifespan)
app.include_router(update_router)
app.include_router(review.router)
app.include_router(inbox.router)


def photo(row):
    return dict(id=row["id"], station=row["station"], version=row["version"], **json.loads(row["metadata"]))


def find(db, key, version=None, with_data=False):
    fields = FIELDS + (", COALESCE(current, original) AS content" if with_data else "")
    row = db.execute(f"SELECT {fields} FROM images WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Ảnh không còn trong thư viện.")
    if version is not None and version != row["version"]:
        raise HTTPException(409, "Ảnh đã thay đổi. Hãy tải lại trang trước khi tiếp tục.")
    return row


def update(db, row, values, content=None, thumb=None):
    item = json.loads(row["metadata"])
    item.update(values)
    fields = "metadata=?, version=version+1"
    params = [json.dumps(item, ensure_ascii=False)]
    if thumb is not None:
        fields += ", current=?, thumb=?"
        params.extend([content, thumb])
    changed = db.execute(
        f"UPDATE images SET {fields} WHERE id=? AND version=?", (*params, row["id"], row["version"])
    )
    if not changed.rowcount:
        raise HTTPException(409, "Ảnh đã thay đổi. Hãy tải lại trang.")
    if thumb is not None:
        db.execute("DELETE FROM search_index WHERE photo=?", (row["id"],))
    result = photo(find(db, row["id"]))
    if thumb is None:
        cached = db.execute("SELECT text FROM search_index WHERE photo=?", (row["id"],)).fetchone()
        if cached:
            result["searchText"] = cached["text"]
    return result


def encode(image, fmt):
    out = BytesIO()
    image.save(out, fmt, quality=91)
    return out.getvalue()


def thumbnail(image):
    small = image.copy()
    small.thumbnail((720, 540), Image.Resampling.LANCZOS)
    return encode(small, "JPEG")


def decode(content):
    try:
        with Image.open(BytesIO(content), formats=("JPEG", "PNG", "WEBP", "HEIF")) as im:
            if im.width * im.height > MAX_PIXELS or getattr(im, "is_animated", False):
                raise HTTPException(422, "Chỉ nhận ảnh tĩnh tối đa 40 megapixel.")
            result = ImageOps.exif_transpose(im).convert("RGB")
            result.info["captured"] = im.getexif().get_ifd(34665).get(36867) or im.getexif().get(36867)
            return result, "image/heif" if im.format == "HEIF" else Image.MIME[im.format]
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "Ảnh lỗi hoặc sai định dạng. Chọn JPG, PNG, HEIC hoặc WebP.") from error


def add_image(db, station, name, content, demo=None):
    digest = hashlib.sha256(content).hexdigest()
    existing = db.execute(
        f"SELECT {FIELDS} FROM images WHERE station=? AND digest=?", (station, digest)
    ).fetchone()
    if existing:
        return {"photo": photo(existing), "duplicate": True}
    image, mime = decode(content)
    managed = db.execute("SELECT 1 FROM dossiers WHERE station=?", (station,)).fetchone()
    # Keep the old upload response for legacy clients without caching proposals.
    hint = suggest(image, db) if not managed and not demo else {}
    if demo:
        result = suggest(image)
    elif hint and not hint.get("learned"):
        result = hint
    else:
        result = dict(categories=[], angles=[], scores={}, reason="Chờ chuẩn bị hồ sơ.")
    box = None if demo else detect_overlay(image)
    item = dict(
        name=name,
        imported=datetime.now(timezone.utc).isoformat(),
        captured=str(image.info.get("captured") or ""),
        width=image.width,
        height=image.height,
        edited=False,
        approved=False,
        text="",
        box=box,
        hasNote=bool(box),
        originalBox=box,
        suggested=result["categories"],
        **result,
    )
    if demo:
        item.update(demo)
    # The full note extent is independent of the crop used for a transcription.
    item["noteBox"] = item["box"]
    item["originalText"] = item["text"]
    db.execute(
        """INSERT OR IGNORE INTO images(id, station, digest, metadata, mime, original, thumb)
                  VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (uuid4().hex, station, digest, json.dumps(item, ensure_ascii=False), mime, content, thumbnail(image)),
    )
    inserted = db.execute("SELECT changes()").fetchone()[0]
    row = db.execute(
        f"SELECT {FIELDS} FROM images WHERE station=? AND digest=?", (station, digest)
    ).fetchone()
    saved = photo(row)
    if inserted and hint:
        saved.update(hint, suggested=hint["categories"])
    return {"photo": saved, "duplicate": not inserted}


NOTE_FIELDS = """
    SELECT n.*, s.box, s.width AS sourceWidth, s.height AS sourceHeight,
           (s.layer IS NOT NULL) AS layer
      FROM notes n LEFT JOIN note_sources s ON n.id=s.note
"""


def note_info(row):
    return {**row, "box": json.loads(row["box"]) if row["box"] else None, "layer": bool(row["layer"])}


def save_note(db, station, item, text, layer=None):
    db.execute(
        "INSERT OR IGNORE INTO notes(id,station,photo,name,text) VALUES (?,?,?,?,?)",
        (uuid4().hex, station, item["id"], item["name"], text),
    )
    key = db.execute("SELECT id FROM notes WHERE photo=? AND text=?", (item["id"], text)).fetchone()[0]
    db.execute(
        """INSERT INTO note_sources(note,box,width,height,layer) VALUES(?,?,?,?,?)
           ON CONFLICT(note) DO UPDATE SET box=excluded.box, width=excluded.width,
                                          height=excluded.height, layer=excluded.layer
           WHERE excluded.layer IS NOT NULL OR note_sources.layer IS NULL""",
        (key, json.dumps(item["box"]), item["width"], item["height"], layer),
    )
    return note_info(db.execute(NOTE_FIELDS + " WHERE n.id=?", (key,)).fetchone())


def samples(db):
    # Synthetic examples live in a separate library with hand-labelled views.
    with Image.open(ROOT / "assets/demo.png") as sheet:
        angles = ["01A", "07B", "04B", "13B", "02A", "08C", "05A", "08D", "03A", "06B", "12A", "09C"]
        for i, angle in enumerate(angles):
            r, c = divmod(i, 4)
            w, h = sheet.width / 4, sheet.height / 3
            tile = sheet.crop(
                (round(c * w) + 2, round(r * h) + 2, round((c + 1) * w) - 2, round((r + 1) * h) - 2)
            )
            meta = {
                "categories": [angle[:2]],
                "angles": [angle],
                "approved": i in (0, 2, 3, 5, 9),
                "reason": "Ảnh minh họa do AI tạo, đã gán nhãn mẫu để thực hành.",
            }
            if i in (0, 1, 3, 6):
                box = [0.025, 0.83, 0.58, 0.135]
                text = f"BSS DEMO  •  08:{i + 12:02}\nẢnh minh họa"
                tile = stamp(tile, text, box)
                meta.update(text=text, box=box, hasNote=True, originalBox=box)
            item = add_image(db, "demo", f"IMG_{4028 + i}.jpg", encode(tile, "JPEG"), meta)["photo"]
            if item["text"]:
                save_note(db, "demo", item, item["text"])


def get_station(db, key):
    row = db.execute("SELECT * FROM stations WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy bộ ảnh.")
    return {**row, "demo": bool(row["demo"])}


def get_notes(db, station):
    return [
        note_info(r) for r in db.execute(NOTE_FIELDS + " WHERE n.station=? ORDER BY n.rowid DESC", (station,))
    ]


def get_photos(db, station):
    return [
        {**photo(r), "searchText": r["searchText"]}
        for r in db.execute(
            f"""SELECT {FIELDS}, s.text AS searchText FROM images i
                LEFT JOIN search_index s ON s.photo=i.id WHERE station=? ORDER BY i.rowid""",
            (station,),
        )
    ]


def folders(db):
    rows = db.execute("""
        SELECT f.*, COUNT(i.id) AS count,
               COALESCE(SUM(json_extract(i.metadata,'$.approved')),0) AS approvedCount,
               (SELECT '/api/photos/' || id || '/thumb?v=' || version FROM images
                  WHERE station=f.id ORDER BY rowid DESC LIMIT 1) AS cover
          FROM stations f LEFT JOIN images i ON i.station=f.id
         GROUP BY f.rowid ORDER BY f.rowid DESC
    """)
    return [{**row, "demo": bool(row["demo"])} for row in rows]


@app.get("/api/library")
def library(station: str | None = None):
    with connection() as db:
        db.execute("BEGIN")
        stations = folders(db)
        current = get_station(db, station or stations[0]["id"])
        return {
            "station": current,
            "trainingCount": learning_count(db),
            "stations": stations,
            **review.summary(db, current["id"], stations),
            "categories": CATEGORIES,
            "photos": get_photos(db, current["id"]),
            "notes": get_notes(db, current["id"]),
        }


class NewStation(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@app.post("/api/stations")
def create_station(body: NewStation):
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(422, "Nhập mã trạm.")
    with connection() as db:
        key = uuid4().hex
        try:
            db.execute("INSERT INTO stations VALUES (?,?,0)", (key, name))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Tên thư mục đã tồn tại. Hãy chọn trong danh sách.") from exc
        return get_station(db, key)


@app.post("/api/stations/{station}/rename")
def rename(station: str, body: NewStation):
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(422, "Nhập tên thư mục trạm.")
    with connection() as db:
        if get_station(db, station)["demo"]:
            raise HTTPException(422, "Không thể đổi tên thư mục minh họa.")
        try:
            db.execute("UPDATE stations SET name=? WHERE id=?", (name, station))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Tên thư mục đã tồn tại.") from exc
        return get_station(db, station)


@app.post("/api/stations/{station}/upload")
def upload(station: str, file: UploadFile):
    with WORKERS, connection() as db:
        if get_station(db, station)["demo"]:
            raise HTTPException(422, "Hãy tạo thư mục riêng cho trạm.")
        raw = file.file.read(MAX_SIZE + 1)
        if len(raw) > MAX_SIZE:
            raise HTTPException(413, "Ảnh vượt quá 32 MB.")
        name = Path((file.filename or "image").replace(chr(92), "/")).name[:255]
        if name.lower().endswith(".pdf"):
            return review.add_document(db, station, name, raw)
        return add_image(db, station, name, raw)


@app.get("/api/photos/{key}/{kind}")
def file(key: str, kind: Literal["thumb", "original", "current"], download: bool = False):
    column = {"thumb": "thumb", "original": "original", "current": "COALESCE(current,original)"}[kind]
    with connection() as db:
        row = db.execute(
            f"SELECT {column} AS content, metadata, mime, station FROM images WHERE id=?", (key,)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy ảnh.")
        item = json.loads(row["metadata"])
        edited = kind == "current" and item["edited"]
        mime = "image/jpeg" if kind == "thumb" else "image/png" if edited else row["mime"]
        headers = {"Cache-Control": "private, no-cache"}
        if not download and mime == "image/heif":
            # Chromium on Windows cannot reliably display HEIC. Serve a view only.
            return Response(
                encode(decode(row["content"])[0], "JPEG"), media_type="image/jpeg", headers=headers
            )
        if download:
            stem = Path(item["name"]).stem
            prefix = "MINH-HOA-" if row["station"] == "demo" else ""
            suffix = (
                "-da-sua.png"
                if edited
                else {
                    "image/jpeg": ".jpg",
                    "image/png": ".png",
                    "image/webp": ".webp",
                    "image/heif": ".heic",
                }[mime]
            )
            headers["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(
                prefix + stem + suffix, safe=""
            )
        return Response(row["content"], media_type=mime, headers=headers)


class Labels(BaseModel):
    categories: list[str]
    angles: list[str]
    approved: bool
    version: int
    cabinet: int | None = Field(default=None, ge=1, le=100)
    intent: Literal["approve", "draft", "revoke"] | None = None


@app.post("/api/photos/{key}/labels")
def labels(key: str, body: Labels):
    with WORKERS, connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = find(db, key, body.version)
        return review.save_labels(db, row, body)


class Collection(BaseModel):
    version: int
    hasNote: bool


@app.post("/api/photos/{key}/collection")
def collection(key: str, body: Collection):
    with connection() as db:
        row = find(db, key, body.version)
        if photo(row).get("annotation"):
            raise HTTPException(409, "Gỡ lớp Elecare trước khi đổi nhóm.")
        if not body.hasNote and photo(row).get("partialNote"):
            raise HTTPException(409, "Ảnh mới xóa một phần. Hãy xóa hết note trước khi chuyển nhóm.")
        return update(db, row, {"hasNote": body.hasNote, "sourceHasNote": body.hasNote})


class Region(BaseModel):
    version: int
    box: tuple[float, float, float, float] | None = None

    @field_validator("box")
    @classmethod
    def validate_box(cls, box):
        if box is not None:
            x, y, w, h = box
            if not (0 <= x < x + w <= 1.00001 and 0 <= y < y + h <= 1.00001):
                raise HTTPException(422, "Vùng note phải nằm trong ảnh.")
        return box


@app.post("/api/photos/{key}/ocr")
def ocr(key: str, body: Region):
    with WORKERS, connection() as db:
        row = find(db, key, body.version, True)
        image, _ = decode(row["content"])
        try:
            return recognize(image, body.box)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(422, "Không đọc được chữ. Hãy khoanh vùng nhỏ hơn và thử lại.") from exc


@app.post("/api/photos/{key}/index")
def index_photo(key: str, body: Region):
    # Index on demand, including photos imported before 1.2. Never change
    # the user's saved text or invalidate an open editor just for a search.
    with WORKERS, connection() as db:
        row = find(db, key, body.version, True)
        cached = db.execute("SELECT text FROM search_index WHERE photo=?", (key,)).fetchone()
        if cached:
            return {"text": cached[0]}
        image, _ = decode(row["content"])
        try:
            text = recognize(image, photo(row)["box"])["text"]
        except (RuntimeError, ValueError, OSError) as exc:
            raise HTTPException(422, "Không lập được chỉ mục cho ảnh.") from exc
        db.execute(
            """INSERT OR IGNORE INTO search_index(photo,text)
               SELECT id, ? FROM images WHERE id=? AND version=?""",
            (text, key, body.version),
        )
        return {"text": text}


class Edit(Region):
    noteId: str | None = None
    preserveAspect: bool = True
    useLayer: bool = False
    action: Literal["erase", "stamp", "reset"]
    text: str = Field(default="", max_length=4000)
    color: str = Field(default="#ffffff", pattern="^#[a-fA-F0-9]{6}$")
    background: bool = False
    align: Literal["left", "right"] = "right"
    mode: Literal["area", "text"] = "text"


@app.post("/api/photos/{key}/preview")
def preview(key: str, body: Edit):
    return render(key, body, True)


@app.post("/api/photos/{key}/edit")
def edit(key: str, body: Edit):
    return render(key, body, False)


def stamp_note(db, item, image, body):
    # Moving a stamped image to the other collection does not erase pixels.
    stamped = item.get("stamped", item["edited"] and bool(item["text"]))
    if item["hasNote"] or item.get("partialNote") or stamped or detect_overlay(image):
        raise HTTPException(409, "Ảnh còn note. Hãy xóa note cũ trước khi ghép để tránh chồng chữ.")
    box, text = body.box, body.text.strip()
    if body.noteId:
        source = db.execute(
            """SELECT n.text, s.box, s.layer FROM notes n LEFT JOIN note_sources s ON s.note=n.id
               WHERE n.id=? AND n.station=?""",
            (body.noteId, item["station"]),
        ).fetchone()
        if not source:
            raise HTTPException(409, "Note không còn trong thư mục này. Hãy chọn lại.")
        if not box and source["box"]:
            box = json.loads(source["box"])
        if body.useLayer:
            if not source["layer"] or (text and text != source["text"]):
                raise HTTPException(409, "Nội dung đã thay đổi. Hãy chọn chế độ ghép văn bản.")
            with Image.open(BytesIO(source["layer"])) as layer:
                return apply_overlay(image, layer, box, body.preserveAspect), box, source["text"]
        text = text or source["text"]
    elif body.useLayer:
        raise HTTPException(422, "Chọn note trong kho để ghép lớp chữ gốc.")
    return stamp(image, text, box, body.color, body.background, align=body.align), box, text


def note_extent(item):
    # Old libraries have no noteBox. On an unedited image the original
    # detection is a better bound than a subsequently saved one-line crop.
    if "noteBox" in item:
        return item["noteBox"]
    if not item["edited"] and item["originalBox"]:
        return item["originalBox"]
    return item["box"] if item["hasNote"] or item.get("stamped") else None


def covers_note(box, extent, width, height):
    if not extent:
        return True
    x, y, w, h = box
    left, top, ew, eh = extent
    # Allow for a one-pixel difference when re-drawing a scaled rectangle.
    return (
        x <= left + 1 / width
        and y <= top + 1 / height
        and x + w >= left + ew - 1 / width
        and y + h >= top + eh - 1 / height
    )


def render(key: str, body: Edit, preview_only: bool):
    with WORKERS, connection() as db:
        row = find(db, key, body.version, body.action != "reset")
        item = photo(row)
        if item.get("annotation") or (body.action != "reset" and review.dossier(db, item["station"])):
            raise HTTPException(409, "Dùng lớp ghi chú Elecare để giữ nguyên chữ trên ảnh gốc.")
        original_text = item.get("originalText", "" if item["edited"] else item["text"])
        values = {
            "edited": body.action != "reset",
            "stamped": body.action == "stamp",
            "originalText": original_text,
            "partialNote": False,
            "approved": False,
            "box": body.box,
        }
        if body.action == "reset":
            original = db.execute("SELECT original FROM images WHERE id=?", (key,)).fetchone()
            image, _ = decode(original[0])
            if preview_only:
                return Response(thumbnail(image), media_type="image/jpeg")
            original_box = item["originalBox"]
            values.update(
                text=original_text, box=original_box, noteBox=original_box, hasNote=bool(original_box)
            )
            return update(db, row, values, None, thumbnail(image))
        image, _ = decode(row["content"])
        try:
            if body.action == "erase":
                extent = note_extent(item) or detect_overlay(image)
                image = erase(image, body.box, body.mode)
                # A partial erase can make detection fail on a small photo.
                # Retain the original footprint for the next clean-up pass.
                remaining = detect_overlay(image) if covers_note(body.box, extent, *image.size) else extent
                values.update(
                    hasNote=bool(remaining),
                    partialNote=bool(remaining),
                    text="",
                    box=remaining or body.box,
                    noteBox=remaining,
                )
            else:
                image, box, text = stamp_note(db, item, image, body)
                values.update(hasNote=True, text=text, box=box, noteBox=box)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if preview_only:
            image.thumbnail((1440, 1440), Image.Resampling.LANCZOS)
            headers = {"X-Elecare-Partial-Note": "1"} if values["partialNote"] else {}
            return Response(encode(image, "JPEG"), media_type="image/jpeg", headers=headers)
        return update(db, row, values, encode(image, "PNG"), thumbnail(image))


class NewNote(Region):
    useLayer: bool = False
    photo: str
    station: str
    text: str = Field(max_length=4000)


@app.post("/api/notes")
def note(body: NewNote):
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "Nhập nội dung ghi chú.")
    with WORKERS, connection() as db:
        row = find(db, body.photo, body.version, body.useLayer)
        if photo(row).get("annotation"):
            raise HTTPException(409, "Gỡ lớp Elecare trước khi lưu nội dung OCR gốc.")
        if row["station"] != body.station:
            raise HTTPException(409, "Ảnh và ghi chú khác bộ ảnh.")
        layer = None
        if body.useLayer and body.box:
            image, _ = decode(row["content"])
            try:
                glyphs = extract_overlay(image, body.box)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            if glyphs is not None:
                layer = encode(glyphs, "PNG")
        current = photo(row)
        extent = note_extent(current)
        values = {"text": text, "box": body.box, "noteBox": extent}
        if not current["edited"]:
            values["originalText"] = text
        if body.box and not extent and (current["hasNote"] or layer):
            values["noteBox"] = body.box
        if layer:
            values.update(hasNote=True, sourceHasNote=True)
        item = update(db, row, values)
        return {"note": save_note(db, body.station, item, text, layer), "photo": item}


@app.get("/api/notes/{key}/layer")
def layer_preview(key: str):
    with connection() as db:
        row = db.execute("SELECT layer FROM note_sources WHERE note=?", (key,)).fetchone()
        if not row or not row[0]:
            raise HTTPException(404, "Chưa có lớp chữ gốc.")
        return Response(row[0], media_type="image/png", headers={"Cache-Control": "no-store"})


@app.delete("/api/notes/{key}")
def delete_note(key: str):
    with connection() as db:
        db.execute("DELETE FROM notes WHERE id=?", (key,))
        return {"ok": True}


class Selection(BaseModel):
    versions: dict[str, int] = Field(min_length=1, max_length=5000)


class Move(Selection):
    target: str


@app.post("/api/stations/{station}/move")
def move(station: str, body: Move):
    with connection() as db:
        if station == body.target or get_station(db, station)["demo"] or get_station(db, body.target)["demo"]:
            raise HTTPException(422, "Hãy chọn hai thư mục trạm khác nhau, ngoài thư mục minh họa.")
        for key, version in body.versions.items():
            try:
                changed = db.execute(
                    "UPDATE images SET station=?, version=version+1 WHERE id=? AND station=? AND version=?",
                    (body.target, key, station, version),
                )
            except sqlite3.IntegrityError as exc:
                raise HTTPException(409, "Thư mục đích có ảnh trùng. Chưa chuyển ảnh nào.") from exc
            if changed.rowcount != 1:
                raise HTTPException(409, "Danh sách ảnh đã thay đổi. Chưa chuyển ảnh nào.")
            review.on_move(db, key)
            db.execute("UPDATE notes SET station=? WHERE photo=?", (body.target, key))
        return {"moved": len(body.versions)}


@app.post("/api/stations/{station}/remove")
def remove(station: str, body: Selection):
    with connection() as db:
        for key, version in body.versions.items():
            if not db.execute(
                "DELETE FROM images WHERE id=? AND station=? AND version=?", (key, station, version)
            ).rowcount:
                raise HTTPException(409, "Danh sách ảnh đã thay đổi. Hãy tải lại trang.")
            db.execute("DELETE FROM unverified_examples WHERE photo=?", (key,))
        return {"removed": len(body.versions)}


@app.get("/api/stations/{station}/notes.csv")
def note_export(station: str):
    with connection() as db:
        return notes_csv(get_notes(db, station))


class Export(BaseModel):
    ids: list[str] | None = None
    versions: dict[str, int] | None = None
    original: bool = False
    approvedOnly: bool = False


@app.post("/api/stations/{station}/export")
def download(station: str, body: Export):
    with connection() as db:
        db.execute("BEGIN")
        info = get_station(db, station)
        if p := review.dossier(db, station):
            info["name"] = f"{p['code']} · {p['first']} – {p['last']} · Lần {p['visit']}"
        photos, notes = get_photos(db, station), get_notes(db, station)
        if body.ids is not None:
            ids = set(body.ids)
            photos = [item for item in photos if item["id"] in ids]
            if len(photos) != len(ids):
                raise HTTPException(409, "Danh sách ảnh đã thay đổi. Hãy tải lại trang.")
            notes = [n for n in notes if n["photo"] in ids]
        # Compare before filtering, inside the same read transaction as the
        # image bytes and both CSVs. Older clients may omit the snapshot.
        if body.versions is not None and body.versions != {p["id"]: p["version"] for p in photos}:
            raise HTTPException(409, "Ảnh đã thay đổi. Hãy kiểm tra lại danh sách trước khi xuất.")
        if body.approvedOnly:
            photos = [item for item in photos if item["approved"]]
            ids = {item["id"] for item in photos}
            notes = [n for n in notes if n["photo"] in ids]
        if not photos:
            raise HTTPException(422, "Không có ảnh phù hợp để xuất.")
        return archive(db, info, photos, notes, body.original)


app.mount("/", StaticFiles(directory=ROOT / "dist", html=True, check_dir=False), name="web")
