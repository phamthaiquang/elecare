"""Regression tests for local BSS learning with synthetic images and a temporary SQLite file."""

import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageEnhance

from classify import initialize_learning, learn, learning_count, suggest


def cabinet():
    image = Image.new("RGB", (720, 480), "gray")
    draw = ImageDraw.Draw(image)
    draw.rectangle((290, 78, 485, 385), fill="white", outline="black", width=8)
    for index in range(6):
        row, column = divmod(index, 2)
        x, y = 305 + 84 * column, 100 + 90 * row
        draw.rectangle((x, y, x + 76, y + 70), fill="orange", outline="blue", width=4)
    return image


class LearningTests(unittest.TestCase):
    def connect(self):
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
        self.db = self.connect()
        self.db.executescript("""
            CREATE TABLE stations(id TEXT PRIMARY KEY, demo INTEGER NOT NULL);
            CREATE TABLE images(id TEXT PRIMARY KEY, station TEXT REFERENCES stations(id));
            INSERT INTO stations VALUES ('A',0),('B',0),('demo',1);
            INSERT INTO images VALUES ('one','A'),('two','B'),('sample','demo');
        """)
        initialize_learning(self.db)
        self.image = cabinet()

    def test_reopen_and_match_another_exposure_with_unchanged_v03_scores(self):
        with self.db:
            self.assertTrue(learn(self.db, "one", self.image, ["12", "08"], ["12A", "08C"]))
        db = self.connect()
        initialize_learning(db)
        self.assertEqual(learning_count(db), 1)
        other = ImageEnhance.Brightness(self.image).enhance(0.8)
        result = suggest(other, db)
        self.assertTrue(result["learned"])
        self.assertEqual(result["categories"], ["08", "12"])
        self.assertEqual(result["angles"], ["08C", "12A"])
        self.assertEqual(result["scores"], suggest(other)["scores"])

    def test_repeated_labels_replaced_and_cleared(self):
        for _ in range(2):
            learn(self.db, "one", self.image, ["08"], ["08C"])
        learn(self.db, "one", self.image, ["07"], ["07A"])
        learn(self.db, "one", self.image, ["07"], ["07B"])
        self.assertEqual(learning_count(self.db), 1)
        result = suggest(self.image, self.db)
        self.assertEqual(result["categories"], ["07"])
        self.assertEqual(result["angles"], ["07B"])
        self.assertFalse(learn(self.db, "one", self.image, [], []))
        self.assertEqual(learning_count(self.db), 0)
        self.assertEqual(suggest(self.image, self.db), suggest(self.image))

    def test_demo_and_manual_documents_do_not_teach(self):
        self.assertFalse(learn(self.db, "sample", self.image, ["08"], ["08C"]))
        learn(self.db, "one", self.image, ["08", "11"], ["08B"])
        self.assertEqual(suggest(self.image, self.db)["categories"], ["08"])
        self.assertFalse(learn(self.db, "one", self.image, ["11", "14"], []))
        self.assertEqual(learning_count(self.db), 0)

    def test_unrelated_image_and_conflicting_stations_keep_v03(self):
        learn(self.db, "one", self.image, ["08"], ["08C"])
        other = Image.new("RGB", (720, 480), "lightblue")
        draw = ImageDraw.Draw(other)
        draw.rectangle((280, 100, 340, 480), fill="silver", outline="black", width=2)
        draw.ellipse((255, 70, 365, 180), fill="yellow", outline="black", width=4)
        self.assertEqual(suggest(other, self.db), suggest(other))
        learn(self.db, "two", self.image, ["07"], ["07A"])
        self.assertEqual(suggest(self.image, self.db), suggest(self.image))

    def test_rollback_and_source_removal(self):
        with self.db:
            learn(self.db, "one", self.image, ["08"], ["08B"])
        learn(self.db, "one", self.image, ["12"], ["12A"])
        self.db.rollback()
        self.assertEqual(suggest(self.image, self.db)["categories"], ["08"])
        self.db.execute("DELETE FROM images WHERE id='one'")
        self.assertEqual(learning_count(self.db), 0)
        self.assertEqual(suggest(self.image, self.db), suggest(self.image))
