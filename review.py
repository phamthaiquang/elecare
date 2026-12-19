"""Visit metadata, local evidence, explicit training approvals and reversible edits."""

import json
import os
import re
import sqlite3
from datetime import UTC, date, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Literal
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from pypdf import PdfReader

from classify import TRAINABLE, learn, suggest
from vision import stamp

router = APIRouter(prefix="/api")
SCHEMA_VERSION = 3
MONTH = r"[1-9]\d{3}-(?:0[1-9]|1[0-2])"
CODE = r"[A-Z][A-Z0-9]*(?:[.-][A-Z0-9]+)*\d"
Folder = re.compile(rf"({CODE})_({MONTH})_({MONTH})(?:_L([1-9]\d*))?", re.IGNORECASE | re.ASCII)


def backup_before_upgrade(data: Path):
    path = data / "elecare.db"
    if not path.exists() or not path.stat().st_size:
        return
    source = sqlite3.connect(path)
    try:
        if source.execute("PRAGMA user_version").fetchone()[0] >= SCHEMA_VERSION:
            return
        directory = data / "backups"
        directory.mkdir(exist_ok=True)
        tmp = directory / f"{uuid4().hex}.tmp"
        target = sqlite3.connect(tmp)
        try:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Bản sao thư viện chưa đạt kiểm tra toàn vẹn.")
        finally:
            target.close()
        os.replace(tmp, tmp.with_suffix(".before-workspace.db"))
    finally:
        source.close()


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS dossiers(
            station TEXT PRIMARY KEY REFERENCES stations(id),
            code TEXT NOT NULL, kind TEXT NOT NULL, first TEXT NOT NULL, last TEXT NOT NULL,
            visit INTEGER NOT NULL, service TEXT, ticket TEXT, cabinets INTEGER,
            excluded TEXT NOT NULL, bbkk INTEGER NOT NULL, version INTEGER NOT NULL,
            UNIQUE(code,first,last,visit)
        );
        CREATE TABLE IF NOT EXISTS documents(
            id TEXT PRIMARY KEY, station TEXT NOT NULL REFERENCES stations(id),
            name TEXT NOT NULL, digest TEXT NOT NULL, original BLOB NOT NULL,
            pages INTEGER NOT NULL, kind TEXT, approved INTEGER DEFAULT 0,
            version INTEGER DEFAULT 1, imported TEXT NOT NULL, UNIQUE(station,digest)
        );
        CREATE TABLE IF NOT EXISTS undo_log(
            station TEXT PRIMARY KEY REFERENCES stations(id), token TEXT, action TEXT, records TEXT
        );
        CREATE TABLE IF NOT EXISTS templates(
            id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, text TEXT NOT NULL, box TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS unverified_examples(
            photo TEXT PRIMARY KEY, backbone TEXT, embedding BLOB, labels TEXT
        );
    """)
    db.execute("BEGIN IMMEDIATE")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version >= SCHEMA_VERSION:
        db.commit()
        return
    # Neither 1.2.1 nor the first workspace build recorded separate consent to train.
    # Keep both the old examples and the user's report approvals.
    db.execute("INSERT OR IGNORE INTO unverified_examples SELECT * FROM corrections")
    db.execute("DELETE FROM corrections")
    if version < 2:
        # Only untouched automatic predictions can be identified unambiguously.
        # Keep their original values archived. Never clear a user-edited label.
        db.execute("""UPDATE images SET metadata=json_set(metadata,
                   '$.legacySuggestion',json_object('categories',json_extract(metadata,'$.categories'),
                     'angles',json_extract(metadata,'$.angles')),
                   '$.categories',json('[]'),'$.angles',json('[]'),'$.suggested',json('[]'),
                   '$.learned',json('false'),'$.reason','Chờ chuẩn bị hồ sơ.')
                   WHERE version=1 AND json_extract(metadata,'$.learned')=1
                   AND NOT json_extract(metadata,'$.approved') AND station!='demo'""")
        db.execute("""UPDATE images SET metadata=json_set(metadata,
                   '$.manualLabels',json('true'),'$.learned',json('false'),
                   '$.reason','Nhãn cũ cần đối chiếu lại.')
                   WHERE json_extract(metadata,'$.learned')=1""")
    db.execute("""UPDATE images SET metadata=json_remove(metadata,'$.trainingSample','$.trainingLabels')
                  WHERE json_extract(metadata,'$.trainingSample') IS NOT NULL""")
    db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
    db.commit()


def dossier(db, station):
    row = db.execute("SELECT * FROM dossiers WHERE station=?", (station,)).fetchone()
    return unpack(row) if row else None


def unpack(row):
    return {**row, "excluded": json.loads(row["excluded"]), "bbkk": bool(row["bbkk"])}


def summary(db, station, stations):
    cases = {r["station"]: unpack(r) for r in db.execute("SELECT * FROM dossiers")}
    docs = {}
    for row in db.execute(
        "SELECT id,station,name,pages,kind,approved,version,imported FROM documents ORDER BY rowid"
    ):
        docs.setdefault(row["station"], []).append({**row, "approved": bool(row["approved"])})
    evidence = {}
    for row in db.execute("""SELECT i.station, json_extract(i.metadata,'$.cabinet') AS cabinet,
                         a.value AS angle FROM images i, json_each(i.metadata,'$.angles') a
                         JOIN dossiers d ON d.station=i.station"""):
        unit = row["cabinet"] if per_cabinet(row["angle"]) else 0
        evidence.setdefault(row["station"], set()).add(f"{unit}/{row['angle']}")
    for s in stations:
        profile = cases.get(s["id"])
        if profile:
            s["missingCount"] = sum(
                v == "required" and k not in evidence.get(s["id"], set())
                for k, v in profile["excluded"].items()
            )
        s["profile"] = cases.get(s["id"])
        s["documents"] = docs.get(s["id"], [])
    undo = db.execute("SELECT token,action FROM undo_log WHERE station=?", (station,)).fetchone()
    return {
        "profile": cases.get(station),
        "documents": docs.get(station, []),
        "undo": dict(undo) if undo else None,
        "templates": [
            {**r, "box": json.loads(r["box"])}
            for r in db.execute("SELECT * FROM templates ORDER BY rowid DESC")
        ],
        "quarantined": db.execute("SELECT COUNT(*) FROM unverified_examples").fetchone()[0],
        "trainable": sorted(TRAINABLE),
    }


class Profile(BaseModel, extra="forbid"):
    code: str = Field(min_length=2, max_length=36, pattern=f"^{CODE}$")
    kind: Literal["BSS", "EV"]
    first: str = Field(pattern=f"^{MONTH}$")
    last: str = Field(pattern=f"^{MONTH}$")
    visit: int = Field(ge=1, le=999)
    service: date | None = None
    ticket: str = Field(default="", max_length=100)
    cabinets: int | None = Field(default=None, ge=1, le=100)
    excluded: dict[str, Literal["absent", "unknown", "required"]] = Field(
        default_factory=dict, max_length=5000
    )
    bbkk: bool = True
    version: int = Field(default=0, ge=0)


def per_cabinet(angle):
    return angle[:2] in ("08", "10") or angle == "13A"


@router.post("/dossiers/{station}")
def profile(station: str, body: Profile):
    import app as core

    if body.first > body.last:
        raise HTTPException(422, "Kỳ kết thúc phải từ tháng bắt đầu trở đi.")
    for key in body.excluded:
        unit, _, angle = key.partition("/")
        if (
            angle not in core.ANGLES
            or not re.fullmatch(r"0|[1-9][0-9]{0,2}", unit)
            or int(unit) > (body.cabinets or 0)
            or bool(int(unit)) != per_cabinet(angle)
        ):
            raise HTTPException(422, "Kiểm tra lại góc và số tủ trong danh sách.")
    with core.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        if station == "new":
            if body.version:
                raise HTTPException(409, "Phiên bản hồ sơ không hợp lệ.")
            station = uuid4().hex
            name = f"{body.code} · {body.first} – {body.last} · Lần {body.visit}"
            if db.execute("SELECT 1 FROM stations WHERE name=?", (name,)).fetchone():
                name += " · " + station[:6]
            db.execute("INSERT INTO stations VALUES (?,?,0)", (station, name))
        if core.get_station(db, station)["demo"]:
            raise HTTPException(422, "Hãy chọn thư mục ngoài bộ minh họa.")
        old = dossier(db, station)
        if (old or {}).get("version", 0) != body.version:
            raise HTTPException(409, "Hồ sơ đã thay đổi. Hãy tải lại.")
        if old and any(old[k] != getattr(body, k) for k in ("code", "first", "last", "visit", "kind")):
            raise HTTPException(409, "Không đổi định danh của hồ sơ đã ánh xạ.")
        if (
            old
            and (body.cabinets or 0) < (old["cabinets"] or 0)
            and db.execute(
                """SELECT 1 FROM images WHERE station=? AND
                   max(coalesce(json_extract(metadata,'$.cabinet'),0),
                       coalesce(json_extract(metadata,'$.approvedLabels.cabinet'),0))>?""",
                (station, body.cabinets or 0),
            ).fetchone()
        ):
            raise HTTPException(409, "Còn ảnh thuộc tủ cần bỏ. Kiểm tra lại các liên kết.")
        try:
            db.execute(
                """INSERT INTO dossiers VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                      ON CONFLICT(station) DO UPDATE SET service=excluded.service,ticket=excluded.ticket,
                      cabinets=excluded.cabinets,excluded=excluded.excluded,bbkk=excluded.bbkk,version=excluded.version""",
                (
                    station,
                    body.code,
                    body.kind,
                    body.first,
                    body.last,
                    body.visit,
                    body.service.isoformat() if body.service else None,
                    body.ticket.strip(),
                    body.cabinets,
                    json.dumps(body.excluded),
                    int(body.bbkk),
                    body.version + 1,
                ),
            )
        except sqlite3.IntegrityError as e:
            raise HTTPException(409, "Mã trạm, kỳ và lần bảo dưỡng đã tồn tại. Hãy chọn đúng hồ sơ.") from e
        return dossier(db, station)


def pdf_pages(raw):
    try:
        if not raw.startswith(b"%PDF-") or not raw.rstrip().endswith(b"%%EOF"):
            raise ValueError
        reader = PdfReader(BytesIO(raw), strict=True)
        if reader.is_encrypted or not 0 < len(reader.pages) <= 300:
            raise ValueError
        for page in reader.pages:
            if page.mediabox.width <= 0 or page.mediabox.height <= 0:
                raise ValueError
            page.get_contents()
        return len(reader.pages)
    except Exception as exc:
        raise HTTPException(422, "PDF thiếu dữ liệu, bị khóa, hỏng hoặc quá 300 trang.") from exc


def add_document(db, station, name, raw):
    digest = sha256(raw).hexdigest()
    existing = db.execute(
        "SELECT id FROM documents WHERE station=? AND digest=?", (station, digest)
    ).fetchone()
    if existing:
        return {"document": existing[0], "duplicate": True}
    pages = pdf_pages(raw)
    key = uuid4().hex
    db.execute(
        """INSERT OR IGNORE INTO documents(id,station,name,digest,original,pages,imported)
        VALUES (?,?,?,?,?,?,?)""",
        (key, station, name, digest, raw, pages, datetime.now(UTC).isoformat()),
    )
    stored = db.execute(
        "SELECT id FROM documents WHERE station=? AND digest=?", (station, digest)
    ).fetchone()[0]
    return {"document": stored, "duplicate": stored != key}


@router.get("/documents/{key}")
def document(key: str):
    import app as core

    with core.connection() as db:
        row = db.execute("SELECT original,name FROM documents WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "Không có biên bản này.")
        return Response(
            row[0],
            media_type="application/pdf",
            headers={
                "Content-Disposition": "inline; filename*=UTF-8''" + quote(row[1], safe=""),
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )


class DocReview(BaseModel):
    version: int
    kind: Literal["BBBD", "BBKK"] | None
    approved: bool


@router.post("/documents/{key}")
def review_doc(key: str, body: DocReview):
    import app as core

    if body.approved and not body.kind:
        raise HTTPException(422, "Xác nhận loại biên bản trước khi duyệt.")
    with core.connection() as db:
        if not db.execute(
            "UPDATE documents SET kind=?, approved=?, version=version+1 WHERE id=? AND version=?",
            (body.kind, body.approved, key, body.version),
        ).rowcount:
            raise HTTPException(409, "Tài liệu đã thay đổi. Hãy tải lại.")
        return {"ok": True}


def save_labels(db, row, body):
    import app as core

    cats, angles = set(body.categories), set(body.angles)
    if not cats <= core.CODES or not angles <= core.ANGLES or any(a[:2] not in cats for a in angles):
        raise HTTPException(422, "Hạng mục và góc chụp không khớp.")
    item = core.photo(row)
    key, station = item["id"], item["station"]
    profile = dossier(db, station)
    labels = {"categories": sorted(cats), "angles": sorted(angles), "cabinet": body.cabinet}
    changed = any(item.get(k) != v for k, v in labels.items())
    intent = body.intent or (
        "approve" if body.approved else "revoke" if item["approved"] and not changed else "draft"
    )
    if (intent == "approve") != body.approved:
        raise HTTPException(422, "Trạng thái duyệt không khớp.")
    if body.cabinet and body.cabinet > ((profile or {}).get("cabinets") or 0):
        raise HTTPException(422, "Xác nhận số tủ trong hồ sơ trước.")
    values = {
        **labels,
        "approved": body.approved,
        "manualLabels": True,
        "learned": False,
        "reason": "Nhãn do người dùng chọn.",
    }
    if intent == "approve":
        if not cats:
            raise HTTPException(422, "Chọn hạng mục trước khi duyệt.")
        if profile and any(per_cabinet(a) for a in angles) and not body.cabinet:
            raise HTTPException(422, "Chọn tủ cho góc chụp này.")
        values["approvedLabels"] = labels
    elif intent == "revoke":
        db.execute("DELETE FROM corrections WHERE photo=?", (key,))
        values.update(trainingSample=False, trainingLabels=None, approvedLabels=None)
    return core.update(db, row, values)


class TrainingChoice(BaseModel, extra="forbid"):
    version: int = Field(ge=1)
    action: Literal["confirm", "remove"]
    categories: set[str] = Field(default_factory=set)
    angles: set[str] = Field(default_factory=set)


@router.post("/photos/{key}/training")
def training(key: str, body: TrainingChoice):
    """Only a separate, explicit confirmation may replace the active example."""
    import app as core

    with core.WORKERS, core.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = core.find(db, key, body.version)
        item = core.photo(row)
        if body.action == "remove":
            db.execute("DELETE FROM corrections WHERE photo=?", (key,))
            return core.update(db, row, {"trainingSample": False, "trainingLabels": None})
        if core.get_station(db, item["station"])["demo"]:
            raise HTTPException(422, "Ảnh minh họa không dùng để huấn luyện.")
        approved = item.get("approvedLabels")
        if not item["approved"] or not approved:
            raise HTTPException(409, "Hãy duyệt nhãn cho hồ sơ trước khi xác nhận mẫu.")
        cats, angles = body.categories, body.angles
        if (
            not cats
            or not cats <= TRAINABLE.intersection(approved["categories"])
            or not angles.issubset(approved["angles"])
            or any(a[:2] not in cats for a in angles)
        ):
            raise HTTPException(422, "Chỉ chọn hạng mục và góc đã duyệt. Biên bản không dùng để học.")
        raw = db.execute("SELECT original FROM images WHERE id=?", (key,)).fetchone()[0]
        image, _ = core.decode(raw)
        if not learn(db, key, image, cats, angles):
            raise HTTPException(422, "Không thể lưu mẫu huấn luyện này.")
        snapshot = {"categories": sorted(cats), "angles": sorted(angles)}
        return core.update(db, row, {"trainingSample": True, "trainingLabels": snapshot})


def on_move(db, key):
    db.execute("DELETE FROM corrections WHERE photo=?", (key,))
    db.execute(
        """UPDATE images SET metadata=json_set(json_remove(metadata,'$.cabinet','$.approvedLabels','$.trainingLabels'),
            '$.approved',json('false'),'$.trainingSample',json('false')) WHERE id=?""",
        (key,),
    )


@router.post("/dossiers/{station}/suggest")
def proposals(station: str):
    # Never replace a working label or persist an AI suggestion as evidence.
    import app as core

    with core.WORKERS, core.connection() as db:
        db.execute("BEGIN")
        core.get_station(db, station)
        items = []
        for row in db.execute("SELECT id,version,metadata,original FROM images WHERE station=?", (station,)):
            item = json.loads(row["metadata"])
            if item["approved"] or item.get("manualLabels") or item["categories"]:
                continue
            image, _ = core.decode(row["original"])
            items.append(dict(id=row["id"], version=row["version"], **suggest(image, db)))
        return items


class Layer(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    box: tuple[float, float, float, float] = (0.04, 0.71, 0.80, 0.22)


class Template(Layer):
    name: str = Field(min_length=1, max_length=70)


def check_layer(layer):
    x, y, w, h = layer.box
    if not (0 <= x < x + w <= 1.00001 and 0 <= y < y + h <= 1.00001) or not layer.text.strip():
        raise HTTPException(422, "Kiểm tra nội dung và vị trí ghi chú.")
    # Shared templates are never camera metadata or a bitmap copied from a source.
    if re.search(
        r"\b(?:[A-Z]+[.-])+[A-Z]*\d+\b|\d{1,2}[:/]\d{2}|\d{1,4}[-.]\d{1,2}[-.]\d{1,4}|\d+[.,]\d{4,}|\b[A-Z]{2,5}\s*\d{4,}|\d+\s+[A-Z]{3,}\s+\d{4}",
        layer.text,
        re.IGNORECASE,
    ):
        raise HTTPException(422, "Bỏ ngày giờ, tọa độ và mã trạm khỏi nội dung dùng lại.")


@router.post("/templates")
def save_template(body: Template):
    import app as core

    check_layer(body)
    if not body.name.strip():
        raise HTTPException(422, "Nhập tên mẫu.")
    with core.connection() as db:
        try:
            db.execute(
                "INSERT INTO templates VALUES(?,?,?,?)",
                (uuid4().hex, body.name.strip(), body.text.strip(), json.dumps(body.box)),
            )
        except sqlite3.IntegrityError as e:
            raise HTTPException(409, "Tên mẫu đã có. Hãy đặt tên khác.") from e
    return {"ok": True}


def annotated(db, row, layer, preview=False):
    import app as core

    item = core.photo(row)
    if item["edited"] and not item.get("annotation"):
        raise HTTPException(409, "Bản sửa cũ vẫn được giữ. Khôi phục ảnh trước khi thêm lớp mới.")
    original = db.execute("SELECT original FROM images WHERE id=?", (row["id"],)).fetchone()[0]
    image, _ = core.decode(original)
    if layer:
        check_layer(layer)
        x, y, w, h = layer.box
        bounds = item.get("noteBox") or item.get("originalBox")
        if bounds:
            a, b, c, d = bounds
            if x < a + c and x + w > a and y < b + d and y + h > b:
                raise HTTPException(422, "Khung đang che chữ gốc. Hãy đổi vị trí ghi chú.")
        try:
            image = stamp(image, "Ghi chú Elecare\n" + layer.text.strip(), layer.box)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
    if preview:
        image.thumbnail((1440, 1440))
        return Response(core.encode(image, "JPEG"), media_type="image/jpeg")
    has_original = item.get("sourceHasNote", item["hasNote"])
    values = {
        "annotation": layer.model_dump() if layer else None,
        "sourceHasNote": has_original,
        "hasNote": bool(layer or has_original),
        "edited": bool(layer),
        "approved": False,
    }
    return core.update(db, row, values, core.encode(image, "PNG") if layer else None, core.thumbnail(image))


class Preview(BaseModel):
    version: int
    layer: Layer | None


@router.post("/photos/{key}/annotation")
def preview_annotation(key: str, body: Preview):
    import app as core

    with core.WORKERS, core.connection() as db:
        return annotated(db, core.find(db, key, body.version), body.layer, True)


class Batch(BaseModel):
    versions: dict[str, int] = Field(min_length=1, max_length=500)
    action: Literal["labels", "layer", "remove"]
    categories: list[str] = Field(default_factory=list)
    angles: list[str] = Field(default_factory=list)
    cabinet: int | None = Field(default=None, ge=1, le=100)
    layer: Layer | None = None


def checked_rows(db, station, versions):
    rows = []
    for key, ver in versions.items():
        row = db.execute(
            "SELECT id,station,version,metadata FROM images WHERE id=? AND station=? AND version=?",
            (key, station, ver),
        ).fetchone()
        if not row:
            raise HTTPException(409, "Ảnh đã bị sửa, chuyển hoặc xóa. Cả lô được giữ nguyên.")
        rows.append(row)
    return rows


@router.post("/dossiers/{station}/batch")
def batch(station: str, body: Batch):
    import app as core

    if body.action == "layer" and not body.layer:
        raise HTTPException(422, "Thiếu lớp ghi chú.")
    with core.WORKERS, core.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        rows = checked_rows(db, station, body.versions)
        snapshot = {}
        for row in rows:
            item = core.photo(row)
            if body.action == "labels":
                if not body.categories:
                    raise HTTPException(422, "Chọn hạng mục đích.")
                save_labels(
                    db,
                    row,
                    core.Labels(
                        categories=body.categories,
                        angles=body.angles,
                        cabinet=body.cabinet,
                        version=item["version"],
                        approved=False,
                        intent="draft",
                    ),
                )
            else:
                if body.action == "remove" and not item.get("annotation"):
                    raise HTTPException(422, "Chỉ gỡ được lớp Elecare. Chữ trên ảnh gốc được giữ nguyên.")
                annotated(db, row, body.layer if body.action == "layer" else None)
            snapshot[item["id"]] = {"version": item["version"] + 1, "metadata": row["metadata"]}
        token = uuid4().hex
        db.execute(
            "INSERT OR REPLACE INTO undo_log VALUES(?,?,?,?)",
            (station, token, body.action, json.dumps(snapshot)),
        )
        return {"token": token, "count": len(snapshot)}


@router.post("/dossiers/{station}/undo/{token}")
def undo(station: str, token: str):
    import app as core

    with core.WORKERS, core.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        entry = db.execute("SELECT * FROM undo_log WHERE station=? AND token=?", (station, token)).fetchone()
        if not entry:
            raise HTTPException(409, "Lô đã được hoàn tác hoặc đã có lô mới hơn.")
        saved = json.loads(entry["records"])
        rows = checked_rows(db, station, {k: v["version"] for k, v in saved.items()})
        cabinets = (dossier(db, station) or {}).get("cabinets") or 0
        for row in rows:
            previous = json.loads(saved[row["id"]]["metadata"])
            # A pre-upgrade undo snapshot may still refer to a quarantined example.
            current = core.photo(row)
            for field in ("trainingSample", "trainingLabels"):
                previous.pop(field, None)
                if field in current:
                    previous[field] = current[field]
            if (previous.get("cabinet") or 0) > cabinets:
                raise HTTPException(409, "Số tủ đã thay đổi. Không thể hoàn tác lô này.")
            if entry["action"] != "labels":
                layer = previous.get("annotation")
                annotated(db, row, Layer(**layer) if layer else None)
            else:
                db.execute("UPDATE images SET version=version+1 WHERE id=?", (row["id"],))
            db.execute(
                "UPDATE images SET metadata=? WHERE id=?",
                (json.dumps(previous, ensure_ascii=False), row["id"]),
            )
        db.execute("DELETE FROM undo_log WHERE station=?", (station,))
        return {"count": len(rows)}
