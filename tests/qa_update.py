"""Exercise the 1.2.1 Update button and restore a backup, using only disposable installations."""

import hashlib
import importlib.util
import io
import json
import os
import platform
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from urllib.error import URLError
from urllib.request import urlopen
from zipfile import ZipFile

from PIL import Image
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "7d6d15d26507bbe651e84b4ed98c664a039cf1f7"  # published v1.2.1
TRIAL = "1.2.2"  # only the disposable copy is versioned
NOTE = "Ghi chú thử nghiệm"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def prepare(channel):
    print(platform.platform(), "1.2.1 -> local test of", git("rev-parse", "HEAD").decode().strip())
    # Read committed files only. Never rebuild release.json or frontend.zip in the checkout.
    git("archive", "--format=zip", "--prefix=old/", "-o", channel / "v1.2.1", BASE)
    with ZipFile(channel / "v1.2.1") as archive:
        manifest = channel / "release.json"
        manifest.write_bytes(archive.read("old/release.json"))
        installer = channel / "manager.py"
        installer.write_bytes(archive.read("old/manager.py"))
    spec = importlib.util.spec_from_file_location("old_manager", installer)
    manager = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(manager)
    manager.MANIFEST = manifest.as_uri()
    manager.ARCHIVES = (channel / "v").as_uri()

    work = channel / "candidate"
    with ZipFile(io.BytesIO(git("archive", "--format=zip", "HEAD"))) as archive:
        archive.extractall(work)
    npm = "npm.cmd" if os.name == "nt" else "npm"
    subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=work, check=True)
    package = work / "package.json"
    config = json.loads(package.read_bytes())
    config["version"] = TRIAL
    package.write_text(json.dumps(config), encoding="utf-8")
    subprocess.run([sys.executable, "build_release.py"], cwd=work, check=True)
    candidate = (work / "release.json").read_bytes()
    release = json.loads(candidate)
    assert release["version"] == TRIAL
    assert len(release["files"]) == 20 and {"inbox.py", "review.py"} <= release["files"].keys()
    with ZipFile(channel / ("v" + TRIAL), "w") as bundle:
        for name in release["files"]:
            bundle.write(work / name, "trial/" + name)
    print(len(release["files"]), "files, candidate manifest SHA-256", hashlib.sha256(candidate).hexdigest())
    return manager, candidate


@contextmanager
def supervised(manager, root, restore_from=None):
    # Only redirect the release feed for each serve process. Keep the installed
    # files untouched and run the original run/start/serve, staging and restart logic.
    children = []
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        manager.PORT = sock.getsockname()[1]
    url = f"http://127.0.0.1:{manager.PORT}"
    bootstrap = (
        "import manager,sys; from pathlib import Path; "
        "manager.MANIFEST,manager.ARCHIVES=sys.argv[2:]; "
        "sys.exit(manager.serve(Path(sys.argv[1])))"
    )

    def launch(args, *, cwd, env):
        assert args[1:3] == ["manager.py", "serve"] and args[3] == root
        child = subprocess.Popen(
            [args[0], "-c", bootstrap, root, manager.MANIFEST, manager.ARCHIVES],
            cwd=cwd,
            env={**env, "ELECARE_PORT": str(manager.PORT), "ELECARE_INBOX": ""},
        )
        children.append(child)
        return child

    manager.webbrowser = SimpleNamespace(open=lambda _: None)
    manager.subprocess = SimpleNamespace(Popen=launch)
    with ThreadPoolExecutor(1) as pool:
        if restore_from:
            # Reuse the 1.2.1 interpreter and code, with a completely separate library.
            args = [manager.python(restore_from), "manager.py", "serve", root]
            task = pool.submit(launch(args, cwd=restore_from, env=os.environ).wait)
        else:
            task = pool.submit(manager.run, root)
        try:
            for _ in range(300):
                if task.done():
                    raise RuntimeError(f"Supervisor stopped: {task.result()}")
                try:
                    with urlopen(url + "/api/update", timeout=1) as response:
                        if json.load(response)["managed"]:
                            break
                except (URLError, TimeoutError):
                    time.sleep(0.25)
            else:
                raise RuntimeError("Timed out starting 1.2.1")
            yield url
        finally:
            for child in children:
                if child.poll() is None:
                    if os.name == "nt":
                        # Windows venv launchers may have a separate interpreter process.
                        subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], check=True)
                    else:
                        child.terminate()
            task.result(timeout=30)


def seed(api):
    station = api.post("/api/stations", data={"name": "B.HCM00001"}).json()["id"]
    stream = io.BytesIO()
    image = Image.new("RGB", (640, 480), "teal")
    exif = Image.Exif()
    exif[36867] = "2026:12:01 09:30:00"
    image.save(stream, "JPEG", exif=exif)
    photo = api.post(
        f"/api/stations/{station}/upload",
        multipart={"file": {"name": "qa.jpg", "mimeType": "image/jpeg", "buffer": stream.getvalue()}},
    ).json()["photo"]
    key = photo["id"]
    angle = "08C" if photo["angles"] != ["08C"] else "07A"
    photo = api.post(
        f"/api/photos/{key}/labels",
        data={"version": photo["version"], "categories": [angle[:2]], "angles": [angle], "approved": True},
    ).json()
    api.post("/api/notes", data={"version": photo["version"], "photo": key, "station": station, "text": NOTE})
    return station, key, angle, stream.getvalue()


def check(api, sample, upgraded=False):
    station, key, angle, original = sample
    data = api.get("/api/library?station=" + station).json()
    assert data["station"]["id"] == station
    (photo,) = data["photos"]
    assert photo["id"] == key and photo["approved"] and photo["text"] == NOTE
    assert photo["categories"] == [angle[:2]] and photo["angles"] == [angle]
    assert [(n["photo"], n["text"]) for n in data["notes"]] == [(key, NOTE)]
    assert api.get(f"/api/photos/{key}/original?download=true").body() == original
    if upgraded:
        assert data["trainingCount"] == 0 and data["quarantined"] == 1
    else:
        assert data["trainingCount"] == 1


def exercise(pw, manager, root, candidate):
    manager.install(root)
    previous = manager.selected(root)
    (root.parent / "release.json").write_bytes(candidate)
    with supervised(manager, root) as url:
        api = pw.request.new_context(base_url=url, fail_on_status_code=True)
        old = api.get("/api/update").json()
        assert old["version"] == "1.2.1"
        sample = seed(api)
        check(api, sample)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 1360, "height": 900})
        page.goto(url)
        with page.expect_response(
            lambda r: r.url == url + "/api/update" and r.request.method == "POST"
        ) as event:
            page.get_by_role("button", name="Cập nhật v" + TRIAL, exact=True).click()
        assert event.value.ok and event.value.json()["status"] == "installing"
        print("Clicked Update in Chromium", browser.version, flush=True)
        page.wait_for_selector(".desk, .version-panel [role=alert]", timeout=1_500_000)
        expect(page.locator(".version-panel")).to_contain_text("Elecare v" + TRIAL)
        info = api.get("/api/update").json()
        assert info["version"] == TRIAL and info["boot"] != old["boot"]
        current = manager.selected(root)
        assert current != previous
        for name, expected in json.loads(candidate)["files"].items():
            assert hashlib.sha256((current / name).read_bytes()).hexdigest() == expected, name
        check(api, sample, upgraded=True)
        api.post(
            "/api/dossiers/" + sample[0],
            data={"code": "B.HCM00001", "kind": "BSS", "first": "2026-12", "last": "2027-01", "visit": 1},
        )
        profile = api.get("/api/library?station=" + sample[0]).json()["profile"]
        assert profile["code"] == "B.HCM00001" and profile["visit"] == 1
        check(api, sample, upgraded=True)
        print("PASS: restart, installed hashes, mapped profile, original, labels, note, quarantine")
        browser.close()
        api.dispose()

    (backup,) = (root / ".elecare/backups").glob("*.db")
    (before,) = (root / "data/backups").glob("*.before-workspace.db")
    for db in (backup, before, root / "data/elecare.db"):
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
            assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    restored = root.parent / "restored"
    (restored / "data").mkdir(parents=True)
    shutil.copyfile(backup, restored / "data/elecare.db")
    with supervised(manager, restored, restore_from=previous) as url:
        api = pw.request.new_context(base_url=url, fail_on_status_code=True)
        assert api.get("/api/update").json()["version"] == "1.2.1"
        check(api, sample)
        api.dispose()
    with closing(sqlite3.connect(restored / "data/elecare.db")) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    print("PASS: both backups, independent restore and reopen with 1.2.1")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable QA assertions.")
    with TemporaryDirectory(prefix="ecqa-") as folder, sync_playwright() as playwright:
        channel = Path(folder).resolve()
        supervisor, manifest = prepare(channel)
        exercise(playwright, supervisor, channel / "Thử nghiệm", manifest)
