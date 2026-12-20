"""Optional browser acceptance with a disposable inbox. Run after npm run build."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from qa_browser import button, demo
from qa_drive import fixture


def capture(page, name):
    if os.getenv("QA_SCREENSHOTS"):
        page.screenshot(path=str(Path(os.environ["QA_SCREENSHOTS"]) / (name + ".jpg")), quality=65)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), name


def exercise(page, url, root):
    errors = []
    external = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda r: external.append(r.url) if r.url.startswith("http") and not r.url.startswith(url) else None,
    )
    page.set_default_timeout(12000)
    page.goto(url)
    nav = page.locator(".work-modes")
    expect(nav).not_to_contain_text("Phân loại")
    button(page, "Tạo hồ sơ").click()
    sheet = page.locator(".desk-sheet")
    sheet.get_by_label("Mã trạm đầy đủ").fill("b.hcm00001")
    sheet.get_by_label("Từ tháng").fill("2026-12")
    sheet.get_by_label("Đến tháng").fill("2027-01")
    sheet.get_by_label("Số tủ đã xác nhận").fill("3")
    sheet.get_by_label("Mã phiếu đã xác nhận").fill("TEST-1")
    button(sheet, "Xem trước").click()
    expect(sheet).to_contain_text("12/2026 – 01/2027")
    button(sheet, "Xác nhận và lưu").click()
    expect(page.locator(".case-panel")).to_contain_text("Phiếu TEST-1")
    station = page.evaluate("localStorage.getItem('elecare.station')")

    def library():
        return page.request.get(url + "api/library?station=" + station).json()

    for first, last, visit in (("2026-12", "2027-01", 2), ("2027-02", "2027-03", 1)):
        result = page.request.post(
            url + "api/dossiers/new",
            data={"code": "B.HCM00001", "kind": "BSS", "first": first, "last": last, "visit": visit},
        )
        assert result.ok
    source = fixture(root)
    button(nav, "Drive").click()
    button(page, "Quét lại").click()
    expect(page.locator(".inbox-group summary").first).to_contain_text("50 đã nhập", timeout=90000)
    capture(page, "inbox")
    print("48 photos and both PDFs imported", flush=True)
    page.reload()
    desk = page.locator(".desk")
    desk.get_by_label("Tìm hồ sơ").fill("B.HCM00001")
    expect(desk.locator(".desk-row")).to_have_count(3)
    desk.get_by_label("Lọc kỳ").select_option("2026-12 / 2027-01")
    expect(desk.locator(".desk-row")).to_have_count(2)
    capture(page, "period")
    page.set_viewport_size({"width": 360, "height": 800})
    capture(page, "narrow")
    caption = "B.HCM00001 · 12/2026 – 01/2027 · Lần 1"
    button(desk, "Mở " + caption).click()
    expect(page.locator(".card")).to_have_count(48)
    panel = page.locator(".case-panel")
    capture(page, "narrow-case")
    for k in ("BBBD", "BBKK"):
        panel.locator(".case-docs button").filter(has_text=k + ".pdf").click()
        expect(sheet).to_contain_text("2 trang")
        url_pdf = sheet.locator("iframe").get_attribute("src")
        assert page.request.get(url + url_pdf[1:]).body() == (source / (k + ".pdf")).read_bytes()
        button(sheet, "Duyệt biên bản").click()
        expect(panel).to_contain_text(k + " · Đã duyệt")
    panel.locator(".desk-check summary").click()
    panel.locator(".desk-units button").filter(has_text="Tủ 3").click()
    for angle, value, label in (("08C", "required", "Thiếu ảnh"), ("08D", "absent", "Không có tại trạm")):
        control = panel.get_by_label("Thiết bị 3/" + angle)
        control.select_option(value)
        expect(panel.locator(".check-row").filter(has_text=angle).locator("small")).to_contain_text(label)
    capture(page, "narrow-checklist")
    panel.locator(".desk-check summary").click()
    button(panel, "Chuẩn bị gửi").click()
    expect(panel.locator(".desk-notice")).to_contain_text("Tủ 3 · 08C")
    expect(panel.locator(".desk-notice")).not_to_contain_text("Tủ 3 · 08D")
    expect(panel).to_contain_text("2 PDF đã duyệt")
    print("correctly detected missing 08C only on cabinet 3", flush=True)
    capture(page, "narrow-preview")
    page.set_viewport_size({"width": 1340, "height": 900})
    capture(page, "case")
    button(nav, "Hồ sơ").click()

    def select_two():
        for name in ("photo00.png", "photo01.png"):
            page.get_by_role("checkbox", name="Chọn " + name, exact=True).check()

    bar = page.locator(".selection-bar")
    select_two()
    button(bar, "Đổi hạng mục").click()
    sheet.get_by_label("Hạng mục đích").select_option("08")
    sheet.get_by_label("Góc chụp").select_option("08C")
    sheet.get_by_role("combobox", name="Tủ", exact=True).select_option("3")
    button(sheet, "Lưu nháp 2 ảnh").click()
    button(page, "Hoàn tác lô đổi hạng mục").click()
    expect(page.locator(".undo")).to_have_count(0)
    assert not library()["photos"][0]["categories"]
    button(panel, "Chuẩn bị gửi").click()
    expect(page.locator("main")).to_contain_text("Ảnh chờ duyệt và chưa có góc", timeout=120000)
    button(page, "Mở photo00.png").click()
    editor = page.locator(".editor")
    editor.get_by_label("Tủ của ảnh").select_option("3")
    if not editor.locator(".editor-category").filter(has_text="08 ·").count():
        editor.get_by_label("Thêm hạng mục").select_option("08")
    editor.locator("label").filter(has_text="08C ·").locator("input").check()
    button(editor, "Lưu nháp").click()
    expect(editor).to_contain_text("Đã lưu nháp")
    assert library()["trainingCount"] == 0
    editor.locator("button.primary").filter(has_text="Duyệt nhãn").click()
    expect(editor).to_contain_text("Đã duyệt nhãn cho hồ sơ")
    expect(editor.locator(".training-panel")).to_have_count(0)
    info = library()
    assert info["photos"][0]["approved"] and info["trainingCount"] == 0
    button(editor, "Đóng trình chỉnh sửa").click()
    expect(panel.locator(".desk-notice")).to_contain_text("1 ảnh và 2 PDF đã duyệt")
    expect(panel.locator(".desk-notice")).not_to_contain_text("Tủ 3 · 08C")
    button(nav, "Kho hồ sơ").click()
    button(desk, "Menu " + caption).press("Enter")
    button(sheet, "Thêm mẫu huấn luyện").click()
    expect(page.locator("main")).to_contain_text("Mở từng ảnh đã duyệt", timeout=120000)
    assert library()["trainingCount"] == 0
    button(page, "Mở photo00.png").click()
    training = editor.locator(".training-panel")
    confirm = button(training, "Xác nhận mẫu huấn luyện")
    expect(confirm).to_be_disabled()
    training.locator("label").filter(has_text="08 ·").locator("input").check()
    training.locator("label").filter(has_text="08C ·").locator("input").check()
    page.set_viewport_size({"width": 360, "height": 800})
    confirm.scroll_into_view_if_needed()
    capture(page, "training")
    assert editor.evaluate("el=>el.scrollWidth<=el.clientWidth")
    confirm.click()
    expect(button(training, "Đã xác nhận mẫu")).to_be_disabled()
    assert library()["trainingCount"] == 1
    assert library()["photos"][0]["trainingLabels"] == {"categories": ["08"], "angles": ["08C"]}
    button(training, "Gỡ mẫu khỏi AI").click()
    expect(editor).to_contain_text("Đã gỡ mẫu")
    info = library()
    assert info["trainingCount"] == 0 and info["photos"][0]["approved"]
    page.set_viewport_size({"width": 1340, "height": 900})
    training.locator("label").filter(has_text="08 ·").locator("input").check()
    confirm.click()
    expect(button(training, "Đã xác nhận mẫu")).to_be_disabled()
    assert library()["trainingCount"] == 1
    button(editor, "Bỏ duyệt").click()
    expect(editor).to_contain_text("Đã bỏ duyệt")
    assert library()["trainingCount"] == 0
    button(editor, "Đóng trình chỉnh sửa").click()
    print("batch undo and training lifecycle passed", flush=True)
    button(nav, "Note").click()
    select_two()
    button(bar, "Ghi chú").click()
    batch = page.locator("dialog.batch")
    batch.get_by_label("Nội dung bổ sung").fill("Đã kiểm tra")
    batch.get_by_label("Tên mẫu").fill("Thử nghiệm")
    button(batch, "Lưu mẫu Note").click()
    expect(batch.get_by_label("Tên mẫu")).to_have_value("")
    button(batch, "Xem trước").click()
    button(batch, "Áp dụng trên 2 ảnh").click()
    expect(page.locator(".undo")).to_be_visible()
    page.locator(".note-views button").filter(has_text="Ảnh có note").click()
    expect(page.locator(".card")).to_have_count(2)
    button(page, "Hoàn tác lô ghi chú").click()
    expect(page.locator(".card")).to_have_count(0)
    page.evaluate("""async () => {
      const canvas=document.createElement('canvas')
      const blob=await new Promise(resolve=>canvas.toBlob(resolve))
      const dt=new DataTransfer()
      dt.items.add(new File([blob],'paste.png',{type:'image/png'}))
      document.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt}))
    }""")
    dialog = page.locator("dialog[open]")
    expect(dialog.locator(".paste-preview")).to_be_visible()
    expect(button(dialog, "Nhập vào hồ sơ")).to_be_disabled()
    assert len(library()["photos"]) == 48
    dialog.get_by_label("Hồ sơ đích").select_option(station)
    button(dialog, "Nhập vào hồ sơ").click()
    button(page, "Mở paste.png").click()
    expect(page.locator(".editor-tabs [aria-pressed=true]")).to_contain_text("Note")
    assert len(library()["photos"]) == 49
    button(editor, "Đóng trình chỉnh sửa").click()
    created = page.request.post(url + "api/stations", data={"name": "B.HCM00002_2026-12_2027-01_L2"})
    assert created.ok
    legacy = created.json()["id"]
    page.reload()
    desk.get_by_label("Lọc kỳ").select_option("legacy")
    button(desk, "Gán kỳ").click()
    button(sheet, "Xem trước").click()
    expect(sheet).to_contain_text("B.HCM00002")
    assert page.request.get(url + "api/library?station=" + legacy).json()["profile"] is None
    button(sheet, "Xác nhận và lưu").click()
    expect(panel).to_contain_text("B.HCM00002 · 12/2026 – 01/2027 · Lần 2")
    assert page.evaluate("localStorage.getItem('elecare.station')") == legacy
    button(nav, "Kho hồ sơ").click()
    desk.locator("article").filter(has_text="B.HCM00002").click(button="right")
    expect(button(sheet, "Thêm mẫu huấn luyện")).to_be_visible()
    button(sheet, "Đóng").click()
    print("old album preview and context menu passed", flush=True)
    # Hold the user's navigation across the first Drive polling interval.
    page.clock.install()
    page.reload()
    target = url + "api/library?station=" + station
    held = []
    page.route(target, lambda route: held.append(route))
    with page.expect_request(target):
        button(desk, "Mở " + caption).click()
    with page.expect_response("**/api/inbox?summary=true") as poll:
        page.clock.fast_forward(6000)
    state = poll.value.json()
    assert state["folder"] and state["scanned"] and not state["busy"]
    held[0].continue_()
    expect(panel).to_contain_text("Phiếu TEST-1")
    assert page.evaluate("localStorage.getItem('elecare.station')") == station
    print("opening a dossier survives the Drive refresh", flush=True)
    assert not errors, errors
    assert not external, external
    print("annotation, undo and clipboard passed without external browser requests", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as incoming, demo(Path(incoming).resolve()) as address, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 1340, "height": 900})
        try:
            exercise(page, address, Path(incoming))
        except Exception:
            if os.getenv("QA_SCREENSHOTS"):
                page.screenshot(path=str(Path(os.environ["QA_SCREENSHOTS"]) / "error.jpg"))
            raise
        finally:
            browser.close()
