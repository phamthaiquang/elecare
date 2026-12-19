"""Synthetic acceptance cases for the period workspace and the one-way local Drive reader."""

import os
import sqlite3
import subprocess
import sys
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageEnhance
from pydantic import ValidationError

import app
import inbox
import review
from tests.test_learning import cabinet


def picture(n=1, fmt="PNG"):
    return app.encode(Image.new("RGB", (480, 320), (n, 130, 202)), fmt)


def pdf(n):
    out = BytesIO()
    page = Image.new("RGB", (300, 450), (n, 230, 240))
    page.save(out, "PDF", save_all=True, append_images=[Image.new("RGB", (300, 450), "white")])
    return out.getvalue()


def profile(**changes):
    return review.Profile(
        **dict(
            {
                "code": "B.HCM00001",
                "kind": "BSS",
                "first": "2026-12",
                "last": "2027-01",
                "visit": 1,
                "cabinets": 3,
                "ticket": "TEST-1",
            },
            **changes,
        )
    )


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.incoming = self.root / "incoming"
        self.folder = self.incoming / "B.HCM00001_2026-12_2027-01"
        self.folder.mkdir(parents=True)
        self.enterContext(patch.dict(os.environ, ELECARE_INBOX=str(self.incoming)))
        self.enterContext(patch.object(app, "DATA", self.root / "local"))
        self.enterContext(patch.object(app, "samples"))
        app.initialize()
        self.station = review.profile("new", profile())["station"]

    def upload(self, raw, station=None, name="test.png"):
        return app.upload(station or self.station, UploadFile(BytesIO(raw), filename=name))["photo"]

    def labels(self, p, intent="draft", angles=("08C",), unit=2):
        return app.labels(
            p["id"],
            app.Labels(
                version=p["version"],
                intent=intent,
                categories=sorted({a[:2] for a in angles}),
                angles=list(angles),
                cabinet=unit,
                approved=intent == "approve",
            ),
        )

    def train(self, p, categories=None, angles=None):
        return review.training(
            p["id"],
            review.TrainingChoice(
                version=p["version"],
                action="confirm",
                categories=p["categories"] if categories is None else categories,
                angles=p["angles"] if angles is None else angles,
            ),
        )

    def conflict(self, fn, *args):
        with self.assertRaises(HTTPException) as exc:
            fn(*args)
        self.assertEqual(exc.exception.status_code, 409)

    def entries(self):
        return {r["path"].split("/")[-1]: r for r in inbox.status()["entries"]}

    def test_startup_48_photos_two_multipage_reports_and_unchanged_source(self):
        raw = {f"photo{i:02}.png": picture(i) for i in range(48)}
        raw.update({"BBBD.pdf": pdf(1), "BBKK.pdf": pdf(2)})
        for name, data in raw.items():
            (self.folder / name).write_bytes(data)
        app.initialize()
        self.assertTrue(inbox.scan())
        self.assertEqual({r["state"] for r in self.entries().values()}, {"imported"})
        lib = app.library(self.station)
        self.assertEqual((len(lib["photos"]), len(lib["documents"])), (48, 2))
        for p in lib["photos"]:
            self.assertFalse(p["approved"] or p["categories"])
            self.assertEqual(app.file(p["id"], "original").body, raw[p["name"]])
        for d in lib["documents"]:
            self.assertEqual(d["pages"], 2)
            self.assertFalse(d["kind"] or d["approved"])
            self.assertEqual(review.document(d["id"]).body, raw[d["name"]])
            body = review.DocReview(approved=True, version=1, kind=d["name"][:4])
            review.review_doc(d["id"], body)
            self.conflict(review.review_doc, d["id"], body)
        self.labels(lib["photos"][0], "approve", ("08C", "12A"))
        inbox.scan()
        again = app.library(self.station)
        self.assertEqual(len(again["photos"]), 48)
        self.assertEqual(again["photos"][0]["angles"], ["08C", "12A"])
        self.assertTrue(all(d["approved"] for d in again["documents"]))
        self.assertEqual(raw, {f.name: f.read_bytes() for f in self.folder.iterdir()})

    def test_distinct_periods_visits_explicit_mapping_and_cross_profile_confirmation(self):
        second = review.profile("new", profile(visit=2))["station"]
        spring = review.profile("new", profile(first="2027-02", last="2027-03"))["station"]
        self.conflict(review.profile, "new", profile(visit=2))
        other = self.incoming / "B.HCM00001_2027-02_2027-03"
        other.mkdir()
        (self.folder / "a.png").write_bytes(picture())
        (other / "b.png").write_bytes(picture(2))
        (self.incoming / "unknown.png").write_bytes(picture(3))
        inbox.scan()
        entries = self.entries()
        self.assertEqual(entries["a.png"]["state"], "confirm")
        self.assertEqual(entries["unknown.png"]["state"], "confirm")
        self.assertEqual(entries["b.png"]["station"], spring)
        inbox.choose(entries["a.png"]["id"], inbox.Choice(station=second, remember=True))
        (self.folder / "c.png").write_bytes(picture(4))
        (other / "d.png").write_bytes(picture(4))
        inbox.scan()
        self.assertEqual(self.entries()["c.png"]["station"], second)
        duplicate = self.entries()["d.png"]
        self.assertEqual(duplicate["state"], "confirm")
        inbox.choose(duplicate["id"], inbox.Choice(station=spring, confirm=True))
        self.assertEqual([len(app.library(s)["photos"]) for s in (self.station, second, spring)], [0, 2, 2])

    def test_rename_overwrite_move_and_delete_not_resurrected(self):
        f = self.folder / "item.png"
        f.write_bytes(picture())
        inbox.scan()
        f.rename(self.folder / "rename.png")
        inbox.scan()
        self.assertEqual(len(app.library(self.station)["photos"]), 1)
        f.write_bytes(picture(2))
        inbox.scan()
        p, q = app.library(self.station)["photos"]
        other = review.profile("new", profile(visit=2))["station"]
        p = self.train(self.labels(p, "approve"))
        app.move(self.station, app.Move(versions={p["id"]: p["version"]}, target=other))
        app.remove(self.station, app.Selection(versions={q["id"]: q["version"]}))
        app.initialize()
        inbox.scan()
        self.assertEqual({r["state"] for r in self.entries().values()}, {"removed"})
        self.assertFalse(app.library(self.station)["photos"])
        moved = app.library(other)
        self.assertEqual(moved["trainingCount"], 0)
        self.assertFalse(moved["photos"][0]["approved"])
        self.assertFalse(moved["photos"][0].get("trainingLabels"))
        self.assertIsNone(moved["photos"][0].get("cabinet"))
        self.assertEqual(f.read_bytes(), picture(2))

    def test_offline_partial_files_retry_after_restart_and_crash_rollback(self):
        f = self.folder / "temp.jpg"
        f.write_bytes(picture(1, "JPEG")[:80])
        d = self.folder / "partial.pdf"
        d.write_bytes(pdf(1)[:-256])
        (self.folder / "verified.png").write_bytes(picture(2))
        inbox.scan()
        self.assertEqual(sorted(x["state"] for x in self.entries().values()), ["imported", "retry", "retry"])
        away = self.incoming.rename(self.root / "offline")
        inbox.scan()
        self.assertTrue(inbox.status()["error"])
        self.assertTrue(inbox.preview(self.entries()["verified.png"]["id"]).body)
        away.rename(self.incoming)
        f.write_bytes(picture(1, "JPEG"))
        d.write_bytes(pdf(1))
        original = app.add_image

        def interrupt(*args):
            original(*args)
            raise RuntimeError("simulated failure before receipt")

        with patch.object(app, "add_image", side_effect=interrupt), self.assertLogs(inbox.log, level="ERROR"):
            inbox.scan()
        self.assertEqual(len(app.library(self.station)["photos"]), 1)
        self.assertEqual(self.entries()["temp.jpg"]["state"], "retry")
        app.initialize()
        inbox.scan()
        self.assertEqual(len(app.library(self.station)["photos"]), 2)
        self.assertEqual(len(app.library(self.station)["documents"]), 1)
        self.assertFalse(inbox.status()["error"])

    def test_automatic_import_disabled_and_changed_during_manual_choice(self):
        inbox.configure(inbox.Settings(action="auto", auto=False))
        f = self.folder / "manual.png"
        f.write_bytes(picture())
        inbox.scan()
        r = self.entries()["manual.png"]
        self.assertEqual(r["state"], "new")
        self.assertFalse(app.library(self.station)["photos"])
        f.write_bytes(picture(2))
        self.conflict(inbox.choose, r["id"], inbox.Choice(station=self.station))
        inbox.scan()
        with self.assertRaises(HTTPException):
            inbox.choose(r["id"], inbox.Choice(station=self.station))
        refreshed = self.entries()["manual.png"]
        inbox.choose(refreshed["id"], inbox.Choice(station=self.station))
        self.assertEqual(len(app.library(self.station)["photos"]), 1)

    def test_picker_and_link_boundary(self):
        with self.assertRaises(ValidationError):
            inbox.Settings(action="scan", root=str(self.root))
        with self.assertRaises(HTTPException):
            inbox.check_root(self.root)
        outside = self.root / "outside"
        outside.mkdir()
        private = outside / "outside.png"
        private.write_bytes(picture(2))
        try:
            (self.folder / "link.png").symlink_to(private)
            (self.folder / "link").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("Windows symlink permission required")
        inbox.scan()
        self.assertFalse(self.entries())
        with self.assertRaises(ValueError):
            inbox.safe_path(self.incoming, "../outside/outside.png")

    def test_report_approval_never_teaches_and_training_requires_explicit_confirmation(self):
        other = review.profile("new", profile(visit=2))["station"]
        p = self.upload(app.encode(cabinet(), "PNG"))
        self.upload(app.encode(ImageEnhance.Brightness(cabinet()).enhance(0.8), "PNG"), other)

        def suggested():
            return review.proposals(other)[0]

        p = self.labels(p)
        self.assertFalse(suggested().get("learned"))
        self.assertEqual(app.library(other)["trainingCount"], 0)
        self.conflict(self.train, p)
        p = self.labels(p, "approve")
        self.assertTrue(p["approved"])
        self.assertFalse(p.get("trainingSample"))
        self.assertEqual(app.library(other)["trainingCount"], 0)
        self.assertFalse(suggested().get("learned"))
        for _ in range(2):
            p = self.train(p)
            self.assertEqual(app.library(other)["trainingCount"], 1)
            self.assertTrue(suggested()["learned"])
            self.assertEqual(suggested()["angles"], ["08C"])
        p = self.labels(p, "draft", ("07A",), None)
        self.assertEqual(suggested()["angles"], ["08C"])
        self.assertFalse(p["approved"])
        self.conflict(self.train, p)
        p = self.labels(p, "approve", ("07A",), None)
        self.assertEqual(p["approvedLabels"]["angles"], ["07A"])
        self.assertEqual(p["trainingLabels"]["angles"], ["08C"])
        self.assertEqual(suggested()["angles"], ["08C"])
        p = self.train(p)
        self.assertEqual(suggested()["angles"], ["07A"])
        self.assertEqual(app.library(other)["trainingCount"], 1)
        self.labels(p, "revoke", ("07A",), None)
        self.assertEqual(app.library(other)["trainingCount"], 0)
        self.assertFalse(suggested().get("learned"))
        self.assertFalse(review.proposals(self.station))
        self.assertFalse(app.library(other)["photos"][0]["categories"])

    def test_training_subset_removal_and_stale_requests_are_independent_of_report(self):
        p = self.labels(self.upload(app.encode(cabinet(), "PNG")), "approve", ("08C", "12A"))
        for cats, angles in ((["07"], []), (["08"], ["08A"]), (["08"], ["12A"]), ([], [])):
            with self.assertRaises(HTTPException) as exc:
                self.train(p, cats, angles)
            self.assertEqual(exc.exception.status_code, 422)
        trained = self.train(p, ["08"], ["08C"])
        self.assertEqual(trained["trainingLabels"], {"categories": ["08"], "angles": ["08C"]})
        self.assertEqual(trained["approvedLabels"], p["approvedLabels"])
        self.conflict(self.train, p)
        with app.connection() as db:
            self.assertEqual(review.suggest(cabinet(), db)["categories"], ["08"])
        removed = review.training(p["id"], review.TrainingChoice(action="remove", version=trained["version"]))
        self.assertTrue(removed["approved"])
        self.assertEqual(removed["approvedLabels"], p["approvedLabels"])
        self.assertFalse(removed["trainingSample"])
        self.assertEqual(app.library(self.station)["trainingCount"], 0)
        self.conflict(self.train, trained)
        p = self.train(removed)
        p = self.labels(p, "draft", ("07A",), None)
        self.labels(p, "revoke", ("07A",), None)
        self.assertEqual(app.library(self.station)["trainingCount"], 0)

    def test_training_rejects_demo_and_document_labels(self):
        with app.connection() as db:
            p = app.add_image(db, "demo", "demo.png", picture(), demo={"approved": False})["photo"]
        p = self.labels(p, "approve", ("07A",), None)
        with self.assertRaises(HTTPException) as error:
            self.train(p)
        self.assertEqual(error.exception.status_code, 422)
        photo = self.upload(picture(1))
        for category in ("11", "14"):
            photo = app.labels(
                photo["id"],
                app.Labels(categories=[category], angles=[], approved=True, version=photo["version"]),
            )
            with self.assertRaises(HTTPException) as error:
                self.train(photo)
            self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(app.library(self.station)["trainingCount"], 0)

    def test_first_workspace_upgrade_quarantines_auto_training_even_after_undo(self):
        p = self.labels(self.upload(app.encode(cabinet(), "PNG")), "approve")
        with app.connection() as db:
            self.assertTrue(review.learn(db, p["id"], cabinet(), ["08"], ["08C"]))
            p = app.update(db, app.find(db, p["id"]), {"trainingSample": True})
            db.execute("PRAGMA user_version=2")
        token = review.batch(
            self.station,
            review.Batch(
                versions={p["id"]: p["version"]}, action="labels", categories=["07"], angles=["07A"]
            ),
        )["token"]
        app.initialize()
        review.undo(self.station, token)
        lib = app.library(self.station)
        self.assertEqual((lib["trainingCount"], lib["quarantined"]), (0, 1))
        restored = lib["photos"][0]
        self.assertTrue(restored["approved"])
        self.assertEqual(restored["approvedLabels"], p["approvedLabels"])
        self.assertFalse(restored.get("trainingSample"))
        restored = self.labels(restored, "approve")
        self.assertEqual(app.library(self.station)["trainingCount"], 0)
        self.train(restored)
        app.initialize()
        lib = app.library(self.station)
        self.assertEqual((lib["trainingCount"], lib["quarantined"]), (1, 1))
        self.assertEqual(len(list((app.DATA / "backups").glob("*.before-workspace.db"))), 1)

    def test_real_process_exit_during_write_resumes_from_durable_queue(self):
        for i in range(3):
            (self.folder / f"photo{i}.png").write_bytes(picture(i))
        # Exit the disposable child after staging its second insert but before
        # committing the matching receipt. No exception cleanup or shutdown runs.
        script = """
import app, inbox, os
app.initialize()
original = app.add_image
def interrupted(*args):
    result = original(*args)
    if args[2] == 'photo1.png':
        os._exit(23)
    return result
app.add_image = interrupted
inbox.scan()
"""
        child = subprocess.run(
            [sys.executable, "-c", script],
            cwd=app.ROOT,
            env={**os.environ, "ELECARE_DATA": str(app.DATA)},
            timeout=45,
            check=False,
        )
        self.assertEqual(child.returncode, 23)
        self.assertEqual(len(app.library(self.station)["photos"]), 1)
        self.assertEqual(self.entries()["photo1.png"]["state"], "waiting")
        app.initialize()
        inbox.scan()
        self.assertEqual(len(app.library(self.station)["photos"]), 3)
        self.assertEqual({r["state"] for r in self.entries().values()}, {"imported"})
        with app.connection() as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_quarantine_preserves_legacy_album_and_restore(self):
        album = app.create_station(app.NewStation(name="Thử nghiệm"))["id"]
        raw = app.encode(cabinet(), "PNG")
        p = self.upload(raw, album)
        with app.connection() as db:
            review.learn(db, p["id"], cabinet(), ["08"], ["08C"])
            app.update(
                db, app.find(db, p["id"]), {"categories": ["08"], "angles": ["08C"], "trainingSample": True}
            )
            db.execute("PRAGMA user_version=0")
        app.initialize()
        app.initialize()
        lib = app.library(album)
        self.assertIsNone(lib["profile"])
        self.assertEqual((lib["trainingCount"], lib["quarantined"]), (0, 1))
        self.assertEqual(lib["photos"][0]["angles"], ["08C"])
        review.profile(album, profile(visit=2))
        self.assertEqual(app.library(album)["profile"]["station"], album)
        (backup,) = (app.DATA / "backups").glob("*.before-workspace.db")
        restored = sqlite3.connect(self.root / "restored.db")
        source = sqlite3.connect(backup)
        try:
            source.backup(restored)
            self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                restored.execute("SELECT original FROM images WHERE station=?", (album,)).fetchone()[0], raw
            )
            self.assertEqual(restored.execute("SELECT count(*) FROM corrections").fetchone()[0], 1)
        finally:
            source.close()
            restored.close()

    def test_batch_atomic_undo_and_conflicts(self):
        p, q = [self.upload(picture(i)) for i in (1, 2)]

        def apply(a, b):
            return review.batch(
                self.station,
                review.Batch(
                    versions={a["id"]: a["version"], b["id"]: b["version"]},
                    categories=["08", "12"],
                    angles=["08C", "12A"],
                    cabinet=3,
                    action="labels",
                ),
            )["token"]

        token = apply(p, q)
        self.assertEqual(review.undo(self.station, token), {"count": 2})
        self.conflict(review.undo, self.station, token)
        p, q = app.library(self.station)["photos"]
        self.assertFalse(p["categories"] or q["categories"])
        token = apply(p, q)
        p, q = app.library(self.station)["photos"]
        self.labels(q, "approve")
        self.conflict(review.undo, self.station, token)
        self.assertEqual(app.library(self.station)["photos"][0], p)
        self.conflict(apply, p, q)
        self.assertEqual(app.library(self.station)["photos"][0], p)
        with self.assertRaises(HTTPException):
            self.labels(p, "approve", unit=None)

    def test_layer_preview_update_remove_export_and_preserve_exif(self):
        camera = Image.new("RGB", (900, 650), "lightgray")
        exif = Image.Exif()
        exif[36867] = "2025:04:01 08:30:00"
        stream = BytesIO()
        camera.save(stream, "JPEG", exif=exif)
        raw = stream.getvalue()
        p = self.upload(raw, name="photo.jpg")
        q = self.upload(picture(2))
        layer = review.Layer(text="Đã kiểm tra")
        self.assertEqual(p["captured"], exif[36867])
        self.assertNotEqual(p["imported"], p["captured"])
        review.save_template(review.Template(name="Thử", text=layer.text))
        self.assertTrue(review.preview_annotation(p["id"], review.Preview(version=1, layer=layer)).body)
        self.assertFalse(app.library(self.station)["photos"][0]["edited"])

        def batch(action="layer", content=layer):
            versions = {a["id"]: a["version"] for a in app.library(self.station)["photos"]}
            return review.batch(self.station, review.Batch(action=action, layer=content, versions=versions))[
                "token"
            ]

        batch()
        second = batch(content=review.Layer(text="Kiểm tra lại"))
        review.undo(self.station, second)
        self.assertEqual(app.library(self.station)["photos"][0]["annotation"]["text"], layer.text)
        reply = app.download(self.station, app.Export())
        self.addCleanup(Path(reply.path).unlink, missing_ok=True)
        with ZipFile(reply.path) as z:
            data = z.read(next(name for name in z.namelist() if name.endswith("phan-loai.csv"))).decode(
                "utf-8-sig"
            )
            self.assertIn(layer.text, data)
            self.assertIn(exif[36867], data)
            self.assertIn(raw, [z.read(name) for name in z.namelist()])
        token = batch("remove", None)
        self.assertEqual(app.file(p["id"], "current").body, raw)
        self.assertFalse(app.library(self.station)["photos"][1]["edited"])
        review.undo(self.station, token)
        self.assertEqual(app.file(p["id"], "original").body, raw)
        self.assertEqual(app.file(q["id"], "original").body, picture(2))
        self.assertEqual(app.library(self.station)["photos"][0]["captured"], exif[36867])
        for text in ("B.HCM00001", "2026-10-01", "10:45", "10.123456, 106.54321"):
            with self.assertRaises(HTTPException):
                review.save_template(review.Template(name=text, text=text))

    def test_heic_view_keeps_original_bytes(self):
        data = picture(1, "HEIF")
        p = self.upload(data, name="test.heic")
        self.assertTrue(app.file(p["id"], "current").body.startswith(b"\xff\xd8"))
        self.assertEqual(app.file(p["id"], "original", True).body, data)
