"""Create a synthetic source locally, then compare Drive and a stopped test library read-only."""

import argparse
import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from PIL import ExifTags, Image

FOLDER = "B.HCM00001_2026-12_2027-01_L1"
PHOTOS = [f"photo{i:02}.png" for i in range(48)]
REPORTS = ["BBBD.pdf", "BBKK.pdf"]
HEIC_FOLDER = "B.HCM00002_2026-12_2027-01_L1"
HEIC = "exif.heic"
CAPTURED = "2026:12:21 08:13:05"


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


def heic_fixture(root):
    from pillow_heif import register_heif_opener

    register_heif_opener()
    path = root / HEIC_FOLDER
    path.mkdir()
    image = Image.new("RGB", (640, 480), (22, 145, 175))
    image.paste((240, 180, 40), (0, 0, 320, 240))
    exif = Image.Exif()
    exif[ExifTags.IFD.Exif] = {ExifTags.Base.DateTimeOriginal: CAPTURED}
    image.save(path / HEIC, "HEIF", exif=exif.tobytes())
    return path


def hashes(path, heic=False):
    if path.is_symlink() or path.is_junction():
        raise ValueError("Chọn trực tiếp thư mục thử.")
    files = list(path.iterdir())
    if {p.name for p in files} != ({HEIC} if heic else set(PHOTOS + REPORTS)):
        raise ValueError("Cần đúng một tệp exif.heic." if heic else "Cần đúng 48 ảnh và 2 PDF theo mẫu.")
    if any(p.is_symlink() or not p.is_file() for p in files):
        raise ValueError("Không dùng liên kết trong bộ thử.")
    return {p.name: digest(p.read_bytes()) for p in files}


def create(local, heic=False):
    local.mkdir(parents=True, exist_ok=False)
    path = heic_fixture(local) if heic else fixture(local)
    initial = hashes(path, heic)
    (local / "sha256.json").write_text(json.dumps(initial, indent=2), encoding="utf-8")
    return path


def check_download(local, inbox, downloaded, expected):
    from pillow_heif import register_heif_opener

    if any(downloaded.resolve().is_relative_to(p.resolve()) for p in (local, inbox)):
        raise ValueError("Chọn tệp đã tải về, lưu riêng ngoài bộ thử và thư mục Drive.")
    if digest(downloaded.read_bytes()) != expected[HEIC]:
        raise ValueError("Tệp tải về khác bản gốc HEIC.")
    register_heif_opener()
    with Image.open(downloaded, formats=("HEIF",)) as photo:
        photo.load()
        if photo.getexif().get_ifd(ExifTags.IFD.Exif).get(ExifTags.Base.DateTimeOriginal) != CAPTURED:
            raise ValueError("Sai thời điểm chụp trong EXIF của ảnh tải về.")


def verify(local, inbox, database, downloaded=None):
    heic = downloaded is not None
    folder = HEIC_FOLDER if heic else FOLDER
    inbox = inbox.resolve()
    expected = json.loads((local / "sha256.json").read_text(encoding="utf-8"))
    if database.resolve().is_relative_to(inbox):
        raise ValueError("SQLite phải nằm ngoài thư mục Drive.")
    if hashes(inbox / folder, heic) != expected:
        raise ValueError("Nội dung nguồn không khớp bộ thử ban đầu.")
    if heic:
        check_download(local, inbox, downloaded, expected)
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite chưa đạt kiểm tra toàn vẹn.")
        row = db.execute(
            """SELECT station FROM dossiers WHERE code=? AND kind='BSS' AND first='2026-12'
               AND last='2027-01' AND visit=1 AND cabinets=3""",
            (folder.split("_")[0],),
        ).fetchone()
        if not row:
            raise ValueError("Chưa có hồ sơ thử BSS đúng mã, kỳ, lần và 3 tủ.")
        receipts = {
            (path, stored, item)
            for root, path, stored, item in db.execute(
                """SELECT e.root,e.path,e.digest,r.item FROM inbox_entries e
                   JOIN inbox_receipts r USING(root,folder,digest,station)
                   WHERE e.station=? AND e.folder=? AND e.state='imported'""",
                (row[0], folder),
            )
            if Path(root) == inbox
        }
        reports = [] if heic else REPORTS
        for query, names in (
            (
                "SELECT id,json_extract(metadata,'$.name'),original,digest FROM images WHERE station=?",
                [HEIC] if heic else PHOTOS,
            ),
            ("SELECT id,name,original,digest FROM documents WHERE station=? AND pages=2", reports),
        ):
            seen = set()
            for item, name, original, stored in db.execute(query, row):
                if name in seen or expected.get(name) != digest(original) or expected.get(name) != stored:
                    raise ValueError(f"Tệp đã nhập trùng hoặc khác bản gốc ({name}).")
                if (f"{folder}/{name}", stored, item) not in receipts:
                    raise ValueError(f"Thiếu biên nhận nhập từ đúng thư mục Drive ({name}).")
                seen.add(name)
            if seen != set(names):
                raise ValueError("Thiếu tệp, thừa tệp hoặc số trang không khớp.")
        if db.execute("SELECT COUNT(*) FROM documents WHERE station=?", row).fetchone()[0] != len(reports):
            raise ValueError("Số biên bản không khớp.")
        if heic and db.execute(
            "SELECT mime,json_extract(metadata,'$.captured') FROM images WHERE station=?", row
        ).fetchone() != ("image/heif", CAPTURED):
            raise ValueError("Sai loại ảnh hoặc thời điểm chụp HEIC trong hồ sơ.")


if __name__ == "__main__":
    # Windows pipes can default to a code page without Vietnamese characters.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    for suffix in ("", "-heic"):
        commands.add_parser("create" + suffix, help="Create a new local test directory").add_argument(
            "local", type=Path
        )
        check = commands.add_parser("check" + suffix, help="Compare Drive and SQLite with the local hashes")
        for arg in ("local", "inbox", "database"):
            check.add_argument(arg, type=Path)
        if suffix:
            check.add_argument("downloaded", type=Path, help="Original HEIC downloaded from Elecare")
    args = cli.parse_args()
    try:
        if args.action.startswith("create"):
            folder = create(args.local, args.action == "create-heic")
            print("Đã tạo bộ thử. Chỉ sao chép thư mục con", folder.name)
        elif args.action == "check-heic":
            verify(args.local, args.inbox, args.database, args.downloaded)
            print("Đạt. Ảnh HEIC, EXIF và tệp tải về khớp bản gốc.")
        else:
            verify(args.local, args.inbox, args.database)
            print("Đạt. 48 ảnh và 2 PDF hai trang đúng hồ sơ, khớp từng tệp gốc.")
    except (ValueError, OSError, sqlite3.Error) as exc:
        cli.exit(1, f"Không đạt. {exc}\n")
