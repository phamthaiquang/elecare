"""Exercise camera-note processing with generated, non-customer photographs."""

import unittest
from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from vision import apply_overlay, detect_overlay, erase, extract_overlay, recognize, stamp


def camera_photo(blue=False):
    """Two common timestamp layouts with separate compass and sign text."""
    if blue:
        size, color, font_size, spacing = (1152, 2048), "#17446a", 41, 52
        lines = [
            "11/04/2032 12:34:56",
            "+00.123456 +000.987654",
            "120° E",
            "P. Minh Họa",
            "Thành Phố Mô Phỏng",
            "Việt Nam",
            "B.XYZ00042",
        ]
    else:
        size, color, font_size, spacing = (1368, 1824), "#bd0a29", 55, 64
        lines = [
            "16 Oct 2032 at 09:45:15",
            "+00.345678,+000.987654",
            "300° NW",
            "42 Đường Mẫu",
            "Thành Phố Mô Phỏng",
            "P. Thử Nghiệm",
            "Việt Nam",
            "Xyz00042",
            "Bss",
        ]
    try:
        font = ImageFont.truetype("LiberationSans-Regular.ttf", font_size)
    except OSError:
        font = ImageFont.truetype("arial.ttf", font_size)
    image = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(image)
    draw.text((20, size[1] - 120), "NE", font=font)
    for y in range(950, 1500, 80):
        draw.text((80, y), "BẢNG HƯỚNG DẪN VÀ THÔNG TIN", font=font)
    clean = image.copy()
    x, y = (1125, 35) if blue else (1328, 55)
    positions = [(x, y + i * spacing) for i in range(len(lines))]
    if not blue:
        shadow = Image.new("RGBA", size)
        pen = ImageDraw.Draw(shadow)
        for (x, y), line in zip(positions, lines):
            pen.text((x + 2, y + 2), line, font=font, anchor="rt", fill="#0000008a")
        shadow = shadow.filter(ImageFilter.GaussianBlur(2))
        image.paste(shadow, mask=shadow)
    for point, line in zip(positions, lines):
        draw.text(
            point, line, font=font, anchor="rt", fill="white", stroke_width=int(blue), stroke_fill="#111"
        )
    stream = BytesIO()
    image.save(stream, format="JPEG", quality=85)
    stream.seek(0)
    with Image.open(stream) as jpeg:
        return jpeg.convert("RGB"), clean, lines


class CameraNotes(unittest.TestCase):
    def test_bottom_right_timestamp_and_station_exclude_signs(self):
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 36)
        except OSError:
            font = ImageFont.truetype("arial.ttf", 36)
        for code in ("B.HCM00004", "B.HCM00005", "B.HCM00006", "BẢNG HƯỚNG DẪN"):
            photo = Image.new("RGB", (920, 580), "#346768")
            draw = ImageDraw.Draw(photo)
            draw.text((464, 464), code, fill="white", font=font)
            draw.text((464, 503), "01/06/2026 10:00", fill="white", font=font)
            box = detect_overlay(photo)
            if code.startswith("B."):
                self.assertIsNotNone(box)
                result = recognize(photo, box)["text"]
                self.assertIn(code, result.replace("O", "0"))
                self.assertIn("01/06/2026 10:00", result)
            else:
                self.assertIsNone(box)
        self.assertIsNone(detect_overlay(camera_photo(blue=True)[1]))

    def test_date_gps_and_station(self):
        for blue in (True, False):
            with self.subTest(blue=blue):
                photo, clean, rows = camera_photo(blue)
                self.assertIsNone(detect_overlay(clean))
                result = recognize(photo)
                self.assertIn(rows[0], result["text"])
                self.assertIn(rows[1], result["text"])
                self.assertIn(rows[-1] if blue else rows[-2], result["text"])
                self.assertNotIn("BẢNG", result["text"])
                self.assertTrue(0 < result["confidence"] <= 1)

    def test_manual_selection_excludes_other_rows(self):
        photo, _, rows = camera_photo()
        box = [690 / 1368, 113 / 1824, 649 / 1368, 61 / 1824]
        result = recognize(photo, box)
        self.assertEqual(result["box"], box)
        self.assertEqual(result["text"].strip(), rows[1])

    def test_single_line_from_small_transferred_note_keeps_thin_digits(self):
        photo, _, rows = camera_photo(blue=True)
        box = detect_overlay(photo)
        background = Image.new("RGB", (456, 608), "#bd0a29")
        small = apply_overlay(background, extract_overlay(photo, box), box)
        line = [0.69, 0.012, 0.30, 0.025]
        self.assertEqual(recognize(small, line)["text"], rows[0])
        transferred = apply_overlay(background, extract_overlay(small, line), line)
        bright = np.min(np.asarray(small), axis=2) > 100
        bright[22:] = False
        self.assertGreater(bright.sum(), 200)
        self.assertGreater((np.min(np.asarray(transferred)[bright], axis=1) > 80).mean(), 0.93)
        self.assertFalse(np.any(np.min(np.asarray(transferred)[22:], axis=2) > 80))

    def test_short_compass_line_is_transferred_and_erased(self):
        background = Image.new("RGB", (980, 680), "#344751")
        box = [0.23, 0.03, 0.74, 0.75]
        text = (
            "16 Oct 2032 at 09:45:15\n+00.345678 +000.987654\n1° N\n"
            "Q. Minh Họa\nThành Phố Mẫu\nViệt Nam\nB.XYZ00042"
        )
        photo = stamp(background, text, box, align="right", background=False)
        transferred = apply_overlay(background, extract_overlay(photo, box), box)
        white = np.min(np.asarray(photo), axis=2) > 230
        self.assertGreater((np.min(np.asarray(transferred)[white], axis=1) > 160).mean(), 0.999)
        self.assertFalse(np.any(np.min(np.asarray(erase(photo, box)), axis=2) > 160))

    def test_transfer_without_background(self):
        for blue in (True, False):
            with self.subTest(blue=blue):
                photo, _, _ = camera_photo(blue)
                box = detect_overlay(photo)
                self.assertIsNotNone(box)
                layer = extract_overlay(photo, box)
                self.assertIsNotNone(layer)
                self.assertEqual(layer.mode, "RGBA")
                pixels = np.asarray(layer)
                self.assertGreater((pixels[:, :, 3] == 0).mean(), 0.6)
                self.assertGreater((pixels[:, :, 3] > 200).sum(), 3000)
                self.assertTrue(np.array_equal(pixels[:, :, 0], pixels[:, :, 2]))
                destination = Image.new("RGB", (800, 600), "#098844")
                changed = apply_overlay(destination, layer, [0.25, 0.25, 0.5, 0.5])
                self.assertEqual(changed.mode, "RGB")
                self.assertEqual(changed.size, destination.size)
                modified = np.any(np.asarray(changed) != np.asarray(destination), axis=2)
                self.assertTrue(modified.any())
                modified[150:450, 200:600] = False
                self.assertFalse(modified.any())
                cleaned = erase(photo, box)
                self.assertIsNone(detect_overlay(cleaned))
                self.assertIsNotNone(detect_overlay(apply_overlay(cleaned, layer, box)))

    def test_aspect_and_corner_on_different_photo_sizes(self):
        image = Image.new("RGB", (200, 100))
        layer = Image.new("RGBA", (50, 50), "white")
        box = [0.5, 0, 0.5, 0.5]
        self.assertEqual(apply_overlay(image, layer, box).getbbox(), (150, 0, 200, 50))
        self.assertEqual(apply_overlay(image, layer, box, False).getbbox(), (100, 0, 200, 50))

    def test_no_text_gives_no_layer(self):
        image = Image.new("RGB", (800, 600), "#197ab4")
        ImageDraw.Draw(image).rectangle((260, 55, 300, 93), fill="white")
        self.assertIsNone(extract_overlay(image, [0, 0, 1, 1]))
        self.assertIsNone(extract_overlay(image, [0, 0, 0.1, 0.1]))

    def test_initial_with_descender_keeps_whole_stroke(self):
        image = Image.new("RGB", (1000, 750), "#344751")
        box = [0.53, 0.03, 0.43, 0.40]
        text = (
            "16 Oct 2032 at 09:45:15\n+00.345678 +000.987654\n120° E\n"
            "Q. Minh Họa\nThành Phố Mẫu\nViệt Nam\nB.XYZ00042"
        )
        photo = stamp(image, text, box, align="right", background=False)
        layer = extract_overlay(photo, box)
        self.assertIsNotNone(layer)
        transfer = apply_overlay(image, layer, box)
        white = np.min(np.asarray(photo), axis=2) > 230
        self.assertGreater((np.min(np.asarray(transfer)[white], axis=1) > 200).mean(), 0.995)
