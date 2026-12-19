# Nghiệm thu trước khi phát hành kho hồ sơ

Đợt QA độc lập trên [bản đầu của PR #14](https://github.com/phamthaiquang/elecare/commit/1f51d47dad656dbc14cccbd8e6bb5dcb712d9935) phát hiện thao tác duyệt ảnh cho báo cáo đồng thời tạo mẫu học. Gói cập nhật công khai vẫn ở 1.2.1.

[Bản sửa trong PR #14](https://github.com/phamthaiquang/elecare/commit/95f9050adbc2601f13796fc013b70462d23976d0) đã tách hai thao tác. Kiểm thử lại trên Linux với dữ liệu giả đạt 40/40 kiểm thử Python, hai kịch bản Chromium và gói thử 20 tệp. Xem [báo cáo, cách chạy lại và hướng dẫn khôi phục](workspace.md).

## 1. Duyệt hồ sơ và huấn luyện

- [x] Mở **Chuẩn bị gửi**, gán hạng mục và góc, bấm **Duyệt nhãn**. Ảnh được tính vào hồ sơ đã duyệt, số mẫu học vẫn là 0.
- [x] Dùng menu thư mục **Thêm mẫu huấn luyện** và mở chính ảnh đó. Chọn hạng mục 08 và góc 08C rồi xác nhận. Số mẫu tăng lên 1. Xác nhận lặp không tạo bản trùng.
- [x] Lưu nháp và duyệt lại với góc khác vẫn giữ mẫu cũ. Chỉ **Xác nhận thay mẫu** mới thay các nhãn dùng cho gợi ý. Từ chối nhãn chưa duyệt và yêu cầu gửi từ phiên bản ảnh cũ.
- [x] **Gỡ mẫu khỏi AI** giữ duyệt hồ sơ. **Bỏ duyệt** ảnh loại cả mẫu khỏi nguồn gợi ý. Nâng cấp và hoàn tác lô cũ không kích hoạt lại mẫu thiếu xác nhận huấn luyện.

## 2. Sao lưu, Drive và gói cập nhật

- [x] Đặt SQLite ngoài thư mục nhận. Đã thử nâng cấp từ 1.2.1, so khớp ảnh gốc, nhãn và ID, khôi phục vào thư mục riêng rồi mở lại bằng 1.2.1. Đã thử nâng cấp thư viện từ bản đầu của PR #14.
- [x] Đã chạy hai lần khởi động với thư mục cục bộ có 48 ảnh và 2 PDF hai trang. Đã đối chiếu nội dung nguồn và bản lưu trong SQLite. Công cụ phát hiện được cả lỗi nguồn lẫn lỗi bản lưu trong hai ca thử sai dữ liệu.
- [x] Trong bản sao thử riêng, bộ giải nén 1.2.1 đã kiểm tra và giải nén 20 tệp, gồm `review.py` và `inbox.py`. Đã đối chiếu ZIP với bản build và chạy `manager.py verify` trên thư mục giải nén.
- [x] **Chuẩn bị gửi** chỉ xem trước. Không tải tệp lên VOMS và không Hoàn công.
- [ ] Trên Windows, dùng [quy trình thử Drive Stream](workspace.md#cần-nghiệm-thu-trên-windows-với-drive-stream) và thư viện riêng. Kiểm tra hộp chọn, thêm tệp khi tắt máy, mất mạng lúc tải, nối lại, quét định kỳ, xem PDF và đối chiếu nguồn. Thử khôi phục trên máy Windows.
- [ ] Khi nghiệm thu Windows và Drive đạt, tăng phiên bản, tạo lại `frontend.zip` và `release.json`, kiểm tra đủ module và chạy `manager.py verify`. Thử cập nhật từ 1.2.1 trên thư viện Windows thử trước khi mở kênh cập nhật.

Chưa tăng phiên bản, tạo tag hay thay đổi kênh phát hành. Chỉ thực hiện phát hành khi có yêu cầu.
