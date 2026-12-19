"""OCR and non-destructive note editing on upright RGB images."""

import os
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from math import ceil, isfinite
from pathlib import Path

import cv2
import numpy as np
import pytesseract
from PIL import Image, ImageColor, ImageDraw, ImageFont

_TESSDATA = Path(__file__).resolve().parent / ".tessdata"
if (_TESSDATA / "vie.traineddata").is_file():
    # manager starts both verify and serve in the release folder. Keep the
    # Windows installation path out of Tesseract's narrow-character getenv().
    os.environ["TESSDATA_PREFIX"] = (
        _TESSDATA.name if Path.cwd().resolve() == _TESSDATA.parent else str(_TESSDATA)
    )
if os.getenv("ELECARE_TESSERACT"):
    pytesseract.pytesseract.tesseract_cmd = os.environ["ELECARE_TESSERACT"]
elif os.name == "nt" and not shutil.which("tesseract"):
    executable = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR" / "tesseract.exe"
    if executable.is_file():
        pytesseract.pytesseract.tesseract_cmd = str(executable)


def _rect(image, box):
    if box is None or len(box) != 4 or not all(isfinite(n) for n in box):
        raise ValueError("Hãy chọn vùng ghi chú.")
    x, y, w, h = box
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > 1.00001 or y + h > 1.00001:
        raise ValueError("Vùng ghi chú phải nằm trong ảnh.")
    left, top = round(x * image.width), round(y * image.height)
    right, bottom = round((x + w) * image.width), round((y + h) * image.height)
    if right - left < 2 or bottom - top < 2:
        raise ValueError("Vùng ghi chú quá nhỏ.")
    return left, top, right, bottom


@dataclass
class _Line:
    text: str
    confidence: float
    left: int
    top: int
    right: int
    bottom: int

    @property
    def height(self):
        return self.bottom - self.top


def _ocr_data(pixels, manual, lang="vie+eng", timeout=5):
    return pytesseract.image_to_data(
        pixels,
        lang=lang,
        config="--psm 6" if manual else "--psm 11",
        output_type=pytesseract.Output.DICT,
        timeout=timeout,
    )


def verify_ocr():
    # --list-langs only enumerates files. Load each model separately because
    # Tesseract can silently fall back to one language in a combined request.
    sample = np.full((96, 320), 255, dtype=np.uint8)
    cv2.putText(sample, "ELECARE", (24, 72), cv2.FONT_HERSHEY_SIMPLEX, 2, 0, 3, cv2.LINE_AA)
    for lang in ("vie", "eng"):
        try:
            result = _ocr_data(sample, manual=True, lang=lang, timeout=30)
            if not any(word.strip() for word in result.get("text", [])):
                raise RuntimeError("Không đọc được chữ trên ảnh thử.")
        except (OSError, RuntimeError, ValueError) as exc:
            raise RuntimeError(f"Không thể chạy Tesseract với {lang}.traineddata. {exc}") from exc


def _ocr_lines(pixels, manual):
    try:
        data = _ocr_data(pixels, manual)
    except RuntimeError as error:
        if "timeout" in str(error).lower():
            return []
        raise
    words = defaultdict(list)
    for i, word in enumerate(data["text"]):
        if word.strip():
            key = data["block_num"][i], data["par_num"][i], data["line_num"][i]
            words[key].append(i)
    lines = []
    for ids in words.values():
        text = " ".join(data["text"][i] for i in ids)
        confidence = sum(float(data["conf"][i]) for i in ids) / len(ids) / 100
        if not manual and (confidence < 0.28 or sum(c.isalnum() for c in text) < 3):
            continue
        lines.append(
            _Line(
                text,
                confidence,
                min(data["left"][i] for i in ids),
                min(data["top"][i] for i in ids),
                max(data["left"][i] + data["width"][i] for i in ids),
                max(data["top"][i] + data["height"][i] for i in ids),
            )
        )
    return sorted(lines, key=lambda line: (line.top, line.left))


def _blocks(lines):
    """Join vertically adjacent lines, keeping distant equipment labels separate."""
    groups = []
    for line in lines:
        for group in reversed(groups):
            prev = group[-1]
            height = max(prev.height, line.height)
            gap = max(line.left - prev.right, prev.left - line.right)
            if line.top - prev.bottom < 1.5 * height and gap < 2 * height:
                group.append(line)
                break
        else:
            groups.append([line])
    return groups


def _score(group, height):
    # Camera overlays often contain a date, time, GPS coordinates or a NoteCam label.
    body = " ".join(line.text for line in group)
    camera = re.search(r"\d{1,4}[:/.-]\d{2}[:/.-]\d{1,4}|\d+\.\d{4,}|note:|ghi chú", body, re.IGNORECASE)
    edge = group[0].top < height * 0.18 or group[-1].bottom > height * 0.75
    quality = sum(line.confidence * min(len(line.text), 40) for line in group)
    return quality + 24 * bool(camera) + 6 * edge


def _foreground(pixels):
    """Find bright white/yellow or dark lettering and discard long edges and noise."""
    bright = cv2.inRange(pixels, (206, 182, 0), (255, 255, 255))
    dark = cv2.inRange(pixels, (0, 0, 0), (68, 68, 68))
    h, w = bright.shape
    best_score = 0
    ink = None
    radius = 1
    for foreground in (bright, dark):
        _, labels, stats, _ = cv2.connectedComponentsWithStats(foreground)
        widths, heights, areas = stats[:, 2:].T
        valid = (areas >= 3) & (areas < 0.25 * w * h) & (widths < 0.95 * w)
        valid &= (widths < 6 * heights) & (heights < 14 * widths)
        valid[0] = False
        glyphs = valid & (heights >= 6) & (widths < 2 * heights)
        # Repeated glyph heights distinguish solid letters from fragmented outlines.
        glyph_heights = heights[glyphs]
        if glyph_heights.size == 0:
            continue
        histogram = np.bincount(glyph_heights)
        support = np.convolve(histogram, [1, 1, 1], mode="same")
        score = np.sum(support[glyph_heights] * areas[glyphs])
        if score > best_score:
            best_score = score
            ink = valid[labels].astype(np.uint8) * 255
            radius = max(1, round(float(np.median(glyph_heights)) * 0.14))
    return ink, radius


def _white_ink(pixels, threshold=190):
    """Isolate bright letters above the local background, including over white signs."""
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    radius = min(20, max(2, round(pixels.shape[1] * 0.015)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2)
    contrast = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
    return ((gray >= threshold) & (contrast > 24)).astype(np.uint8) * 255


def detect_overlay(image: Image.Image) -> list[float] | None:
    """Locate a stack of right-aligned camera lines without invoking Tesseract."""
    # Normalize to 1,000 units across the photo. Work only on the upper right.
    scale = 1000 / image.width
    height = min(round(image.height * scale), 640)
    if height < 140 or image.width < 180:
        return None
    origin = 300
    roi = image.crop((round(origin / scale), 0, image.width, round(height / scale)))
    roi = roi.convert("RGB").resize((1000 - origin, height), Image.Resampling.BILINEAR)
    _, _, stats, _ = cv2.connectedComponentsWithStats(_white_ink(np.asarray(roi)))
    x, y, w, h, area = stats[1:].T
    x = x + origin
    valid = (h >= 11) & (h <= 45) & (w < 56) & (area > 20) & (area < 0.86 * w * h)
    # Baselines survive accents and punctuation better than connected line boxes.
    right, bottom = x + w, y + h
    rows = []
    for baseline in sorted(set(bottom[valid])):
        hits = np.flatnonzero(valid & (abs(bottom - baseline) <= 4))
        if len(hits) < 3 or max(right[hits]) < 910:
            continue
        hits = hits[np.argsort(x[hits])]
        gaps = np.flatnonzero(x[hits[1:]] - right[hits[:-1]] > 55)
        if gaps.size:
            hits = hits[gaps[-1] + 1 :]
        if len(hits) < 3:
            continue
        row = (
            int(np.median(bottom[hits])),
            int(x[hits[0]]),
            int(max(right[hits])),
            int(min(y[hits])),
            len(hits),
        )
        if rows and row[0] - rows[-1][0] < 18:
            if rows[-1][4] >= len(hits):
                continue
            rows.pop()
        rows.append(row)

    for i, first in enumerate(rows):
        if first[0] > 185 or first[2] - first[1] < 240:
            continue
        group = [first]
        for row in rows[i + 1 :]:
            delta = row[0] - group[-1][0]
            if delta > 108:
                break
            if delta >= 30 and abs(row[2] - first[2]) < 29:
                group.append(row)
        if len(group) < 4 or sum(r[4] for r in group) < 23:
            continue
        # Leave room for the + sign, which may be smaller than the other GPS glyphs.
        left = min(r[1] for r in group) - 40
        top = max(0, first[3] - 12)
        end = min(1000, max(r[2] for r in group) + 12)
        base = min(height, group[-1][0] + 16)
        return [
            left / 1000,
            top / scale / image.height,
            (end - left) / 1000,
            (base - top) / scale / image.height,
        ]
    return None


def _camera_ink(region, threshold):
    """Keep small bright features, including GPS signs, digits, and diacritics."""
    mask = _white_ink(region, threshold)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    widths, heights, areas = stats[:, 2:].T
    line_height = max(mask.shape) / 8
    valid = (areas >= 2) & (heights < line_height) & (widths < 2 * line_height)
    valid[0] = False
    return valid[labels].astype(np.uint8) * 255


def recognize(image: Image.Image, box: list[float] | None = None) -> dict:
    """Read a selected area or suggest the most likely overlay on the full photo."""
    manual = box is not None
    if not manual:
        detected = detect_overlay(image)
        if detected:
            region = image.crop(_rect(image, detected)).convert("RGB")
            # Smaller photos have more antialiased pixels along each thin stroke.
            threshold = 170 if image.width < 900 else 206
            ink = _camera_ink(np.asarray(region), threshold)
            lines = _ocr_lines(255 - ink, True)
            if len(lines) >= 3:
                return {
                    "text": "\n".join(line.text for line in lines),
                    "box": detected,
                    "confidence": round(sum(line.confidence for line in lines) / len(lines), 3),
                }
    source = image.crop(_rect(image, box)) if manual else image
    longest = max(source.size)
    target = 600 if manual else 1024
    scale = min(3.0, target / longest) if longest < target else min(1, 1800 / longest)
    resized = source.convert("RGB").resize(
        tuple(max(1, round(n * scale)) for n in source.size), Image.Resampling.LANCZOS
    )
    gray = np.asarray(resized.convert("L"))
    ink, _ = _foreground(np.asarray(resized))
    # Preserve antialiasing on small inputs. A hard threshold can lose thin accents.
    candidates = [gray]
    if ink is not None:
        candidates.insert(0 if longest >= target else 1, 255 - ink)
    groups = []
    for pixels in candidates:
        lines = _ocr_lines(pixels, manual)
        groups.extend([lines] if manual and lines else _blocks(lines))
        if any(
            _score(group, resized.height) >= 22 and max(line.confidence for line in group) >= 0.7
            for group in groups
        ):
            break
    if not manual:
        groups = [group for group in groups if any(line.confidence >= 0.5 for line in group)]
    if not groups:
        return {"text": "", "box": box, "confidence": 0.0}
    best = max(groups, key=lambda group: _score(group, resized.height))
    if not manual:
        pad = ceil(max(line.height for line in best) * 0.40)
        left = max(0, min(line.left for line in best) - pad)
        top = max(0, min(line.top for line in best) - pad)
        right = min(resized.width, max(line.right for line in best) + pad)
        bottom = min(resized.height, max(line.bottom for line in best) + pad)
        box = [
            left / resized.width,
            top / resized.height,
            (right - left) / resized.width,
            (bottom - top) / resized.height,
        ]
    return {
        "text": "\n".join(line.text for line in best),
        "box": box,
        "confidence": round(sum(line.confidence for line in best) / len(best), 3),
    }


def _ink_mask(region):
    # Keep dots and Vietnamese diacritics even on low-resolution crops.
    height, width = region.shape[:2]
    small = max(width, height) < 512
    if small:
        region = cv2.resize(region, None, fx=2, fy=2, interpolation=cv2.INTER_LANCZOS4)
    ink, radius = _foreground(region)
    if ink is None:
        raise ValueError("Không tách được chữ. Hãy chọn sát chữ hoặc dùng xóa cả vùng.")
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2)
    mask = cv2.dilate(ink, kernel)
    if small:
        mask = cv2.resize(mask, (width, height), interpolation=cv2.INTER_AREA)
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
    return mask


def erase(image: Image.Image, box, mode="text") -> Image.Image:
    """Inpaint only masked pixels. The original image remains available to callers."""
    if mode not in ("text", "area"):
        raise ValueError("Kiểu xóa không hợp lệ.")
    left, top, right, bottom = _rect(image, box)
    result = image.convert("RGB")
    pad = 32
    x, y = max(0, left - pad), max(0, top - pad)
    crop = result.crop((x, y, min(result.width, right + pad), min(result.height, bottom + pad)))
    pixels = np.asarray(crop)
    mask = np.zeros(pixels.shape[:2], np.uint8)
    target = np.s_[top - y : bottom - y, left - x : right - x]
    if mode == "area":
        mask[target] = 255
    elif box[2] >= 0.25 and box[1] < 0.16 and box[0] + box[2] > 0.86 and detect_overlay(image):
        # Include the shadow and thin outline of the white camera overlay.
        radius = max(2, round(image.width * 0.0045))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2)
        mask[target] = cv2.dilate(_camera_ink(pixels[target], 170), kernel)
    else:
        mask[target] = _ink_mask(pixels[target])
    if not mask.any():
        raise ValueError("Không thấy chữ trong vùng đã chọn.")
    if mask.all():
        raise ValueError("Cần giữ lại phần nền quanh vùng xóa.")
    restored = cv2.inpaint(pixels, mask, 3, cv2.INPAINT_TELEA)
    result.paste(Image.fromarray(restored), (x, y))
    return result


def _layout(text, size, width, height, align):
    face = "LiberationSans-Regular.ttf" if align == "right" else "DejaVuSans.ttf"
    try:
        font = ImageFont.truetype(face, size)
    except OSError:
        font = ImageFont.truetype("arial.ttf", size)
    if align == "right":
        # A camera overlay uses one row each for time, GPS, heading, address, etc.
        body = text
    else:
        lines = []
        for paragraph in text.splitlines():
            line = ""
            for word in paragraph.split():
                if font.getlength(word) > width:
                    return None
                candidate = f"{line} {word}".strip()
                if font.getlength(candidate) > width:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        body = "\n".join(lines)
    stroke = max(1, size // (42 if align == "right" else 22))
    style = {"font": font, "spacing": max(1, size // 5), "stroke_width": stroke, "align": align}
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    x, y, r, b = draw.multiline_textbbox((0, 0), body, **style)
    if r - x <= width and b - y <= height:
        return body, style, r if align == "right" else x, y
    return None


def stamp(image: Image.Image, text: str, box, color="#ffffff", background=True, align="left") -> Image.Image:
    """Fit Unicode text into a user-selected box, preserving line breaks."""
    left, top, right, bottom = _rect(image, box)
    if align not in ("left", "right"):
        raise ValueError("Kiểu căn lề không hợp lệ.")
    text = text.strip()
    if not text:
        raise ValueError("Nhập nội dung ghi chú.")
    rgb = ImageColor.getrgb(color)[:3]
    shade = (0, 0, 0) if sum(rgb) >= 360 else (255, 255, 255)
    margin = 0.02 if align == "right" else 0.055
    padding = max(2, round(min(right - left, bottom - top) * margin))
    width, height = right - left - 2 * padding, bottom - top - 2 * padding
    lo, hi, fit = 6, min(height * 2, 400), None
    while lo <= hi:
        size = (lo + hi) // 2
        trial = _layout(text, size, width, height, align)
        if trial:
            fit = trial
            lo = size + 1
        else:
            hi = size - 1
    if fit is None:
        raise ValueError("Hãy mở rộng vùng ghi chú hoặc rút ngắn nội dung.")
    body, style, x, y = fit
    result = image.convert("RGB")
    draw = ImageDraw.Draw(result, "RGBA")
    if background:
        draw.rounded_rectangle((left, top, right - 1, bottom - 1), radius=padding, fill=(*shade, 165))
    anchor = right - padding if align == "right" else left + padding
    draw.multiline_text((anchor - x, top + padding - y), body, fill=rgb, stroke_fill=shade, **style)
    return result
