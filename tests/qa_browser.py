"""Optional Playwright regressions on the built frontend and a disposable demo library."""

import os
import re
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def demo(inbox=""):
    python = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/"
    with TemporaryDirectory() as folder:
        server = subprocess.Popen(
            [
                python if python.exists() else sys.executable, "-m", "uvicorn", "app:app",
                "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning",
            ],
            cwd=ROOT,
            env={**os.environ, "ELECARE_DATA": folder, "ELECARE_INBOX": str(inbox)},
        )
        try:
            deadline = time.monotonic() + 45
            while server.poll() is None and time.monotonic() < deadline:
                try:
                    with urlopen(url, timeout=2):
                        break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Build the frontend and check the app environment.")
            yield url
        finally:
            server.terminate()
            server.wait(timeout=15)


def button(root, name):
    return root.get_by_role("button", name=name, exact=True)


def open_notes(page, url):
    page.add_init_script("localStorage.setItem('elecare.station', 'demo')")
    page.goto(url)
    button(page.locator(".work-modes"), "Note").click()


def change_crop(browser, url):
    page = browser.new_page(viewport={"width": 1400, "height": 920})
    open_notes(page, url)
    button(page, "Mở IMG_4028.jpg").click()
    editor = page.locator("dialog.editor")
    text = editor.get_by_label("Nội dung note", exact=True)
    saved = text.input_value()
    assert saved
    button(editor, "Bỏ vùng chọn").click()
    save = button(editor, "Lưu vào kho note")
    expect(save).to_be_disabled()
    text.fill("Nhập tay")
    prompts = []

    def cancel(dialog):
        prompts.append(dialog.message)
        dialog.dismiss()

    page.on("dialog", cancel)
    save.click()
    assert "nhập tay" in prompts[-1]
    button(editor, "Lấy note tự động").click()
    assert "chưa lưu" in prompts[-1]
    expect(text).to_have_value("Nhập tay")

    # Deliver the first request only after the user has drawn a different crop.
    page.remove_listener("dialog", cancel)
    page.on("dialog", lambda dialog: dialog.accept())
    pending = []
    page.route("**/ocr", lambda route: pending.append(route))
    with page.expect_request("**/ocr"):
        button(editor, "Lấy note tự động").click()
    image = editor.locator(".editor-image")
    image.locator("img").evaluate("img => img.decode()")
    rect = image.bounding_box()
    page.mouse.move(rect["x"] + 8, rect["y"] + 8)
    page.mouse.down()
    page.mouse.move(rect["x"] + 140, rect["y"] + 45, steps=5)
    page.mouse.up()
    expect(editor.locator(".editor-frame")).to_be_visible()
    pending[0].fulfill(json={"text": saved, "confidence": 1, "box": [0.1, 0.1, 0.5, 0.5]})
    expect(editor).to_contain_text("vùng chọn đã thay đổi")
    expect(text).to_have_value("Nhập tay")
    expect(save).to_be_disabled()
    page.close()


def check_mobile(browser, url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height}, is_mobile=True, has_touch=True)
    open_notes(page, url)
    page.locator(".note-views button").filter(has_text="Ảnh không có note").tap()
    for name in ("IMG_4030.jpg", "IMG_4032.jpg"):
        page.get_by_role("checkbox", name="Chọn " + name, exact=True).tap()
    bar = page.locator(".selection-bar")
    expect(bar.locator("strong")).to_have_text("2 ảnh")
    assert bar.locator("button").evaluate_all(
        "buttons => buttons.every(b => b.offsetWidth >= 44 && b.offsetHeight >= 44)"
    )
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("window.scrollTo({top: document.body.scrollHeight, behavior: 'instant'})")
    last = page.locator(".card").last.bounding_box()
    assert last["y"] + last["height"] <= bar.bounding_box()["y"] + 1
    expect(button(bar, "Xóa ảnh đã chọn")).to_have_count(0)
    dialog = page.locator("dialog[open]")
    button(bar, "Thao tác khác").tap()
    button(dialog, "Xóa ảnh đã chọn").tap()
    expect(dialog).to_contain_text("Xóa 2 ảnh?")
    button(dialog, "Hủy").tap()
    button(bar, "Ghi chú").tap()
    dialog.get_by_label("Nội dung bổ sung").fill("Đã kiểm tra")
    for action in ("Xem trước", "Ảnh sau"):
        button(dialog, action).tap()
        image = dialog.locator(".editor-image img")
        expect(image).to_have_attribute("src", re.compile("^blob:"), timeout=20000)
        image.evaluate("img => img.decode()")
        label = dialog.locator(".batch-label").bounding_box()
        assert label["y"] + label["height"] <= image.bounding_box()["y"] + 1
        assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
    page.close()


if __name__ == "__main__":
    with demo() as address, sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
        change_crop(chromium, address)
        for dimensions in [(320, 690), (360, 800), (414, 896), (896, 414)]:
            check_mobile(chromium, address, *dimensions)
        print("OK - crop changes and four touch viewports in Chromium", chromium.version)
        chromium.close()
