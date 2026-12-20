# Nghiệm thu trước khi phát hành kho hồ sơ

Phần triển khai từ [PR #14](https://github.com/phamthaiquang/elecare/pull/14) ở [`95f9050`](https://github.com/phamthaiquang/elecare/commit/95f9050adbc2601f13796fc013b70462d23976d0) có thêm [bản sửa nhập tệp Windows `f63e494`](https://github.com/phamthaiquang/elecare/commit/f63e49425a0ba99bbb3fe6d0406a8bcaa4688128). Xem [cách chạy lại](workspace.md#cần-nghiệm-thu-trên-windows-với-drive-stream). Toàn bộ dữ liệu thử do mã tạo. Kênh công khai vẫn ở 1.2.1.

## Trạng thái

| Ca | Kết quả | Bằng chứng |
| --- | --- | --- |
| Nút Cập nhật và khôi phục trên Windows | **Đạt** trên Windows Server 2022 | [Chromium, 20 tệp, nâng cấp và khôi phục](https://github.com/phamthaiquang/elecare/actions/runs/50560152109/job/156008622180) |
| Thư mục cục bộ trên Windows | **Đạt** sau khi sửa `inbox.py` | [Bộ 50 tệp, HEIC và kiểm tra thay tệp](https://github.com/phamthaiquang/elecare/actions/runs/50560152109/job/156008622180) |
| Windows và Google Drive for desktop ở chế độ Stream | **Chưa nghiệm thu** | Máy chạy GitHub Actions chưa đăng nhập Drive. Thư mục cục bộ không kiểm tra được tệp chỉ lưu trên đám mây. |
| Linux, Python 3.12 và Chromium 156 | **Đạt** 44/44 kiểm thử Python | Hai kịch bản trình duyệt, cập nhật qua nút trên web và mở lại bản sao bằng 1.2.1. |

## 1. Duyệt hồ sơ và huấn luyện

Đợt kiểm tra [`1f51d47`](https://github.com/phamthaiquang/elecare/commit/1f51d47dad656dbc14cccbd8e6bb5dcb712d9935) phát hiện duyệt ảnh báo cáo đồng thời tạo mẫu học. Đã kiểm tra lại sau bản sửa.

- [x] **Duyệt nhãn** trong **Chuẩn bị gửi** giữ 0 mẫu. Xác nhận riêng hạng mục 08 và góc 08C ở **Thêm mẫu huấn luyện** tạo một mẫu. Xác nhận lặp không nhân bản.
- [x] Lưu nháp, duyệt lại và hoàn tác không tự thay mẫu. Từ chối nhãn chưa duyệt và yêu cầu từ phiên bản ảnh cũ.
- [x] Gỡ mẫu vẫn giữ duyệt hồ sơ. Bỏ duyệt loại mẫu khỏi gợi ý. Mẫu cũ thiếu xác nhận được cách ly.
- [x] **Chuẩn bị gửi** chỉ xem trước. Không tải lên VOMS và không Hoàn công.

## 2. Hộp ảnh Drive

[Hai bộ mẫu riêng](../../tests/qa_drive.py) dùng hai hồ sơ BSS, mỗi hồ sơ 3 tủ, cùng kỳ 12/2026–01/2027, lần 1. Công cụ kiểm tra mã trạm, hồ sơ, hàm băm, biên nhận nhập từ đúng thư mục và tính toàn vẹn SQLite. [Kiểm thử hồi quy](../../tests/test_qa_drive.py) còn kiểm tra trường hợp chọn nhầm bản sao giống hệt, thiếu biên nhận, mất thời điểm chụp và tải nhầm bản xem trước.

Trên Linux, khởi động khi chưa có thư mục, sau đó đưa nguồn vào. Sau một chu kỳ quét mỗi phút có 48 tệp hợp lệ và 2 tệp cần thử lại do một PNG và một PDF bị cắt. Khôi phục nguồn rồi quét lại thu được 48 ảnh và 2 PDF hai trang. Sau khi mất thư mục, nối lại và khởi động lại, ID và nội dung gốc vẫn khớp. Ảnh HEIC ở hồ sơ thứ hai mở được trong Chromium ở 1360 × 850 và 360 × 800. Bản tải về và bản gốc trong ZIP giữ nguyên từng byte và thời điểm chụp EXIF.

### Lỗi trên Windows đã sửa

1. Trên Windows Server 2022, Python 3.12.10, chạy `python -m unittest tests.test_qa_drive -v` ở [`17934f2`](https://github.com/phamthaiquang/elecare/actions/runs/50560014663). Sao chép tệp có thời điểm chỉnh sửa cũ hơn thời điểm tạo bản sao vào thư mục nhận.
2. Elecare báo “Tệp đang thay đổi hoặc chưa tải đủ” dù tệp ổn định. Kích thước, thời điểm sửa và ID tệp khớp. Trường `st_ctime_ns` từ `stat` theo đường dẫn khác giá trị từ `fstat` trên tệp đang mở.
3. Từ `f63e494`, Elecare so sánh đầy đủ thông tin theo đường dẫn trước và sau khi đọc, đồng thời so sánh thông tin của tệp đang mở trước và sau khi đọc. Khi mở, đối chiếu ID, kích thước và thời điểm sửa với đường dẫn. Ca thử thay tệp khác cùng kích thước và cùng thời điểm sửa vẫn bị chặn.

### Giữ hồ sơ đang mở khi Drive quét

Trước khi sửa, nếu phản hồi mở hồ sơ chậm và trùng lúc làm mới danh sách, giao diện có thể ở lại Kho hồ sơ. [Kịch bản Chromium](../../tests/qa_workspace.py) giữ yêu cầu mở hồ sơ qua một nhịp quét Drive, sau đó trả phản hồi và kiểm tra mã phiếu lẫn hồ sơ hiện tại. Giao diện ưu tiên lựa chọn của người dùng khi có yêu cầu chồng nhau.

### Còn cần xác nhận trực tiếp với Drive Stream

- [ ] Ghi phiên bản Windows, Google Drive for desktop, chế độ Stream và commit thực tế. Dùng **Chọn thư mục** trên máy thử, bật tự nhập và đặt SQLite ngoài Drive.
- [ ] Đưa bộ 50 tệp từ thiết bị thứ hai khi máy thử đang tắt. Mở Elecare trước Drive. Thử ngắt mạng trong lúc đọc tệp chỉ ở trên đám mây, nối lại và đợi quét định kỳ.
- [ ] Mở cả hai trang mỗi PDF, khởi động lại, dừng máy chủ, chạy `check`. Xem HEIC ở hồ sơ riêng trên hai kích thước màn hình, tải bản gốc và chạy `check-heic`. Ghi kết quả từng bước hoặc cách tái hiện lỗi.

## 3. Nút Cập nhật và khôi phục

[Ca thử tự động](../../tests/qa_update.py) cài 1.2.1 từ `7d6d15d` vào thư mục riêng. Địa chỉ manifest và ZIP của tiến trình thử trỏ tới gói tạo từ Git ở thư mục tạm. Số 1.2.2 chỉ dùng trong bản sao để hiển thị nút cập nhật. Không chỉnh sửa các tệp đã cài.

- [x] Trình duyệt bấm **Cập nhật**. Bộ quản lý tạo môi trường mới, chạy `manager.py verify`, sao lưu, chuyển bản đang dùng và khởi động lại. Kiểm tra 20 tệp theo SHA-256, gồm `review.py` và `inbox.py`.
- [x] Ánh xạ album cũ sang hồ sơ theo kỳ. Đối chiếu ID, JPEG gốc có EXIF, nhãn, trạng thái duyệt và note. Mẫu học cũ được cách ly.
- [x] Kiểm tra cả hai bản sao SQLite. Chép bản sao trước cập nhật sang thư mục độc lập. Mở lại bằng bản cũ và kiểm tra dữ liệu qua HTTP.

Các bước trên kiểm tra đường nâng cấp và khôi phục từ bản sao. Chưa thử tự động quay lui khi tiến trình mới lỗi khởi động. Không đổi tag, manifest hay gói phát hành công khai. Chỉ phát hành sau khi có yêu cầu và đủ kết quả nghiệm thu.
