# Kiểm thử kho hồ sơ, duyệt ảnh và Hộp ảnh Drive

Đối chiếu [Hộp ảnh Drive](../drive-inbox-sync.md), [duyệt hồ sơ](../station-review-workflow.md) và [kho theo kỳ](../period-first-workspace.md). Dùng ảnh và PDF tạo bằng mã, SQLite tạm và thư mục cục bộ trên Linux. Không sử dụng dữ liệu thực địa. Chưa phát hành bản mới.

## Kết quả ban đầu trên Linux

Xem [báo cáo kiểm tra lại và trạng thái Windows](workspace-release-followup.md) cho kết quả mới nhất.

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
| Đóng gói | Chạy `build_release.py` trên bản sao riêng. Dùng `manager.unpack` của 1.2.1 đọc gói thử cục bộ, đối chiếu nội dung ZIP với bản build rồi chạy `manager.py verify` trong thư mục đã giải nén. | Đủ 20 tệp theo manifest gồm `review.py` và `inbox.py`. Kiểm tra SHA-256, ZIP, bộ minh họa và OCR đều đạt. Kết quả thử nút Cập nhật trên Windows nằm trong [báo cáo kiểm tra lại](workspace-release-followup.md). |
| Đối chiếu nguồn | Khởi động ứng dụng từ gói thử hai lần với thư mục cục bộ. So sánh 50 tệp với mã SHA-256 lưu riêng. Thay thử dữ liệu trên hai bản sao độc lập của nguồn và SQLite. | Tệp gốc trong SQLite và thư mục nhận đều khớp. Công cụ phát hiện được cả hai trường hợp sai nội dung. |

Đợt kiểm tra ban đầu có 40 kiểm thử Python đạt và hai kịch bản Chromium đạt trên Linux. Vite cảnh báo về chỉ thị `use client` của lucide-react khi đóng gói. Build hoàn tất. Kịch bản trình duyệt hồ sơ không ghi nhận yêu cầu HTTP bên ngoài máy chủ thử nghiệm. Quá trình nhập và duyệt chỉ xem trước cục bộ, chưa gửi VOMS hay thực hiện Hoàn công. Cơ chế kiểm tra cập nhật GitHub của bộ cài vẫn độc lập.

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

Dùng một bản mã nguồn riêng đã cài thư viện và chạy `npm run build`. Cần Python 3.12 x64 có Tk và một thư mục trống trên Drive for desktop ở chế độ **Stream**. Các lệnh CMD sau chạy ở gốc dự án. Đặt thư mục thử trên ổ cục bộ, ngoài Drive và ngoài thư viện đang dùng. Đổi tên `EC15` nếu thư mục này đã tồn tại từ đợt trước.

### Tạo dữ liệu và mở thư viện thử

```bat
set "PYTHONUTF8=1"
set "QA=%LOCALAPPDATA%\EC15"
.venv\Scripts\python.exe -c "import tkinter"
.venv\Scripts\python.exe tests\qa_drive.py create "%QA%\Mau-50"
.venv\Scripts\python.exe tests\qa_drive.py create-heic "%QA%\Mau-HEIC"
```

Giữ cả hai tệp `sha256.json` trên ổ cục bộ. Chỉ chép các thư mục con có mã trạm ở bước tương ứng. Khi mở lại máy, chạy đủ bốn lệnh bên dưới. Chạy trực tiếp Uvicorn để dùng đúng thư viện thử. `Elecare.cmd` và `manager.py run` đặt lại đường dẫn dữ liệu về `data` trong thư mục cài đặt. Đặt sẵn `ELECARE_INBOX` sẽ ẩn nút chọn thư mục.

```bat
set "QA=%LOCALAPPDATA%\EC15"
set "ELECARE_DATA=%QA%\data"
set "ELECARE_INBOX="
.venv\Scripts\python.exe -X utf8 -m uvicorn app:app --host 127.0.0.1 --port 3315
```

### Ca A · Tắt máy, mất mạng và tải tiếp

1. Mở http://127.0.0.1:3315. Tạo hai hồ sơ BSS `B.HCM00001` và `B.HCM00002` cùng kỳ 12/2026–01/2027, lần 1, mỗi hồ sơ 3 tủ. Trong **Drive → Chọn thư mục**, chọn thư mục trống, ví dụ `G:\Elecare-Test`, và bật tự nhập.
2. Chuẩn bị một bản sao thư mục con `Mau-50\B.HCM00001_2026-12_2027-01_L1` trên thiết bị thứ hai. Dừng máy chủ bằng Ctrl+C, tắt máy thử. Dùng thiết bị thứ hai đưa thư mục con vào thư mục nhận đã chọn.
3. Mở Elecare trước khi Drive sẵn sàng. Thử mất mạng khi tải tệp chỉ ở trên đám mây, sau đó nối lại. Ghi rõ nếu không tái hiện được tình huống mất mạng giữa lúc tải. Đợi quét định kỳ mỗi phút trước khi thử **Quét lại**.
4. Kiểm tra 48 ảnh và 2 PDF, mở đủ hai trang mỗi PDF. Khởi động lại, kiểm tra không tăng số tệp. Dừng máy chủ bằng Ctrl+C rồi đối chiếu nguồn, biên nhận, đúng hồ sơ, từng bản gốc và tính toàn vẹn SQLite. Đổi đường dẫn ổ Drive nếu cần.

```bat
.venv\Scripts\python.exe -X utf8 tests\qa_drive.py check "%QA%\Mau-50" "G:\Elecare-Test" "%QA%\data\elecare.db"
```

### Ca B · HEIC có EXIF trong hồ sơ riêng

Mở lại máy chủ. Chép `Mau-HEIC\B.HCM00002_2026-12_2027-01_L1` vào thư mục nhận. Mở ảnh trên màn hình rộng và hẹp. Kiểm tra nền xanh ngọc và góc vàng phía trên bên trái. Bấm **Tải ảnh** và lưu bản gốc vào `%QA%\download.heic`, ngoài thư mục mẫu và Drive. Dừng máy chủ rồi chạy lệnh sau.

```bat
.venv\Scripts\python.exe -X utf8 tests\qa_drive.py check-heic "%QA%\Mau-HEIC" "G:\Elecare-Test" "%QA%\data\elecare.db" "%QA%\download.heic"
```

Ghi phiên bản Windows, phiên bản Drive, chế độ đồng bộ, commit, kết quả từng bước và lỗi nếu có. Hai lệnh đối chiếu không thể tự xác nhận hộp chọn, chế độ Stream, mất mạng hoặc tắt máy. Giữ các mục chưa thử ở trạng thái chờ.

### Cập nhật và khôi phục tách biệt với Drive

Dùng bản sao Git có lịch sử tới `v1.2.1`, Python 3.12, Node.js 24, Tesseract 5 và môi trường Python có Pillow, Playwright và Chromium. Chạy ở gốc dự án với kết nối mạng để tải các gói phụ thuộc.

```bat
set "PYTHONUTF8=1"
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe tests\qa_update.py
```

Công cụ lấy mã đã commit ở `HEAD`, tạo bản thử đánh số 1.2.2 trong thư mục tạm, cài 1.2.1 từ commit `7d6d15d`, tạo một album thử có JPEG chứa EXIF, nhãn đã duyệt, mẫu học và note. Trong các tiến trình thử, hai địa chỉ manifest và ZIP trỏ đến tệp cục bộ. Chromium bấm nút **Cập nhật** trên trang 1.2.1. Bộ quản lý cài và kiểm tra gói, sao lưu, khởi động lại và tải lại trang.

Chỉ tính đạt nếu chương trình thoát mã 0 với cả hai dòng PASS. Ca thử kiểm tra 20 mã SHA-256, phiên bản và tiến trình mới, ánh xạ hồ sơ qua năm, ID ảnh, nội dung gốc, nhãn, note, cách ly mẫu cũ, bản sao của bộ cập nhật và bản sao trước đổi cấu trúc. Sau đó công cụ chép bản sao của bộ cập nhật sang thư mục độc lập, khởi động lại bằng 1.2.1 và kiểm tra lại qua HTTP. Đây là khôi phục từ bản sao, chưa thử tự quay về khi ứng dụng mới lỗi khởi động.

Quy trình không thay phiên bản trong Git, tạo tag hay mở kênh phát hành. Không thao tác VOMS. Xem [trạng thái nghiệm thu](workspace-release-followup.md).
