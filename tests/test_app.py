"""Exercise the FastAPI handlers together against disposable, synthetic libraries."""

import csv
import unittest
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageChops, ImageEnhance

import app
from tests.test_learning import cabinet
from tests.test_vision import camera_photo


class LibraryTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(app, "DATA", Path(folder)))
        with patch.object(app, "samples"):
            app.initialize()
        self.station = app.create_station(app.NewStation(name="Trạm thử"))["id"]

    def upload(self, image, name="ảnh.png", station=None):
        file = UploadFile(BytesIO(app.encode(image, "PNG")), filename=name)
        result = app.upload(station or self.station, file)
        self.assertFalse(result["duplicate"])
        return result["photo"]

    def save(self, photo, text, **options):
        return app.note(
            app.NewNote(
                photo=photo["id"], station=photo["station"], version=photo["version"], text=text, **options
            )
        )

    def assert_error(self, status, handler, *args):
        with self.assertRaises(HTTPException) as caught:
            handler(*args)
        self.assertEqual(caught.exception.status_code, status)

    def assert_stamp_blocked(self, photo, **options):
        request = app.Edit(action="stamp", version=photo["version"], **options)
        for handler in (app.preview, app.edit):
            with self.subTest(handler=handler.__name__):
                self.assert_error(409, handler, photo["id"], request)

    def test_save_camera_layer_then_erase_preview_and_stamp_another_photo(self):
        blue, _, lines = camera_photo(blue=True)
        source = self.upload(blue)
        text = "\n".join(lines)
        box = source["box"]
        self.assertTrue(source["hasNote"])
        saved = self.save(source, text, box=box, useLayer=True)
        note = saved["note"]
        self.assertTrue(note["layer"])
        self.assertEqual(note["box"], box)
        self.assertEqual((note["sourceWidth"], note["sourceHeight"]), blue.size)
        with Image.open(BytesIO(app.layer_preview(note["id"]).body)) as layer:
            self.assertEqual(layer.mode, "RGBA")
            self.assertEqual(layer.getchannel("A").getextrema(), (0, 255))
        self.assertEqual(self.save(saved["photo"], text)["note"], note)
        app.initialize()
        self.assertEqual(app.library(self.station)["notes"], [note])

        red, _, _ = camera_photo()
        target = self.upload(red, "đích.png")
        key = target["id"]
        original = app.file(key, "original").body
        self.assert_stamp_blocked(target, noteId=note["id"], useLayer=True)
        cleared = app.edit(key, app.Edit(action="erase", box=target["box"], version=target["version"]))
        self.assertFalse(cleared["hasNote"])
        clean = app.file(key, "current").body
        self.assertNotEqual(clean, original)
        self.assert_stamp_blocked(cleared, noteId=note["id"], useLayer=True, text="Nội dung khác")

        # No destination box supplied. Reuse the source crop relative to the new dimensions.
        request = app.Edit(action="stamp", noteId=note["id"], useLayer=True, version=cleared["version"])
        preview = app.preview(key, request)
        self.assertEqual(preview.media_type, "image/jpeg")
        self.assertIsNotNone(app.detect_overlay(app.decode(preview.body)[0]))
        self.assertEqual(app.file(key, "current").body, clean)
        stamped = app.edit(key, request)
        self.assertTrue(stamped["hasNote"])
        self.assertEqual(stamped["text"], text)
        self.assertEqual(stamped["box"], box)
        final = app.decode(app.file(key, "current").body)[0]
        self.assertEqual(final.size, red.size)
        self.assertIsNotNone(app.detect_overlay(final))
        diff = ImageChops.difference(final, app.decode(clean)[0])
        left, top, right, bottom = diff.getbbox()
        x, y, w, h = box
        self.assertTrue(round(x * red.width) <= left < right <= round((x + w) * red.width))
        self.assertTrue(round(y * red.height) <= top < bottom <= round((y + h) * red.height))
        self.assert_stamp_blocked(stamped, text="Thêm note", box=box)
        self.assertEqual(app.file(key, "original").body, original)
        reset = app.edit(key, app.Edit(action="reset", version=stamped["version"]))
        self.assertTrue(reset["hasNote"])
        self.assertEqual(app.file(key, "current").body, original)

    def test_demo_and_real_notes_cannot_cross_stations(self):
        with app.connection() as db:
            app.samples(db)
        demo = app.library("demo")
        marked = next(p for p in demo["photos"] if p["hasNote"])
        blank = next(p for p in demo["photos"] if not p["hasNote"])
        self.assert_stamp_blocked(marked, text="Trùng", box=marked["box"])
        real = self.upload(cabinet())
        self.assert_stamp_blocked(real, noteId=demo["notes"][0]["id"])
        saved = self.save(real, "Thử nghiệm", box=[0.5, 0.1, 0.4, 0.2])
        self.assert_stamp_blocked(blank, noteId=saved["note"]["id"])

    def test_search_indexes_once_and_invalidates_only_after_committing_an_edit(self):
        image, _, lines = camera_photo()
        photo = self.upload(image)
        key = photo["id"]
        region = app.Region(version=photo["version"])
        with patch.object(app, "recognize", wraps=app.recognize) as scan:
            result = app.index_photo(key, region)
            self.assertIn(lines[0], result["text"])
            self.assertEqual(app.index_photo(key, region), result)
            scan.assert_called_once()
        indexed = photo | {"searchText": result["text"]}
        self.assertEqual(app.library(self.station)["photos"], [indexed])
        request = app.Edit(action="erase", version=photo["version"], box=photo["box"])
        app.preview(key, request)
        self.assertEqual(app.library(self.station)["photos"], [indexed])
        edited = app.edit(key, request)
        self.assertEqual(app.library(self.station)["photos"], [edited | {"searchText": None}])
        self.assert_error(409, app.index_photo, key, region)

    def test_search_result_survives_approval_and_label_change(self):
        photo = self.upload(camera_photo()[0])
        key = photo["id"]
        text = app.index_photo(key, app.Region(version=1))["text"]
        for version, approved in enumerate((True, False), start=1):
            result = app.labels(key, app.Labels(
                version=version, categories=["08"], angles=["08C"], approved=approved
            ))
            self.assertEqual(result["searchText"], text)
            self.assertEqual(result, app.library(self.station)["photos"][0])

    def test_partial_erase_after_saving_one_line_keeps_full_note_bounds(self):
        image = Image.new("RGB", (456, 608), "navy")
        p = self.upload(image)
        full = [0.44, 0.02, 0.54, 0.24]
        text = "11/04/2032 12:34:56\n+00.123456 +000.987654\n120° E\nB.XYZ00042"
        p = app.edit(p["id"], app.Edit(version=1, action="stamp", box=full, text=text))
        line = [0.44, 0.02, 0.54, 0.055]
        saved = self.save(p, text.splitlines()[0], box=line, useLayer=True)
        self.assertEqual(saved["note"]["box"], line)
        self.assertEqual(saved["photo"]["noteBox"], full)
        key = p["id"]
        part = app.Edit(version=3, action="erase", mode="area", box=line)
        self.assertEqual(app.preview(key, part).headers["X-Elecare-Partial-Note"], "1")
        p = app.edit(key, part)
        self.assertTrue(p["partialNote"] and p["hasNote"])
        self.assertEqual(p["box"], full)
        self.assert_stamp_blocked(p, text=text, box=full)
        self.assert_error(409, app.collection, key, app.Collection(version=4, hasNote=False))
        p = app.edit(key, app.Edit(version=4, action="erase", mode="area", box=full))
        self.assertFalse(p["partialNote"] or p["hasNote"])
        app.edit(key, app.Edit(version=5, action="stamp", text=text, box=full))

    def test_export_checks_snapshot_before_filter_and_checks_entire_selection(self):
        p = self.upload(cabinet())
        other = self.upload(Image.new("RGB", (320, 240), "navy"))
        key = p["id"]
        ids = [key, other["id"]]
        labels = app.Labels(version=1, categories=["08", "12"], angles=["08C", "12A"], approved=True)
        app.labels(key, labels)
        for version, approved in [(2, True), (3, False)]:
            versions = {key: version, other["id"]: 1}
            app.labels(key, app.Labels(version=version, categories=["04"], angles=["04A"], approved=approved))
            for only in (True, False):
                body = app.Export(ids=ids, versions=versions, approvedOnly=only)
                self.assert_error(409, app.download, self.station, body)
        incomplete = app.Export(ids=ids, versions={key: 4})
        self.assert_error(409, app.download, self.station, incomplete)
        snapshot = app.Export(ids=ids, versions={key: 4, other["id"]: 1})
        target = app.create_station(app.NewStation(name="Đích"))["id"]
        app.move(self.station, app.Move(target=target, versions={key: 4}))
        self.assert_error(409, app.download, self.station, snapshot)
        app.remove(self.station, app.Selection(versions={other["id"]: 1}))
        self.assert_error(409, app.download, self.station, app.Export(ids=[other["id"]], versions={other["id"]: 1}))

    def test_original_and_current_notes_are_separate_across_reset(self):
        box = [0.4, 0.03, 0.58, 0.3]
        for index, initial in enumerate(("", "Gốc")):
            p = self.upload(Image.new("RGB", (500, 400), ("navy", "teal")[index]))
            key = p["id"]
            raw = app.file(key, "original").body
            if initial:
                p = self.save(p, initial, box=box)["photo"]
            cats = ["08", "12"] if index else ["08"]
            p = app.labels(key, app.Labels(version=p["version"], categories=cats, angles=[], approved=True))
            for action, expected in ((None, initial), ("erase", ""), ("stamp", "Mới"), ("reset", initial)):
                if action:
                    p = app.edit(key, app.Edit(
                        version=p["version"], action=action, mode="area", box=box, text="Mới"
                    ))
                for original in (True, False):
                    export = app.Export(ids=[key], versions={key: p["version"]}, original=original)
                    result = app.download(self.station, export)
                    self.addCleanup(Path(result.path).unlink, missing_ok=True)
                    with ZipFile(result.path) as z:
                        rows = list(csv.DictReader(StringIO(z.read("phan-loai.csv").decode("utf-8-sig"))))
                        self.assertEqual(len(rows), 1)
                        self.assertEqual(rows[0]["Ghi chú"], initial if original else expected)
                        self.assertEqual(len(z.namelist()), len(cats) + 2)
                        if original:
                            for name in z.namelist():
                                if not name.endswith(".csv"):
                                    self.assertEqual(z.read(name), raw)

    def test_move_rolls_back_photos_and_notes_then_succeeds_together(self):
        other = app.create_station(app.NewStation(name="Trạm đích"))["id"]
        saved = self.save(self.upload(cabinet()), "Ghi chú")
        first = saved["photo"]
        plain = Image.new("RGB", (300, 200), "blue")
        second = self.upload(plain)
        duplicate = self.upload(plain, station=other)
        versions = {p["id"]: p["version"] for p in (first, second)}
        move = app.Move(target=other, versions=versions)
        before = app.library(self.station)
        self.assert_error(409, app.move, self.station, move)
        self.assertEqual(app.library(self.station), before)
        app.remove(other, app.Selection(versions={duplicate["id"]: duplicate["version"]}))
        before = app.library(self.station)
        stale = app.Move(target=other, versions={**versions, second["id"]: 0})
        self.assert_error(409, app.move, self.station, stale)
        self.assertEqual(app.library(self.station), before)

        self.assertEqual(app.move(self.station, move), {"moved": 2})
        source, target = app.library(self.station), app.library(other)
        self.assertEqual(source["photos"], [])
        self.assertEqual(source["notes"], [])
        self.assertEqual(target["notes"], [saved["note"] | {"station": other}])
        self.assertEqual(
            {p["id"]: p["version"] for p in target["photos"]},
            {key: version + 1 for key, version in versions.items()},
        )

    def test_approved_export_filters_both_csv_files_and_photo_bytes(self):
        first = self.save(self.upload(cabinet(), "duyệt.png"), "Duyệt")["photo"]
        pending = self.save(self.upload(Image.new("RGB", (300, 200)), "chờ.png"), "Chờ")["photo"]
        app.labels(
            first["id"],
            app.Labels(categories=["08"], angles=["08C"], approved=True, version=first["version"]),
        )
        self.assert_error(422, app.download, self.station, app.Export(ids=[pending["id"]], approvedOnly=True))
        response = app.download(self.station, app.Export(approvedOnly=True))
        self.addCleanup(Path(response.path).unlink, missing_ok=True)
        with ZipFile(response.path) as archive:
            photos = [path for path in archive.namelist() if not path.endswith(".csv")]
            self.assertEqual([Path(path).name for path in photos], ["duyệt.png"])
            self.assertEqual(archive.read(photos[0]), app.file(first["id"], "original").body)
            for name in ("phan-loai.csv", "ghi-chu.csv"):
                rows = csv.DictReader(StringIO(archive.read(name).decode("utf-8-sig")))
                self.assertEqual([row["ID ảnh"] for row in rows], [first["id"]])

    def test_explicit_training_survives_reopen_and_guides_another_import(self):
        image = cabinet()
        photo = self.upload(image)
        category = "08" if photo["categories"] != ["08"] else "07"
        labels = app.Labels(
            categories=[category], angles=[category + "A"], approved=True, version=photo["version"]
        )
        updated = app.labels(photo["id"], labels)
        self.assertFalse(updated.get("trainingSample"))
        self.assertEqual(app.library(self.station)["trainingCount"], 0)
        updated = app.review.training(
            photo["id"],
            app.review.TrainingChoice(
                version=updated["version"],
                action="confirm",
                categories=labels.categories,
                angles=labels.angles,
            ),
        )
        self.assertTrue(updated["trainingSample"])
        app.initialize()
        self.assertEqual(app.library(self.station)["trainingCount"], 1)
        other = app.create_station(app.NewStation(name="Trạm khác"))["id"]
        match = self.upload(ImageEnhance.Brightness(image).enhance(0.8), station=other)
        self.assertTrue(match["learned"])
        self.assertFalse(match["approved"])
        self.assertEqual(match["categories"], labels.categories)
        self.assertEqual(match["angles"], labels.angles)

    def test_migrate_legacy_notes_only_recovers_matching_photo_crop(self):
        photo = self.upload(cabinet())
        old = self.save(photo, "Trước", box=[0, 0, 0.3, 0.2])
        box = [0.4, 0.05, 0.55, 0.2]
        current = self.save(old["photo"], "Hiện tại", box=box)
        # Recreate the 1.1.1 schema, which had only the latest crop in image metadata.
        with app.connection() as db:
            db.executescript("DROP TABLE note_sources; DROP TABLE search_index; DROP TABLE corrections;")
        app.initialize()
        app.initialize()
        notes = {n["id"]: n for n in app.library(self.station)["notes"]}
        self.assertIsNone(notes[old["note"]["id"]]["box"])
        recovered = notes[current["note"]["id"]]
        self.assertFalse(recovered["layer"])
        self.assertEqual(recovered["box"], box)
        self.assertEqual((recovered["sourceWidth"], recovered["sourceHeight"]), cabinet().size)
        self.assert_error(404, app.layer_preview, recovered["id"])
        target = self.upload(Image.new("RGB", (640, 480), "navy"))
        request = app.Edit(action="stamp", noteId=recovered["id"], version=target["version"])
        self.assertEqual(app.preview(target["id"], request).media_type, "image/jpeg")
        stamped = app.edit(target["id"], request)
        self.assertEqual(stamped["text"], recovered["text"])
        self.assertEqual(stamped["box"], box)
        self.assertTrue(stamped["hasNote"])
        # Manually reclassifying a photo must not let users stack another note over the first.
        moved = app.collection(target["id"], app.Collection(version=stamped["version"], hasNote=False))
        self.assert_stamp_blocked(moved, text="Khác", box=box)
