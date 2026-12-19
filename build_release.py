"""Build the Windows frontend bundle and the integrity manifest for a release tag."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent


def add(bundle, name, source):
    info = ZipInfo(name)
    info.compress_type = ZIP_DEFLATED
    bundle.writestr(info, source.read_bytes())


def build():
    npm = "npm.cmd" if sys.platform == "win32" else "npm"
    subprocess.run([npm, "run", "build"], cwd=ROOT, check=True)
    with ZipFile(ROOT / "frontend.zip", "w") as bundle:
        for file in sorted((ROOT / "dist").rglob("*")):
            if file.is_file():
                add(bundle, file.relative_to(ROOT).as_posix(), file)
        for lib in (
            "react",
            "react-dom",
            "scheduler",
            "@fontsource-variable/inter",
            "lucide-react",
            "@zip.js/zip.js",
        ):
            add(bundle, "licenses/" + lib.replace("/", "-") + ".txt", ROOT / "node_modules" / lib / "LICENSE")

    files = [
        "app.py",
        "review.py",
        "inbox.py",
        "manager.py",
        "updates.py",
        "classify.py",
        "vision.py",
        "export.py",
        "prepare.py",
        "requirements.txt",
        "package.json",
        "frontend.zip",
        "assets/demo.png",
        ".tessdata/eng.traineddata",
        ".tessdata/vie.traineddata",
        ".tessdata/LICENSE",
        "v03/danh-muc.csv",
        "v03/model.json",
        "v03/nguong.json",
        "v03/mobilenetv2-embeddings.onnx",
    ]
    manifest = {
        "version": json.loads((ROOT / "package.json").read_text("utf-8"))["version"],
        "files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files},
    }
    (ROOT / "release.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
