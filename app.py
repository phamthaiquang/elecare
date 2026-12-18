"""Local Elecare library for one BSS maintenance team."""

import hashlib
import json
import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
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
from pydantic import BaseModel, Field

from classify import CATEGORIES, suggest
from export import archive, notes_csv
from updates import router as update_router
from vision import detect_overlay, erase, recognize, stamp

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
        """)
        if db.execute("INSERT OR IGNORE INTO stations VALUES ('demo','Ảnh minh họa BSS',1)").rowcount:
            samples(db)


@asynccontextmanager
async def lifespan(_app):
    initialize()
    yield


app = FastAPI(title="Elecare BSS", lifespan=lifespan)
app.include_router(update_router)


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
    return photo(find(db, row["id"]))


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
        with Image.open(BytesIO(content), formats=("JPEG", "PNG", "WEBP")) as im:
            if im.width * im.height > MAX_PIXELS or getattr(im, "is_animated", False):
                raise HTTPException(422, "Chỉ nhận ảnh tĩnh tối đa 40 megapixel.")
            return ImageOps.exif_transpose(im).convert("RGB"), Image.MIME[im.format]
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "Ảnh lỗi hoặc sai định dạng. Chọn JPG, PNG hoặc WebP.") from error


def add_image(db, station, name, content, demo=None):
    digest = hashlib.sha256(content).hexdigest()
    existing = db.execute(
        f"SELECT {FIELDS} FROM images WHERE station=? AND digest=?", (station, digest)
    ).fetchone()
    if existing:
        return {"photo": photo(existing), "duplicate": True}
    image, mime = decode(content)
    result = suggest(image)
    box = None if demo else detect_overlay(image)
    item = dict(
        name=name,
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
    db.execute(
        """INSERT OR IGNORE INTO images(id, station, digest, metadata, mime, original, thumb)
                  VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (uuid4().hex, station, digest, json.dumps(item, ensure_ascii=False), mime, content, thumbnail(image)),
    )
    inserted = db.execute("SELECT changes()").fetchone()[0]
    row = db.execute(
        f"SELECT {FIELDS} FROM images WHERE station=? AND digest=?", (station, digest)
    ).fetchone()
    return {"photo": photo(row), "duplicate": not inserted}


def save_note(db, station, item, text):
    key = uuid4().hex
    db.execute(
        "INSERT OR IGNORE INTO notes(id,station,photo,name,text) VALUES (?,?,?,?,?)",
        (key, station, item["id"], item["name"], text),
    )
    return dict(db.execute("SELECT * FROM notes WHERE photo=? AND text=?", (item["id"], text)).fetchone())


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
        dict(r) for r in db.execute("SELECT * FROM notes WHERE station=? ORDER BY rowid DESC", (station,))
    ]


def get_photos(db, station):
    return [
        photo(r)
        for r in db.execute(f"SELECT {FIELDS} FROM images WHERE station=? ORDER BY rowid", (station,))
    ]


@app.get("/api/library")
def library(station: str | None = None):
    with connection() as db:
        db.execute("BEGIN")
        stations = [
            {**r, "demo": bool(r["demo"])} for r in db.execute("SELECT * FROM stations ORDER BY rowid DESC")
        ]
        current = get_station(db, station or stations[0]["id"])
        return {
            "station": current,
            "stations": stations,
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
        raise HTTPException(422, "Nhập mã trạm và kỳ bảo dưỡng.")
    with connection() as db:
        key = uuid4().hex
        try:
            db.execute("INSERT INTO stations VALUES (?,?,0)", (key, name))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Tên bộ ảnh đã tồn tại. Hãy chọn trong danh sách.") from exc
        return get_station(db, key)


@app.post("/api/stations/{station}/upload")
def upload(station: str, file: UploadFile):
    with WORKERS, connection() as db:
        if get_station(db, station)["demo"]:
            raise HTTPException(422, "Hãy tạo bộ ảnh riêng cho trạm.")
        raw = file.file.read(MAX_SIZE + 1)
        if len(raw) > MAX_SIZE:
            raise HTTPException(413, "Ảnh vượt quá 32 MB.")
        name = Path((file.filename or "image").replace(chr(92), "/")).name[:255]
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
        if download:
            stem = Path(item["name"]).stem
            prefix = "MINH-HOA-" if row["station"] == "demo" else ""
            suffix = (
                "-da-sua.png"
                if edited
                else {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[mime]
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


@app.post("/api/photos/{key}/labels")
def labels(key: str, body: Labels):
    cats, angles = set(body.categories), set(body.angles)
    if not cats <= CODES or not angles <= ANGLES or any(a[:2] not in cats for a in angles):
        raise HTTPException(422, "Hạng mục và góc chụp không khớp.")
    if body.approved and not cats:
        raise HTTPException(422, "Chọn hạng mục trước khi duyệt.")
    with connection() as db:
        return update(
            db,
            find(db, key, body.version),
            {"categories": sorted(cats), "angles": sorted(angles), "approved": body.approved},
        )


class Collection(BaseModel):
    version: int
    hasNote: bool


@app.post("/api/photos/{key}/collection")
def collection(key: str, body: Collection):
    with connection() as db:
        return update(db, find(db, key, body.version), {"hasNote": body.hasNote})


class Region(BaseModel):
    version: int
    box: tuple[float, float, float, float] | None = None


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


class Edit(Region):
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


def render(key: str, body: Edit, preview_only: bool):
    with WORKERS, connection() as db:
        row = find(db, key, body.version, body.action != "reset")
        values = {"edited": body.action != "reset", "approved": False, "box": body.box}
        if body.action == "reset":
            original = db.execute("SELECT original FROM images WHERE id=?", (key,)).fetchone()
            image, _ = decode(original[0])
            if preview_only:
                return Response(thumbnail(image), media_type="image/jpeg")
            original_box = photo(row)["originalBox"]
            values.update(text="", box=original_box, hasNote=bool(original_box))
            return update(db, row, values, None, thumbnail(image))
        image, _ = decode(row["content"])
        try:
            if body.action == "erase":
                image = erase(image, body.box, body.mode)
                values.update(hasNote=False, text="")
            else:
                image = stamp(image, body.text, body.box, body.color, body.background, align=body.align)
                values["hasNote"] = True
                values["text"] = body.text.strip()
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if preview_only:
            image.thumbnail((1440, 1440), Image.Resampling.LANCZOS)
            return Response(encode(image, "JPEG"), media_type="image/jpeg")
        return update(db, row, values, encode(image, "PNG"), thumbnail(image))


class NewNote(Region):
    photo: str
    station: str
    text: str = Field(max_length=4000)


@app.post("/api/notes")
def note(body: NewNote):
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "Nhập nội dung ghi chú.")
    with connection() as db:
        row = find(db, body.photo, body.version)
        if row["station"] != body.station:
            raise HTTPException(409, "Ảnh và ghi chú khác bộ ảnh.")
        item = update(db, row, {"text": text, "box": body.box})
        return {"note": save_note(db, body.station, item, text), "photo": item}


@app.delete("/api/notes/{key}")
def delete_note(key: str):
    with connection() as db:
        db.execute("DELETE FROM notes WHERE id=?", (key,))
        return {"ok": True}


class Selection(BaseModel):
    versions: dict[str, int] = Field(min_length=1, max_length=5000)


@app.post("/api/stations/{station}/remove")
def remove(station: str, body: Selection):
    with connection() as db:
        for key, version in body.versions.items():
            if not db.execute(
                "DELETE FROM images WHERE id=? AND station=? AND version=?", (key, station, version)
            ).rowcount:
                raise HTTPException(409, "Danh sách ảnh đã thay đổi. Hãy tải lại trang.")
        return {"removed": len(body.versions)}


@app.get("/api/stations/{station}/notes.csv")
def note_export(station: str):
    with connection() as db:
        return notes_csv(get_notes(db, station))


class Export(BaseModel):
    ids: list[str] | None = None
    original: bool = False


@app.post("/api/stations/{station}/export")
def download(station: str, body: Export):
    with connection() as db:
        db.execute("BEGIN")
        info = get_station(db, station)
        photos, notes = get_photos(db, station), get_notes(db, station)
        if body.ids is not None:
            ids = set(body.ids)
            photos = [item for item in photos if item["id"] in ids]
            if len(photos) != len(ids):
                raise HTTPException(409, "Danh sách ảnh đã thay đổi. Hãy tải lại trang.")
            notes = [n for n in notes if n["photo"] in ids]
        return archive(db, info, photos, notes, body.original)


app.mount("/", StaticFiles(directory=ROOT / "dist", html=True, check_dir=False), name="web")
