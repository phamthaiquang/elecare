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


def _top_overlay(image: Image.Image) -> list[float] | None:
    """Locate a stack of right-aligned camera lines without invoking Tesseract."""
    # Normalize to 1,000 units across the photo. Work only on the upper right.
    scale = 1000 / image.width
    height = min(round(image.height * scale), 640)
    if height < 140 or image.width < 180:
        return None
    origin = 150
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
        # The first one or two narrow digits and a GPS sign may fail the
        # component filter against glare. Include their space in automatic crops.
        left = max(0, min(r[1] for r in group) - 64)
        top = max(0, first[3] - 16)
        end = min(1000, max(r[2] for r in group) + 12)
        base = min(height, group[-1][0] + 16)
        return [
            left / 1000,
            top / scale / image.height,
            (end - left) / 1000,
            min(base / scale / image.height, 1) - top / scale / image.height,
        ]
    return None


def _camera_strokes(region):
    """Find white letters with repeated baselines, including their adjacent accents."""
    mask = _white_ink(region, 170)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    _, y, widths, heights, areas = stats.T
    letters = (heights >= 7) & (widths <= 2 * heights) & (areas >= 9)
    letters &= (areas < 0.9 * widths * heights) & (widths < mask.shape[1] * 0.22)
    letters[0] = False
    if letters.sum() < 4:
        return None
    # Count similarly sized glyphs on the same baseline. Avoid mistaking a
    # few isolated reflections on the equipment for a transferable note.
    histogram = np.bincount(heights[letters], weights=areas[letters])
    size = int(np.argmax(np.convolve(histogram, [1, 1, 1], mode="same")))
    letters &= (heights >= size * 0.55) & (heights <= size * 1.6)
    bottom = y + heights
    counts = np.bincount(bottom[letters], minlength=mask.shape[0] + 1)
    support = np.convolve(counts, np.ones(2 * max(2, size // 6) + 1), mode="same")
    letters &= support[bottom] >= 3
    if letters.sum() < 4:
        return None
    # Keep dots, degree symbols and Vietnamese diacritics near the main glyphs.
    nearby = cv2.dilate(letters[labels].astype(np.uint8), np.ones((size + 1, 2 * size + 1), np.uint8))
    small = (heights < 1.6 * size) & (widths < 2.5 * size) & (areas > 1)
    small &= (areas < 0.85 * widths * heights) | (widths < 0.5 * size) | (heights < 0.4 * size)
    small[0] = False
    # A descender (e.g. Q) can miss the main baseline. If the nearby zone
    # reaches a letter, keep its whole connected stroke, not just its edge.
    touches_line = np.bincount(labels[nearby > 0], minlength=len(stats)) > 0
    ink = (small & touches_line)[labels].astype(np.uint8) * 255
    if not 0.006 <= np.count_nonzero(ink) / ink.size <= 0.45:
        return None
    # A bright saturated texture can pass the luminance filter, but camera
    # lettering should have a neutral white core even after JPEG compression.
    if np.mean(np.min(region[ink > 0], axis=1) >= 185) < 0.35:
        return None
    _recover_strokes(region, ink, size, support)
    return ink, size


def _recover_strokes(region, ink, size, support):
    """Fill gaps in the validated camera mask, using the measured glyph height."""
    if size < 14:
        # Thin, downsampled strokes can consist entirely of blended pixels.
        # Only recover them near existing ink on a sufficiently dark backdrop.
        minimum = region.min(axis=2)
        base = np.median(minimum)
        if base < 80:
            near = _expand(ink, max(3, round(size * 0.6)))
            ink[(near > 0) & (minimum >= base + 50)] = 255
    elif min(region.shape[:2]) > 3 * size:
        # A short heading (one digit and a compass letter) has fewer than
        # three baseline hits. A bright cable can also join a letter to the
        # background. Recheck compact, near-white cores at the known type size.
        minimum = region.min(axis=2)
        white = (minimum >= 243).astype(np.uint8)
        _, components, parts, _ = cv2.connectedComponentsWithStats(white)
        x, y, w, h, area = parts.T
        glyphs = (h >= size * 0.55) & (h <= size * 1.45) & (w <= size * 1.4)
        glyphs &= (area > size) & (area < w * h * 0.9)
        glyphs[0] = False
        baselines = y + h
        counts = np.bincount(baselines[glyphs], minlength=ink.shape[0] + 1)
        aligned = np.convolve(counts, np.ones(2 * max(2, size // 6) + 1), mode="same")
        glyphs &= (support[baselines] >= 3) | ((aligned[baselines] >= 2) & (x > ink.shape[1] * 0.65))
        vicinity = cv2.dilate(glyphs[components].astype(np.uint8), np.ones((size, size + 1), np.uint8))
        accents = (h < size * 0.55) & (w < size * 0.65) & (area >= 3)
        peaks = np.bincount(components[minimum >= 248], minlength=len(parts))
        accents &= peaks > 0
        touches = np.bincount(components[vicinity > 0], minlength=len(parts)) > 0
        ink[(glyphs | (accents & touches))[components]] = 255
        # On high-contrast notes, exclude isolated reflections with no white
        # core. Keep the dimmer edges of every connected letter intact.
        if np.median(minimum[ink > 0]) > 225:
            count, components = cv2.connectedComponents(ink)
            white_core = np.bincount(components[minimum >= 224], minlength=count)
            ink[white_core[components] == 0] = 0


def _expand(ink, radius):
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2)
    return cv2.dilate(ink, kernel)


def _station_timestamp(lines, *, allow_ambiguous=False):
    if len(lines) != 2:
        return False
    body = " ".join(line.text for line in lines)
    code = r"HCM[\dO]{5}" if allow_ambiguous else r"HCM\d{5}"
    return bool(
        re.search(r"\b(?:B[. ]*)?(?:" + code + r"|(?!HCM)[A-Z]{2,4}\d{4,6})\b", body, re.I)
        and re.search(r"\b\d{1,4}[./-]\d{1,2}[./-]\d{2,4}\s+\d{1,2}:\d{2}\b", body)
    )


def detect_overlay(image: Image.Image) -> list[float] | None:
    top = _top_overlay(image)
    if top or min(image.size) < 180:
        return top
    # Short camera labels lack the four right-aligned baselines used above.
    # Limit the OCR fallback to two distinct lines in the lower right corner.
    w, h = image.size
    left, y = round(w * 0.38), round(h * 0.7)
    crop = image.crop((left, y, w, h)).convert("RGB")
    crop.thumbnail((800, 600))
    strokes = _camera_strokes(np.asarray(crop))
    if strokes is None:
        return None
    ink, size = strokes
    rows = np.flatnonzero(np.count_nonzero(ink, axis=1) >= 4)
    groups = np.split(rows, np.flatnonzero(np.diff(rows) > max(2, size // 5)) + 1)
    if len([g for g in groups if len(g) >= size / 2]) != 2:
        return None
    x, t, width, height = cv2.boundingRect(ink)
    if width < crop.width * 0.25 or x + width < crop.width * 0.6 or height > 4 * size:
        return None
    pad = round(size * 0.5)
    sx, sy = (w - left) / crop.width, (h - y) / crop.height
    x0, y0 = left + max(0, x - pad) * sx, y + max(0, t - pad) * sy
    x1, y1 = min(w, left + (x + width + pad) * sx), min(h, y + (t + height + pad) * sy)
    box = [x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h]
    try:
        lines = _camera_ocr(image.crop(_rect(image, box)))
    except (ValueError, RuntimeError, OSError):
        return None
    return box if _station_timestamp(lines, allow_ambiguous=True) else None


def extract_overlay(image: Image.Image, box) -> Image.Image | None:
    """Recover white glyphs and dark shadow on a transparent, crop-sized canvas."""
    region = np.asarray(image.crop(_rect(image, box)).convert("RGB"))
    strokes = _camera_strokes(region)
    if strokes is None:
        return None
    ink, size = strokes
    # A bright sign behind a timestamp can pass the contrast threshold.
    # Require a white core before estimating the opacity of its surrounding edge.
    minimum = region.min(axis=2)
    cutoff = min(125 if size < 14 else 190, np.percentile(minimum[ink > 0], 75) - 18)
    core = ((minimum >= cutoff) & (ink > 0)).astype(np.uint8) * 255
    ink &= _expand(core, max(1, size // 20))
    halo = _expand(ink, max(2, round(size * 0.18)))
    # Estimate the background around each stroke, then unmix a white or black
    # layer. Do not copy any of the source photograph's color into the layer.
    active = halo > 0
    background = cv2.inpaint(region, halo, 3, cv2.INPAINT_NS)[active].astype(np.float32)
    delta = region[active] - background

    def opacity(color):
        direction = color - background
        strength = np.sum(delta * direction, axis=1)
        return np.clip(strength / np.maximum(np.sum(direction**2, axis=1), 400), 0, 1)

    light = opacity(255)
    dark = opacity(0)
    edge = _expand(ink, max(1, size // 18))[active]
    white = (ink[active] > 0) | ((edge > 0) & (light > dark) & (light > 0.08))
    # Recover white ink across changes in the background, where interpolation
    # underestimates its opacity. Discard color edges unrelated to the shadow.
    values = region[active].astype(np.float32)
    light = np.maximum(light, np.clip((minimum[active].astype(np.float32) - 180) / 60, 0, 1))
    shadow_error = np.max(np.abs(values - background * (1 - dark[:, None])), axis=1)
    dark *= np.clip((55 - shadow_error) / 30, 0, 1)
    white &= (ink[active] > 0) | (minimum[active] > 178)
    alpha = np.where(white, light, dark)
    alpha[alpha < 0.05] = 0
    if np.count_nonzero(alpha > 0.55) < 0.15 * np.count_nonzero(ink):
        return None
    rgba = np.zeros((*ink.shape, 4), dtype=np.uint8)
    rgba[active, :3] = white[:, None] * 255
    rgba[active, 3] = np.round(alpha * 255).astype(np.uint8)
    return Image.fromarray(rgba)


def apply_overlay(image: Image.Image, layer: Image.Image, box, preserve_aspect=True) -> Image.Image:
    """Place a saved transparent layer strictly inside the selected destination."""
    left, top, right, bottom = _rect(image, box)
    if layer.mode != "RGBA":
        raise ValueError("Lớp ghi chú cần có nền trong suốt.")
    width, height = right - left, bottom - top
    if preserve_aspect:
        # Anchor to the nearest corner of the photo. The normalized selection
        # stays fixed, including when the source and destination ratios differ.
        scale = min(width / layer.width, height / layer.height)
        width, height = max(1, round(scale * layer.width)), max(1, round(scale * layer.height))
        if left + right >= image.width:
            left = right - width
        if top + bottom >= image.height:
            top = bottom - height
    fitted = layer.resize((width, height), Image.Resampling.LANCZOS)
    result = image.convert("RGB")
    result.paste(fitted, (left, top), fitted.getchannel("A"))
    return result


def _camera_ocr(region):
    pixels = np.asarray(region.convert("RGB"))
    strokes = _camera_strokes(pixels)
    if strokes is None:
        return []
    ink, size = strokes
    # A border of synthetic whitespace protects a leading digit at the crop
    # boundary without bringing any pixels outside a manual selection into OCR.
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    scale = min(3, max(0.5, 36 / size))
    best, best_score = [], 0
    for threshold in (206 if size >= 25 else 170, 170 if size >= 25 else 206):
        binary = np.where((ink > 0) & (gray >= threshold), 0, 255).astype(np.uint8)
        if abs(1 - scale) > 0.25:
            binary = cv2.resize(binary, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        lines = _ocr_lines(np.pad(binary, 18, constant_values=255), True)
        for line in lines:
            # Only close OCR gaps inside a signed decimal coordinate.
            line.text = re.sub(r"([+-])\s*(\d{1,3})\s*\.\s*(\d{4,})", r"\1\2.\3", line.text)
        body = "\n".join(line.text for line in lines)
        fields = [
            re.search(r"\d{2}[ /.-](?:\d{2}|[a-z]{3})[ /.-]\d{4}.*\d{2}:\d{2}:\d{2}", body, re.IGNORECASE),
            re.search(r"[+-]\d{2}\.\d{5,}\s*,?\s*[+-]\d{3}\.\d{5,}", body),
            re.search(r"[a-z]{2,}\d{4,}", body, re.IGNORECASE),
        ]
        score = sum(2 * bool(field) for field in fields) + sum(line.confidence for line in lines)
        if score > best_score:
            best, best_score = lines, score
        if all(fields):
            break
    # On tiny single-line crops a hard threshold can join digits or remove
    # colons. Keep antialiasing and suppress the coloured background instead.
    if size < 14 and region.height < 3 * size and len(best) == 1:
        gray_ink = cv2.resize(255 - pixels.min(axis=2), None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        soft = _ocr_lines(np.pad(gray_ink, 18, constant_values=255), True)
        if len(soft) == 1 and soft[0].confidence > best[0].confidence:
            return soft
    # Re-read ambiguous station digits on the unthresholded image. Avoid
    # guessing letters or changing the user's transcription for search.
    if len(best) == 2 and not _station_timestamp(best) and any(":" in line.text for line in best):
        alternative = _ocr_lines(gray, True)
        if _station_timestamp(alternative):
            return alternative
    return best


def recognize(image: Image.Image, box: list[float] | None = None) -> dict:
    """Read a selected area or suggest the most likely overlay on the full photo."""
    manual = box is not None
    selected = box if manual else detect_overlay(image)
    if selected is not None:
        lines = _camera_ocr(image.crop(_rect(image, selected)))
        if lines and (manual or len(lines) >= 3 or _station_timestamp(lines, allow_ambiguous=True)):
            return {
                "text": "\n".join(line.text for line in lines),
                "box": selected,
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
    elif (strokes := _camera_strokes(pixels[target])) is not None:
        # Include the shadow and thin outline of the white camera overlay.
        ink, size = strokes
        mask[target] = _expand(ink, max(2, round(size * 0.18)))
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
