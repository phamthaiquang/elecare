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
| Học từ nhãn | Duyệt ảnh ở Chuẩn bị gửi, xác nhận riêng 08 và 08C từ menu, gỡ mẫu và bỏ duyệt. Kiểm tra yêu cầu cũ, nhãn chưa duyệt, ảnh minh họa và biên bản. | Duyệt hồ sơ giữ 0 mẫu, xác nhận tạo 1 mẫu. Chọn lại không nhân đôi. Gỡ mẫu vẫn giữ duyệt hồ sơ. Bỏ duyệt loại mẫu khỏi gợi ý. |
| Phiên bản nhãn | Sửa nháp rồi duyệt 07A khi mẫu 08C còn hoạt động. Đối chiếu gợi ý ở hồ sơ khác. | Gợi ý vẫn là 08C cho đến khi người dùng xác nhận thay mẫu bằng 07A. Chỉ có một mẫu hoạt động. |
| Thư viện thử từ PR #14 | Tạo hồ sơ bằng commit `1f51d47`, duyệt ảnh có góc 08C ở tủ 3, nâng cấp. Kiểm thử thêm hoàn tác lô cũ sau nâng cấp. | Giữ nhãn và duyệt hồ sơ. Mẫu tự tạo được cách ly. Hoàn tác không kích hoạt lại mẫu. |
| Note | Tạo mẫu riêng, xem trước, thêm, thay, gỡ lớp, hoàn tác, kiểm tra ZIP, EXIF và bản gốc HEIC. Dán ảnh vào vùng tạm, chọn đích và lưu. | Lớp bổ sung tách khỏi chữ gốc. Số ảnh chỉ tăng sau khi xác nhận nhập. Tệp gốc và thời điểm chụp giữ nguyên. |
| Hồi quy | Thay vùng OCR khi đang đọc và thao tác cảm ứng ở 320 × 690, 360 × 800, 414 × 896, 896 × 414. | Qua cả bốn kích thước trong Chromium giả lập cảm ứng. |
| Nâng cấp | Tạo album và mẫu nháp bằng mã nguồn 1.2.1 ở commit `7d6d15d`. Nâng cấp, ánh xạ album, chép bản sao trước nâng cấp sang thư mục mới, mở lại bằng 1.2.1. | Giữ ID và ảnh gốc. Mẫu cũ được cách ly. SQLite toàn vẹn, mở lại được ảnh và mẫu trên bản cũ. |
| Đóng gói | Chạy `build_release.py` trên bản sao riêng. Dùng `manager.unpack` của 1.2.1 đọc gói thử cục bộ, đối chiếu nội dung ZIP với bản build rồi chạy `manager.py verify` trong thư mục đã giải nén. | Đủ 20 tệp theo manifest gồm `review.py` và `inbox.py`. Kiểm tra SHA-256, ZIP, bộ minh họa và OCR đều đạt. Chưa chạy trình cập nhật trực tiếp trên Windows. |
| Đối chiếu nguồn | Khởi động ứng dụng từ gói thử hai lần với thư mục cục bộ. So sánh 50 tệp với mã SHA-256 lưu riêng. Thay thử dữ liệu trên hai bản sao độc lập của nguồn và SQLite. | Tệp gốc trong SQLite và thư mục nhận đều khớp. Công cụ phát hiện được cả hai trường hợp sai nội dung. |

Tổng kết gồm 40 kiểm thử Python đạt và hai kịch bản Chromium đạt trên Linux. Vite cảnh báo về chỉ thị `use client` của lucide-react khi đóng gói. Build hoàn tất. Kịch bản trình duyệt hồ sơ không ghi nhận yêu cầu HTTP bên ngoài máy chủ thử nghiệm. Quá trình nhập và duyệt chỉ xem trước cục bộ, chưa gửi VOMS hay thực hiện Hoàn công. Cơ chế kiểm tra cập nhật GitHub của bộ cài vẫn độc lập.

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
- Các phiên bản 1.2.1 và bản thử đầu của PR #14 chưa tách xác nhận mẫu khỏi thao tác lưu hoặc duyệt nhãn. Khi nâng cấp lên cấu trúc SQLite 3, ứng dụng chuyển các mẫu đó sang `unverified_examples`. Ảnh gốc, nhãn người dùng và trạng thái duyệt hồ sơ được giữ lại. Hoàn tác lô cũ không phục hồi quyền học.
- Chỉ nút xác nhận trong **Thêm mẫu huấn luyện** mới thêm hoặc thay một mẫu trong `corrections`. Nhãn trong mẫu có thể là một phần nhãn hồ sơ đã duyệt. Yêu cầu từ phiên bản ảnh cũ bị từ chối. Gợi ý được tính từ các mẫu hiện hành khi mở bước chuẩn bị, rồi tính lại khi phiên bản ảnh thay đổi. Nếu mở nhiều cửa sổ, mở lại bước chuẩn bị ở cửa sổ khác để cập nhật gợi ý.
- Để quay lại, dừng máy chủ và giữ nguyên một bản sao toàn bộ thư mục dữ liệu hiện tại. Tạo thư mục trống trên ổ cục bộ. Chép bản sao trước nâng cấp vào đó với tên `elecare.db`. Không chép kèm tệp WAL hoặc SHM từ cơ sở dữ liệu khác. Chạy bản cũ với `ELECARE_DATA` trỏ đến thư mục vừa tạo, kiểm tra các album, ảnh, ghi chú và trạng thái duyệt. Các chỉnh sửa sau thời điểm sao lưu chỉ nằm trong thư viện mới.

## Cần nghiệm thu trên Windows với Drive Stream

Dùng thư viện thử mới và một thư mục Google Drive for desktop riêng. Giữ SQLite trên ổ cục bộ ngoài Drive. Các lệnh CMD dưới đây chạy trong thư mục mã nguồn đã cài thư viện. Thay ổ và đường dẫn cho đúng máy thử.

1. Tạo bộ giả bằng lệnh dưới đây. Thư mục đích phải chưa tồn tại để tránh ghi đè. Giữ tệp `sha256.json` ở máy cục bộ để đối chiếu.

```bat
.venv\Scripts\python.exe tests\qa_drive.py create "%TEMP%\Elecare-Fixture"
```

2. Mở ứng dụng với thư viện thử. Tạo hồ sơ BSS `B.HCM00001`, kỳ 12/2026–01/2027, lần 1, ba tủ. Dùng hộp chọn thư mục để chọn riêng `G:\Elecare-Test` ở chế độ Stream. Bật tự nhập.
3. Tắt máy thử. Từ thiết bị khác, chép thư mục con `B.HCM00001_2026-12_2027-01_L1` vừa tạo vào thư mục nhận. Mở lại máy, thử ngắt mạng trong lúc tải tệp chỉ có trên đám mây. Sau khi nối lại, kiểm tra tải tiếp và quét lại. Kiểm tra cả trường hợp Drive khởi động sau Elecare.
4. Kiểm tra hai PDF hai trang có thể mở, 48 ảnh đúng lần bảo dưỡng và không có tệp trùng. Mở lại ứng dụng lần nữa. Dừng máy chủ trước khi so sánh kho thử với nguồn bằng lệnh chỉ đọc dưới đây.

```bat
.venv\Scripts\python.exe tests\qa_drive.py check "%TEMP%\Elecare-Fixture" "G:\Elecare-Test" "C:\Elecare-Test\data\elecare.db"
```

5. Thử thêm HEIC có EXIF sau khi đã đối chiếu bộ 50 tệp. Kiểm tra quét mỗi phút, giao diện rộng và hẹp. Xác nhận các tệp trên Drive được giữ nguyên và chưa có thao tác VOMS.
6. Khi nghiệm thu Drive và sao lưu trên Windows đạt, mới tăng phiên bản và đóng gói phát hành. Kiểm tra lại manifest, ZIP và OCR. Thử đường cập nhật từ 1.2.1 trên bản sao thư viện Windows trước khi mở kênh cập nhật. Gói thử trên Linux không thay đổi phiên bản hay tag.

Quy ước hiện dùng là các góc 08, 10 và 13A được kiểm theo từng tủ. Các góc khác nằm ở cấp trạm. Người duyệt xác nhận từng thiết bị và đánh giá nội dung bằng chứng. Tích hợp VOMS thuộc giai đoạn 2. Ứng dụng iPhone thuộc giai đoạn 3.
