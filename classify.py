"""Local BSS V03 image scoring, using the supplied bss-t12-v1 model."""

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw, ImageOps

_ROOT = Path(__file__).resolve().parent / "v03"
_MODEL = json.loads((_ROOT / "model.json").read_text(encoding="utf-8"))
GATES = json.loads((_ROOT / "nguong.json").read_text(encoding="utf-8"))
_GUIDES = {
    "01": "1–2 ảnh toàn bộ tủ, đủ bốn góc tủ hoặc cụm tủ.",
    "02": "Một góc rộng thấy vị trí và hai góc khác nhau thấy biển sáng.",
    "03": "Nếu có, mỗi đèn cần một ảnh rộng thấy cột hoặc đèn và một ảnh rõ đèn sáng.",
    "04": "1–2 ảnh tủ. Mỗi bình cần 1–2 ảnh áp kế và khóa, 1–2 ảnh tem kiểm định và phiếu kiểm tra.",
    "05": "Ưu tiên tem giấy trong tủ. Dùng tem kim loại ở sườn nếu không mở được tủ.",
    "06": "Nếu có, chụp kết nối mạng của tủ đổi pin.",
    "07": "Các góc ngoài và ảnh bên trong thấy dây cùng trạng thái đấu nối.",
    "08": "Hai ảnh hai lưới lọc đã vệ sinh và lắp lại, một ảnh trong tủ thấy quạt. Mỗi khoang cần một ảnh rõ chân kết nối và con lăn.",
    "09": "Nguồn vào, cảm biến khói và tiếp địa. Cảm biến cửa thuộc mục 10.",
    "10": "Mỗi tủ cần một ảnh khóa pin, một ảnh cảm biến cửa về trạng thái ban đầu và một ảnh màn hình sau khi xong. Chụp thêm một ảnh nhả pin mỗi trạm hoặc mỗi tủ.",
    "11": "Chọn thủ công biên bản kiểm đếm (BBKK) đúng mã trạm và kỳ bảo dưỡng.",
    "12": "Ảnh thấy rõ bệ bê tông. V03 không quy định số lượng.",
    "13": "Hai ảnh mỗi tủ. Gồm camera gắn trên tủ và camera riêng của trạm nếu có.",
    "14": "Chọn thủ công ảnh hoặc PDF biên bản bảo dưỡng (BBBD) đúng mã trạm và kỳ.",
}


def _catalogue() -> list[dict]:
    names = {"11": "Biên bản kiểm đếm", "14": "Biên bản bảo dưỡng"}
    angles = {code: [] for code in _GUIDES}
    with (_ROOT / "danh-muc.csv").open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            code = row["Mục VOMS"]
            names[code] = row["Hạng mục"]
            angles[code].append({"id": row["Mã góc"], "name": row["Tên góc"]})
    return [
        {"id": code, "name": names[code], "guide": guide, "angles": angles[code]}
        for code, guide in _GUIDES.items()
    ]


def _load_session() -> ort.InferenceSession:
    backbone = (_ROOT / "mobilenetv2-embeddings.onnx").read_bytes()
    if hashlib.sha256(backbone).hexdigest() != _MODEL["backbone_sha256"]:
        raise ValueError("Mã SHA-256 của MobileNetV2 không khớp với model.json.")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    return ort.InferenceSession(backbone, options, providers=["CPUExecutionProvider"])


CATEGORIES = _catalogue()
_SESSION = _load_session()
_LABELS = _MODEL["main"] + _MODEL["angles"]
_WEIGHTS = np.array([head["w"] for head in _MODEL["heads"]])
_BIAS = np.array([head["b"] for head in _MODEL["heads"]])
_BACKGROUND = (124, 116, 104)
_MASKS = ((0, 0, 0.53, 0.045), (0.52, 0, 1, 0.26), (0, 0.73, 0.58, 1), (0.86, 0.91, 1, 1))


def _prepare(image: Image.Image) -> np.ndarray:
    # Reproduce the training masks on a copy, keeping the original available for OCR.
    sample = ImageOps.exif_transpose(image).convert("RGB")
    sample.thumbnail((768, 768), Image.Resampling.LANCZOS)
    width, height = sample.size
    draw = ImageDraw.Draw(sample)
    for left, top, right, bottom in _MASKS:
        rect = (int(left * width), int(top * height), int(right * width), int(bottom * height))
        draw.rectangle(rect, fill=_BACKGROUND)
    padded = ImageOps.pad(sample, (224, 224), method=Image.Resampling.LANCZOS, color=_BACKGROUND)
    array = np.asarray(padded, dtype=np.float32) / 255
    array -= np.array([0.485, 0.456, 0.406], dtype=np.float32)
    array /= np.array([0.229, 0.224, 0.225], dtype=np.float32)
    return array.transpose(2, 0, 1)[None]


def _scores(image: Image.Image) -> dict[str, float]:
    inputs = {_SESSION.get_inputs()[0].name: _prepare(image)}
    embedding = _SESSION.run([_SESSION.get_outputs()[-1].name], inputs)[0].reshape(-1)
    embedding /= max(np.linalg.norm(embedding), 1e-6)
    logits = _WEIGHTS @ embedding + _BIAS
    scores = 1 / (1 + np.exp(-logits))
    return dict(zip(_LABELS, scores.tolist(), strict=True))


def _prioritize(code: str, scores: dict[str, float]) -> bool:
    gate = GATES.get(code)
    return gate is not None and scores[code] >= gate


def suggest(image: Image.Image) -> dict:
    """Return independent ranking scores and labels for human review."""
    scores = _scores(image)
    categories = [code for code in _MODEL["main"] if scores[code] >= _MODEL["threshold"]]
    angles = [
        code
        for code in _MODEL["angles"]
        if _MODEL["parent"][code] in categories and _prioritize(code, scores)
    ]
    priority = [code for code in categories if _prioritize(code, scores)]
    if priority:
        reason = "V03 ưu tiên xem mục " + ", ".join(priority) + "."
    elif categories:
        reason = "Gợi ý V03 cần đối chiếu với ảnh gốc."
    else:
        reason = "Chưa có hạng mục đạt ngưỡng gợi ý V03. Hãy chọn thủ công."
    return {"categories": categories, "angles": angles, "reason": reason, "scores": scores}
