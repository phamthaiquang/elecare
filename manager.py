"""Install and supervise Elecare. The bootstrap path uses only Python's standard library."""

import hashlib
import http.client
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import webbrowser
from contextlib import closing, contextmanager
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen
from uuid import uuid4
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
REPO = "phamthaiquang/elecare"
MANIFEST = f"https://raw.githubusercontent.com/{REPO}/main/release.json"
ARCHIVES = f"https://codeload.github.com/{REPO}/zip/refs/tags/v"
PORT = int(os.getenv("ELECARE_PORT", "3000"))
RESTART = 42


def version_key(version):
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", version):
        raise ValueError("Phiên bản Elecare không hợp lệ.")
    return tuple(map(int, version.split(".")))


def latest_release():
    req = Request(MANIFEST, headers={"Cache-Control": "no-cache", "User-Agent": "Elecare"})
    with urlopen(req, timeout=12) as response:
        release = json.loads(response.read(128 * 1024))
    version_key(release["version"])
    files = release["files"]
    if not {"app.py", "manager.py", "package.json", "frontend.zip", "requirements.txt"} <= files.keys():
        raise ValueError("Thiếu tệp trong bản phát hành.")
    for name, digest in files.items():
        if not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", name) or ".." in name:
            raise ValueError("Đường dẫn trong bản phát hành không hợp lệ.")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Mã kiểm tra không hợp lệ.")
    return release


def unpack(release, target):
    version = release["version"]
    with tempfile.TemporaryFile() as archive:
        with urlopen(ARCHIVES + version, timeout=90) as response:
            shutil.copyfileobj(response, archive)
        with ZipFile(archive) as bundle:
            prefix = bundle.namelist()[0].split("/")[0] + "/"
            for name, digest in release["files"].items():
                content = bundle.read(prefix + name)
                if hashlib.sha256(content).hexdigest() != digest:
                    raise ValueError(f"Sai mã SHA-256 của {name}.")
                file = target / name
                file.parent.mkdir(exist_ok=True, parents=True)
                file.write_bytes(content)
    if json.loads((target / "package.json").read_bytes())["version"] != version:
        raise ValueError("Phiên bản gói tải về không khớp.")
    with ZipFile(target / "frontend.zip") as web:
        for member in web.namelist():
            path = PurePosixPath(member)
            if (
                not member.startswith(("dist/", "licenses/"))
                or ".." in path.parts
                or "\\" in member
                or ":" in member
            ):
                raise ValueError("Đường dẫn giao diện không hợp lệ.")
            web.extract(member, target)


def python(folder):
    return folder / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def stage(root, release, progress=print):
    """Use the final path from the outset: venv launchers embed absolute paths."""
    target = root / ".elecare" / "versions" / (release["version"] + "-" + uuid4().hex[:10])
    target.mkdir(parents=True)
    try:
        progress("Đang tải và xác minh gói Elecare…")
        unpack(release, target)
        progress("Đang chuẩn bị Python và các thư viện…")
        subprocess.run([sys.executable, "-m", "venv", str(target / ".venv")], check=True)
        subprocess.run(
            [
                python(target),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--only-binary=:all:",
                "--no-input",
                "-r",
                "requirements.txt",
            ],
            cwd=target,
            check=True,
            timeout=1200,
        )
        progress("Đang kiểm tra nhận dạng ảnh, OCR và giao diện…")
        subprocess.run([python(target), "manager.py", "verify"], cwd=target, check=True, timeout=240)
        return target
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise


def verify():
    from prepare import prepare

    prepare()
    with tempfile.TemporaryDirectory() as sandbox:
        os.environ["ELECARE_DATA"] = sandbox
        from app import CATEGORIES, initialize
        from vision import pytesseract

        initialize()
        if len(CATEGORIES) != 14 or not (HERE / "dist/index.html").is_file():
            raise RuntimeError("Thiếu danh mục hoặc giao diện.")
        if not {"vie", "eng"} <= set(pytesseract.get_languages()):
            raise RuntimeError("Thiếu dữ liệu Tesseract.")


def write_text(path, text):
    temporary = path.with_name(path.name + "." + uuid4().hex)
    try:
        temporary.write_text(text, encoding="utf-8", newline="")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def selected(root, file="active.txt"):
    marker = root / ".elecare" / file
    if not marker.exists() and file == "active.txt":
        return root
    key = marker.read_text("utf-8").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+-[a-f0-9]{10}", key):
        raise ValueError("Không xác định được thư mục phiên bản.")
    return root / ".elecare" / "versions" / key


@contextmanager
def locked(root):
    control = root / ".elecare"
    control.mkdir(parents=True, exist_ok=True)
    with (control / "run.lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt

                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Elecare đang chạy trong thư mục này.") from exc
        yield control


def backup(root):
    db = root / "data" / "elecare.db"
    if not db.is_file():
        return None
    path = root / ".elecare" / "backups" / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:6] + ".db")
    path.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(db)) as source, closing(sqlite3.connect(path)) as dest:
        source.backup(dest)
    return path


LAUNCHER = r"""@echo off
setlocal DisableDelayedExpansion
set /p "ELECARE_BUILD="<"%~dp0.elecare\active.txt"
set "ELECARE_DIR=%~dp0.elecare\versions\%ELECARE_BUILD%"
"%ELECARE_DIR%\.venv\Scripts\python.exe" "%ELECARE_DIR%\manager.py" run "%~dp0."
if errorlevel 1 pause
"""


def install(root):
    with locked(root) as control:
        launcher = root / "Elecare.cmd"
        if launcher.exists() and not (control / "active.txt").exists():
            raise RuntimeError("Đã có Elecare.cmd khác trong thư mục đích.")
        release = latest_release()
        tesseract = os.getenv("ELECARE_TESSERACT") or shutil.which("tesseract")
        if not tesseract:
            raise RuntimeError("Thiếu Tesseract OCR 5.")
        previous = selected(root)
        package = previous / "package.json"
        if package.is_file() and version_key(json.loads(package.read_bytes())["version"]) > version_key(
            release["version"]
        ):
            raise RuntimeError("Phiên bản đã cài mới hơn bản phát hành.")
        target = stage(root, release)
        backup(root)
        write_text(control / "tesseract.txt", tesseract)
        write_text(launcher, LAUNCHER.replace("\n", "\r\n"))
        write_text(control / "active.txt", target.name)
        print("Đã cài Elecare", release["version"])


def serve(root):
    """Run one app version. Uvicorn drains requests before the supervisor swaps versions."""
    os.environ["ELECARE_DATA"] = str(root / "data")
    import uvicorn

    from app import app
    from updates import updater

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, proxy_headers=False))

    def restart(target):
        write_text(root / ".elecare" / "pending.txt", target.name)
        server.should_exit = True

    updater.configure(root, restart)
    server.run()
    if updater.restarting and server.started:
        return RESTART
    return 0 if server.started else 1


def start(root):
    folder = selected(root)
    boot = uuid4().hex
    child = subprocess.Popen(
        [python(folder), "manager.py", "serve", root], cwd=folder, env={**os.environ, "ELECARE_BOOT_ID": boot}
    )
    try:
        for _ in range(300):
            if child.poll() is not None:
                return None
            conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=1)
            try:
                conn.request("GET", "/api/update")
                status = json.loads(conn.getresponse().read())
                if status.get("boot") == boot:
                    return child
            except (OSError, ValueError, http.client.HTTPException):
                pass
            finally:
                conn.close()
            time.sleep(0.2)
    except BaseException:
        child.terminate()
        child.wait()
        raise
    child.terminate()
    child.wait()
    return None


def run(root):
    with locked(root) as control:
        ocr = control / "tesseract.txt"
        if ocr.is_file():
            os.environ["ELECARE_TESSERACT"] = ocr.read_text("utf-8")
        child = start(root)
        if not child:
            raise RuntimeError(f"Không khởi động được Elecare. Kiểm tra cổng {PORT}.")
        if os.name == "nt":
            webbrowser.open(f"http://127.0.0.1:{PORT}/")
        while child.wait() == RESTART:
            previous = selected(root)
            snapshot = None
            try:
                target = selected(root, "pending.txt")
                snapshot = backup(root)
                write_text(control / "active.txt", target.name)
                child = start(root)
                if child:
                    continue
                if snapshot:
                    with (
                        closing(sqlite3.connect(snapshot)) as src,
                        closing(sqlite3.connect(root / "data/elecare.db")) as dest,
                    ):
                        src.backup(dest)
            except (OSError, sqlite3.Error, ValueError) as error:
                print(error, file=sys.stderr)
            if previous == root:
                (control / "active.txt").unlink(missing_ok=True)
            else:
                write_text(control / "active.txt", previous.name)
            os.environ["ELECARE_RECOVERED"] = "1"
            child = start(root)
            os.environ.pop("ELECARE_RECOVERED", None)
            if not child:
                raise RuntimeError("Hãy mở lại Elecare.")
        return child.returncode


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    command = sys.argv[1]
    location = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE
    try:
        sys.exit(
            {"install": install, "run": run, "serve": serve, "verify": lambda _: verify()}[command](location)
        )
    except KeyboardInterrupt:
        pass
