"""Export the selected station's photos and notes, keeping the originals intact."""

import csv
import io
import re
import sqlite3
import unicodedata
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from fastapi import HTTPException
from fastapi.responses import FileResponse, Response
from starlette.background import BackgroundTask

from classify import CATEGORIES

_FOLDERS = {c["id"]: c["id"] + " - " + c["name"].replace(" / ", " - ") for c in CATEGORIES}
_EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/heif": ".heic"}


def _safe_name(name: str) -> str:
    name = unicodedata.normalize("NFC", name)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:60].rstrip(" .")
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)", name, re.IGNORECASE):
        name = "_" + name
    return name or "BSS"


def _photo_name(name: str, mime: str, used: set[str]) -> str:
    stem = _safe_name(Path(name.replace("\\", "/")).stem)
    extension = _EXTENSIONS[mime]
    if mime == "image/jpeg" and name.lower().endswith(".jpeg"):
        extension = ".jpeg"
    filename = stem + extension
    number = 1
    while filename.casefold() in used:
        number += 1
        filename = f"{stem} ({number}){extension}"
    used.add(filename.casefold())
    return filename


def _csv_cell(value):
    # Treat filenames and OCR notes as text when a spreadsheet opens the CSV.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _csv(rows: list) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    for row in rows:
        writer.writerow(map(_csv_cell, row))
    return output.getvalue().encode("utf-8-sig")


def _notes(notes: list[dict]) -> bytes:
    rows = [("Ảnh nguồn", "Nội dung ghi chú", "Ngày lưu", "ID ảnh")]
    rows.extend((n["name"], n["text"], n["created"], n["photo"] or "") for n in notes)
    return _csv(rows)


def notes_csv(notes: list[dict]) -> Response:
    return Response(
        _notes(notes),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="ghi-chu.csv"'},
    )


def _write_photos(
    zipped: ZipFile, db: sqlite3.Connection, prefix: str, station: dict, photos: list[dict], original: bool
) -> None:
    rows = [
        (
            "Trạm / kỳ",
            "Tên ảnh gốc",
            "Tên tệp xuất",
            "Hạng mục VOMS",
            "Góc ảnh",
            "Trạng thái",
            "Bản xuất",
            "Ghi chú",
            "ID ảnh",
            "Nguồn ghi chú",
            "Thời điểm chụp (EXIF)",
            "Thời điểm nhập",
            "Tủ",
            "Ghi chú Elecare",
        )
    ]
    used = set()
    for photo in photos:
        if photo["station"] != station["id"]:
            raise HTTPException(422, "Ảnh thuộc trạm hoặc kỳ bảo dưỡng khác.")
        image = db.execute("SELECT original, current, mime FROM images WHERE id=?", (photo["id"],)).fetchone()
        if image is None:
            raise HTTPException(409, "Ảnh đã bị xóa. Hãy tải lại thư viện.")
        edited = not original and image["current"] is not None
        text = photo["text"] if edited else photo.get("originalText", "" if photo["edited"] else photo["text"])
        if text:
            source = "Bản hiện tại" if edited else "Ảnh gốc"
        else:
            source = "Chưa trích xuất" if not edited or photo["hasNote"] else "Đã xóa note"
        if edited and photo.get("annotation"):
            raw_name = _photo_name(photo["name"], image["mime"], set())
            zipped.writestr(prefix + "Anh-goc/" + photo["id"] + "/" + raw_name, image["original"])
            text = photo.get("originalText", "")
            source = "Ảnh gốc" if text else "Chưa trích xuất"
        filename = _photo_name(photo["name"], "image/png" if edited else image["mime"], used)
        folders = [_FOLDERS[code] for code in photo["categories"]] or ["Chưa phân loại"]
        for folder in folders:
            zipped.writestr(
                prefix + folder + "/" + filename, image["current"] if edited else image["original"]
            )
        rows.append(
            (
                station["name"],
                photo["name"],
                filename,
                " | ".join(folders),
                " | ".join(photo["angles"]),
                "Đã duyệt" if photo["approved"] else "Chờ duyệt",
                "Đã chỉnh sửa" if edited else "Ảnh gốc",
                text,
                photo["id"],
                source,
                photo.get("captured", ""),
                photo.get("imported", ""),
                photo.get("cabinet") or "",
                (photo.get("annotation") or {}).get("text", "") if edited else "",
            )
        )
    zipped.writestr(prefix + "phan-loai.csv", _csv(rows))


def archive(
    db: sqlite3.Connection, station: dict, photos: list[dict], notes: list[dict], original: bool
) -> FileResponse:
    prefix = "ANH-MINH-HOA/" if station["demo"] else ""
    name = ("ANH-MINH-HOA-" if station["demo"] else "") + _safe_name(station["name"])
    name += "-goc.zip" if original else "-hien-tai.zip"
    with NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        with ZipFile(path, "w") as zipped:
            _write_photos(zipped, db, prefix, station, photos, original)
            zipped.writestr(prefix + "ghi-chu.csv", _notes(notes))
        return FileResponse(
            path,
            media_type="application/zip",
            filename=name,
            background=BackgroundTask(path.unlink, missing_ok=True),
        )
    except Exception:
        path.unlink(missing_ok=True)
        raise
