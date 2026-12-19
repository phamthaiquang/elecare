"""Create a synthetic source locally, then compare Drive and a stopped test library read-only."""

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from PIL import Image

FOLDER = "B.HCM00001_2026-12_2027-01_L1"
PHOTOS = [f"photo{i:02}.png" for i in range(48)]
REPORTS = ["BBBD.pdf", "BBKK.pdf"]


def fixture(root):
    path = root / FOLDER
    path.mkdir()
    for i, name in enumerate(PHOTOS):
        Image.new("RGB", (640, 480), (20 + i * 3, 140, 185)).save(path / name)
    for name, tone in zip(REPORTS, (180, 200), strict=True):
        Image.new("RGB", (400, 580), (tone, 235, 250)).save(
            path / name,
            "PDF",
            save_all=True,
            append_images=[Image.new("RGB", (400, 580), "white")],
        )
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hashes(path):
    if path.is_symlink() or path.is_junction():
        raise ValueError("Chọn trực tiếp thư mục thử.")
    files = list(path.iterdir())
    if {p.name for p in files} != set(PHOTOS + REPORTS):
        raise ValueError("Thư mục thử phải chứa đúng 48 ảnh và 2 PDF theo mẫu.")
    if any(p.is_symlink() or not p.is_file() for p in files):
        raise ValueError("Không dùng liên kết trong bộ thử.")
    return {p.name: digest(p.read_bytes()) for p in files}


def verify(local, inbox, database):
    expected = json.loads((local / "sha256.json").read_text(encoding="utf-8"))
    if database.resolve().is_relative_to(inbox.resolve()):
        raise ValueError("SQLite phải nằm ngoài thư mục Drive.")
    if hashes(inbox / FOLDER) != expected:
        raise ValueError("Nội dung nguồn không khớp bộ thử ban đầu.")
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite chưa đạt kiểm tra toàn vẹn.")
        row = db.execute("""SELECT station FROM dossiers WHERE code='B.HCM00001' AND first='2026-12'
                            AND last='2027-01' AND visit=1 AND cabinets=3""").fetchone()
        if not row:
            raise ValueError("Chưa có hồ sơ thử đúng mã, kỳ, lần và 3 tủ.")
        for query, names in (
            ("SELECT json_extract(metadata,'$.name'), original, digest FROM images WHERE station=?", PHOTOS),
            ("SELECT name, original, digest FROM documents WHERE station=? AND pages=2", REPORTS),
        ):
            seen = set()
            for name, original, stored in db.execute(query, row):
                if name in seen or expected.get(name) != digest(original) or expected.get(name) != stored:
                    raise ValueError("Tệp đã nhập trùng hoặc khác bản gốc.")
                seen.add(name)
            if seen != set(names):
                raise ValueError("Thiếu tệp, thừa tệp hoặc số trang không khớp.")
        if db.execute("SELECT COUNT(*) FROM documents WHERE station=?", row).fetchone()[0] != len(REPORTS):
            raise ValueError("Số biên bản không khớp.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    create = commands.add_parser("create", help="Create a new local test directory")
    create.add_argument("local", type=Path)
    check = commands.add_parser("check", help="Compare the folder and SQLite with the local hashes")
    for arg in ("local", "inbox", "database"):
        check.add_argument(arg, type=Path)
    args = cli.parse_args()
    if args.action == "create":
        args.local.mkdir(parents=True, exist_ok=False)
        initial = hashes(fixture(args.local))
        (args.local / "sha256.json").write_text(json.dumps(initial, indent=2), encoding="utf-8")
        print("Đã tạo bộ thử. Chỉ sao chép thư mục con", FOLDER)
    else:
        verify(args.local, args.inbox, args.database)
        print("Đạt. 48 ảnh và 2 PDF hai trang đúng hồ sơ, khớp từng tệp gốc.")
