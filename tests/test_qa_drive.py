"""Exercise the Drive acceptance tool against disposable local folders and the real scanner."""

import os
import shutil
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

import app
import inbox
import review
from tests import qa_drive
from tests.test_workspace import profile


class DriveVerificationTests(unittest.TestCase):
    def setUp(self):
        # TEMP can contain an 8.3 alias on Windows. Match the canonical path
        # saved by the application's folder picker.
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.inbox = self.root / "Thư mục thử"
        self.inbox.mkdir()
        self.enterContext(patch.dict(os.environ, ELECARE_INBOX=str(self.inbox)))
        self.enterContext(patch.object(app, "DATA", self.root / "library"))
        self.enterContext(patch.object(app, "samples"))
        self.enterContext(patch.object(app, "detect_overlay", return_value=None))
        self.db = app.DATA / "elecare.db"
        app.initialize()

    def import_case(self, heic=False):
        source = qa_drive.create(self.root / ("heic" if heic else "batch"), heic)
        station = review.profile("new", profile(code=source.name.split("_")[0]))["station"]
        shutil.copytree(source, self.inbox / source.name)
        self.assertTrue(inbox.scan())
        status = inbox.status()
        self.assertFalse(status["error"], status["error"])
        problems = {(e["state"], e["detail"]) for e in status["entries"] if e["state"] != "imported"}
        if problems:
            # Expose the failing operation instead of only the retry text shown in the UI.
            with app.connection() as db:
                entry = db.execute("SELECT * FROM inbox_entries WHERE state!='imported' LIMIT 1").fetchone()
            path = Path(entry["root"]) / entry["path"]
            with path.open("rb") as handle:
                self.assertEqual(entry["signature"], inbox.signature(path.stat()))
                self.assertEqual(entry["signature"], inbox.signature(os.fstat(handle.fileno())))
            inbox.process(entry)
            self.fail(f"Unexpected retry after a stable import: {problems}")
        self.assertTrue(app.library(station)["photos"], "No photos imported")
        return source.parent, station

    def test_read_unchanged_file_by_its_discovered_signature(self):
        photo = self.inbox / "ảnh.png"
        photo.write_bytes(b"test")
        entries, errors = inbox.discover(self.inbox)
        self.assertFalse(errors)
        (entry,) = entries
        relative, _, signature = entry
        with photo.open("rb") as handle:
            self.assertEqual(signature, inbox.signature(os.fstat(handle.fileno())))
        self.assertEqual(inbox.snapshot(self.inbox, relative, signature), b"test")

    def test_reject_replacement_with_same_size_and_modification_time(self):
        photo = self.inbox / "ảnh.png"
        photo.write_bytes(b"first")
        original = photo.stat()
        replacement = self.inbox / "replacement.png"
        replacement.write_bytes(b"other")
        os.utime(replacement, ns=(original.st_atime_ns, original.st_mtime_ns))
        replacement.replace(photo)
        with self.assertRaises(OSError):
            inbox.snapshot(self.inbox, photo.name, inbox.signature(original))

    def test_verify_both_cases_after_restart_and_check_original_download(self):
        batch, _ = self.import_case()
        local, station = self.import_case(heic=True)
        app.initialize()
        self.assertTrue(inbox.scan())
        key = app.library(station)["photos"][0]["id"]
        preview = app.file(key, "current")
        with Image.open(BytesIO(preview.body)) as image:
            image.load()
            self.assertEqual((image.format, image.size), ("JPEG", (640, 480)))
        download = self.root / qa_drive.HEIC
        download.write_bytes(app.file(key, "original", download=True).body)
        before = self.db.read_bytes()
        qa_drive.verify(batch, self.inbox, self.db)
        qa_drive.verify(local, self.inbox, self.db, download)
        self.assertEqual(self.db.read_bytes(), before)

        with self.assertRaisesRegex(ValueError, "lưu riêng"):
            qa_drive.verify(local, self.inbox, self.db, self.inbox / qa_drive.HEIC_FOLDER / qa_drive.HEIC)
        with app.connection() as db:
            db.execute("UPDATE images SET metadata=json_remove(metadata,'$.captured') WHERE id=?", (key,))
        with self.assertRaisesRegex(ValueError, "thời điểm chụp"):
            qa_drive.verify(local, self.inbox, self.db, download)
        download.write_bytes(preview.body)
        with self.assertRaisesRegex(ValueError, "khác bản gốc HEIC"):
            qa_drive.verify(local, self.inbox, self.db, download)

    def test_verify_rejects_missing_receipt_or_copy_of_inbox_with_matching_files(self):
        local, station = self.import_case()
        copy = shutil.copytree(self.inbox, self.root / "other")
        with self.assertRaisesRegex(ValueError, "biên nhận"):
            qa_drive.verify(local, copy, self.db)
        with app.connection() as db:
            db.execute(
                "DELETE FROM inbox_receipts WHERE item IN (SELECT id FROM documents WHERE station=?)",
                (station,),
            )
        with self.assertRaisesRegex(ValueError, "biên nhận"):
            qa_drive.verify(local, self.inbox, self.db)
