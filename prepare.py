"""Prepare the two language packs used by Elecare's local Tesseract process."""

import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

DEST = Path(__file__).resolve().parent / ".tessdata"
SOURCE = (
    "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/87416418657359cb625c412a48b6e1d6d41c29bd/"
)
HASHES = {
    "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
    "vie": "79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1",
}


def prepare():
    DEST.mkdir(exist_ok=True)
    for language, digest in HASHES.items():
        target = DEST / f"{language}.traineddata"
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
            continue
        with urlopen(SOURCE + target.name, timeout=45) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Sai mã SHA-256 của {target.name}.")
        with NamedTemporaryFile(dir=DEST, delete=False) as temporary:
            temporary.write(data)
        Path(temporary.name).replace(target)


if __name__ == "__main__":
    prepare()
