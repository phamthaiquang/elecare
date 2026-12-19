# Kiểm thử kho hồ sơ, duyệt ảnh và Hộp ảnh Drive

Đối chiếu [Hộp ảnh Drive](../drive-inbox-sync.md), [duyệt hồ sơ](../station-review-workflow.md) và [kho theo kỳ](../period-first-workspace.md). Dùng ảnh và PDF tạo bằng mã, SQLite tạm và thư mục cục bộ trên Linux. Không sử dụng dữ liệu thực địa. Chưa phát hành bản mới.

## Kết quả

| Phạm vi | Ca đã chạy | Kết quả |
| --- | --- | --- |
| Khởi động và nhập | Tạo 48 ảnh và 2 PDF hai trang khi trình quét chưa chạy. Khởi tạo lại ứng dụng, quét thư mục và so khớp từng tệp. | Đủ 50 tệp, 48 ảnh chờ duyệt, hai PDF chưa tự xác nhận loại, nguồn không thay đổi. Quét lại giữ nhãn thủ công và trạng thái PDF. |
| Nhập dở | JPEG và PDF bị cắt, một ảnh hợp lệ, thư mục mất kết nối, sau đó sửa tệp và nối lại. | Chỉ tệp lỗi cần thử lại. Xem được bản đã nhập khi nguồn ngoại tuyến. |
| Khởi động lại | Gây lỗi giữa lúc lưu ảnh và ghi biên nhận. Ở ca riêng, dừng hẳn tiến trình con tại lần chèn thứ hai trong ba ảnh. | Sau khi dừng, chỉ ảnh đầu được ghi nhận. Khởi động lại có đúng ba ảnh, không trùng, SQLite kiểm tra toàn vẹn thành công. |
| Định tuyến | Cùng mã, hai kỳ, kỳ qua năm có hai lần bảo dưỡng. Thư mục thiếu mã, ghi nhớ đích, cùng nội dung ở kỳ khác. | Chờ chọn khi chưa rõ đích. Đích đã nhớ áp dụng cho tệp tiếp theo. Nội dung trùng liên hồ sơ cần xác nhận. |
| Tệp và quyền đọc | Tắt tự nhập, thay tệp sau khi xem, đổi tên, cùng tên khác nội dung, di chuyển và xóa trong Elecare. Thử đường dẫn từ web và liên kết ra ngoài thư mục. | Chặn lựa chọn cũ, nhận nội dung mới, không nhập lại ảnh đã chuyển hoặc xóa trong cùng thư mục. Bỏ qua liên kết ra ngoài. |
| Trình duyệt | Chromium 156 ở 1340 × 900 và 360 × 800. Tạo và lọc hồ sơ, quét 50 tệp, mở và duyệt hai PDF, mở bản xem trước. | Đúng kỳ, lần và mã phiếu. Tủ 3 báo thiếu 08C, 08D đã xác nhận không có nên không tính thiếu. Không tràn ngang ở các màn hình đã kiểm tra. |
| Duyệt và hoàn tác | Gắn 08C và 12A vào một ảnh, đổi nhãn lô hai ảnh, hoàn tác, thử hoàn tác sau chỉnh sửa mới. | Cùng một ID ảnh, chặn duyệt góc tủ chưa gán tủ. Không ghi đè thay đổi mới. |
| Học từ nhãn | Lưu nháp, duyệt không đổi nhãn, duyệt lại, sửa nháp, thay mẫu, bỏ duyệt. So sánh gợi ý ở hồ sơ độc lập. | Nháp mới không tạo mẫu. Tối đa một mẫu mỗi ảnh. Gợi ý dùng mẫu đã duyệt cho đến khi thay hoặc bỏ duyệt. Bộ minh họa và biên bản không tạo mẫu. |
| Note | Tạo mẫu riêng, xem trước, thêm, thay, gỡ lớp, hoàn tác, kiểm tra ZIP, EXIF và bản gốc HEIC. Dán ảnh vào vùng tạm, chọn đích và lưu. | Lớp bổ sung tách khỏi chữ gốc. Số ảnh chỉ tăng sau khi xác nhận nhập. Tệp gốc và thời điểm chụp giữ nguyên. |
| Hồi quy | Thay vùng OCR khi đang đọc và thao tác cảm ứng ở 320 × 690, 360 × 800, 414 × 896, 896 × 414. | Qua cả bốn kích thước trong Chromium giả lập cảm ứng. |
| Nâng cấp | Tạo album và mẫu nháp bằng mã nguồn 1.2.1 ở commit `7d6d15d`. Nâng cấp, ánh xạ album, chép bản sao trước nâng cấp sang thư mục mới, mở lại bằng 1.2.1. | Giữ ID và ảnh gốc. Mẫu cũ được cách ly. SQLite toàn vẹn, mở lại được ảnh và mẫu trên bản cũ. |
| Đóng gói | Build Vite, chạy `build_release.py` và `manager.py verify` trên bản sao riêng. Kiểm tra gói cài bằng uv ở chế độ dự tính cho CPython 3.12 Windows x64. | Qua kiểm tra 20 tệp trong manifest, ZIP, bộ minh họa và OCR. Có gói nhị phân phù hợp cho 25 thư viện. Chưa cài trực tiếp trên Windows. |

Tổng kết gồm 37 kiểm thử Python đạt, hai kịch bản Chromium đạt. Vite cảnh báo về chỉ thị `use client` của lucide-react khi đóng gói. Build hoàn tất. Kịch bản trình duyệt hồ sơ không ghi nhận yêu cầu HTTP bên ngoài máy chủ thử nghiệm. Mã nhập và duyệt không có lệnh gửi VOMS hay Hoàn công. Cơ chế kiểm tra cập nhật GitHub của bộ cài vẫn độc lập.

## Chạy lại

Sau khi cài thư viện theo [README](../../README.md), chạy tại thư mục dự án. Hai kịch bản trình duyệt dùng Python có Playwright và Pillow, tự khởi động máy chủ từ môi trường `.venv`. Nếu đã có Chromium trên máy, đặt `CHROMIUM_EXECUTABLE` trỏ đến chương trình đó.

```sh
npm run build
.venv/bin/python -m unittest discover -s tests -v
python tests/qa_browser.py
python tests/qa_workspace.py
```

## Dữ liệu và khôi phục

- Khi mở SQLite cũ lần đầu, ứng dụng dùng SQLite Backup API, kiểm tra toàn vẹn rồi lưu `data/backups/*.before-workspace.db` trước khi thay đổi cấu trúc. Cần đủ dung lượng cho một bản sao đầy đủ. Thư mục dữ liệu có thể được đặt riêng bằng `ELECARE_DATA`.
- Bản 1.2.1 chưa lưu chứng cứ về phiên bản nhãn đã dùng để học. Lần nâng cấp đầu chuyển toàn bộ mẫu cũ sang `unverified_examples`. Nhãn người dùng vẫn được giữ. Chỉ duyệt lại mới đưa mẫu hợp lệ về bảng `corrections`. Gợi ý tự động từ mẫu cũ trên ảnh chưa từng sửa được lưu riêng để đối chiếu.
- Lúc chuẩn bị hồ sơ, ứng dụng đọc trực tiếp mẫu hiện hành từ SQLite. Bản nháp và nhãn đã duyệt lưu riêng. Đổi nhãn đã duyệt thay mẫu trong cùng giao dịch. Bỏ duyệt xóa mẫu. Gợi ý của kho theo kỳ chỉ nằm trong phiên xem, được tính lại sau thay đổi phiên bản ảnh. Nếu có nhiều cửa sổ, mở lại bước chuẩn bị để cập nhật gợi ý ở cửa sổ khác.
- Để quay lại, dừng máy chủ và giữ nguyên một bản sao toàn bộ thư mục dữ liệu hiện tại. Tạo thư mục trống trên ổ cục bộ. Chép bản sao trước nâng cấp vào đó với tên `elecare.db`. Không chép kèm tệp WAL hoặc SHM từ cơ sở dữ liệu khác. Chạy bản cũ với `ELECARE_DATA` trỏ đến thư mục vừa tạo, kiểm tra các album, ảnh, ghi chú và trạng thái duyệt. Các chỉnh sửa sau thời điểm sao lưu chỉ nằm trong thư viện mới.

## Cần nghiệm thu trên Windows

1. Dùng Google Drive for desktop ở chế độ Stream với thư mục thử riêng. Dùng hộp chọn gốc trên máy Windows và bảo đảm SQLite nằm ngoài Drive. Tạo hồ sơ thử có ba tủ, tắt máy rồi thêm 48 ảnh và hai PDF vào nguồn từ thiết bị khác.
2. Mở lại máy, để ứng dụng tự quét. Ngắt mạng giữa khi tải tệp chỉ có trên đám mây, kết nối lại và kiểm tra sau khi mở lại Elecare. So khớp số lượng, nội dung, EXIF, PDF nhiều trang và trạng thái từng tệp, kể cả lúc Drive đang khởi động.
3. Kiểm tra hộp chọn, ảnh HEIC, trình xem PDF, giao diện hẹp và rộng trên Windows. Thử thêm tệp sau khi ứng dụng đã mở để kiểm tra quét định kỳ trên ổ Stream. Xác nhận Drive giữ nguyên mọi tệp và không có yêu cầu gửi VOMS.

Quy ước hiện dùng là các góc 08, 10 và 13A được kiểm theo từng tủ. Các góc khác nằm ở cấp trạm. Người duyệt xác nhận từng thiết bị và đánh giá nội dung bằng chứng. Đây là bản xem trước cục bộ. Tích hợp VOMS thuộc giai đoạn 2. Ứng dụng iPhone thuộc giai đoạn 3.
