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

## Bàn giao Codex: hai ca Windows phải báo riêng

1. **Drive Stream, chạy bản ứng viên từ mã nguồn.** Dùng nền PR #14 ([`95f9050`](https://github.com/phamthaiquang/elecare/commit/95f9050adbc2601f13796fc013b70462d23976d0) là mốc Linux đã kiểm; nếu nhánh có commit mới, ghi rõ commit thực tế). Dùng thư viện và thư mục Drive thử, tạo bộ mẫu bằng `tests/qa_drive.py create` rồi dùng `check` sau khi dừng app để so từng tệp. Dàn tình huống tắt máy, có tệp mới, mở lại, mất mạng và nối lại theo hướng dẫn. Thử riêng một ảnh HEIC có EXIF với hồ sơ thử khác, không thêm vào bộ 50 tệp cố định: xem trước phải mở được và tải ảnh gốc phải giữ đúng nội dung/EXIF. Không cần chuyển ảnh gốc sang JPEG.
2. **Cập nhật và quay lại bản cũ.** Cài 1.2.1 trong môi trường Windows thử, dùng thư viện sao chép riêng rồi thử cơ chế cập nhật với đúng manifest và gói ứng viên qua một đường kiểm thử cục bộ hoặc kênh riêng. Sau nâng cấp, kiểm tra hồ sơ và ảnh gốc; khôi phục bản sao trước nâng cấp vào thư mục độc lập rồi mở lại bằng bản cũ. Nút **Cập nhật** mặc định đọc bản công khai theo manifest và tag; không thể dùng nó để thử ứng viên chưa phát hành. Nếu chỉ cài/chạy thủ công, ghi **đã thử di chuyển dữ liệu thủ công, chưa thử nút Cập nhật**. Nếu không có máy Windows hoặc phiên Drive Stream thật, ghi **chưa nghiệm thu**; không dùng kết quả Linux thay thế.

Báo kết quả từng ca, cách tái hiện lỗi nếu có và việc còn mở. Không thay thư viện đang dùng, không mở kênh công khai chỉ để thử và không thao tác VOMS.
