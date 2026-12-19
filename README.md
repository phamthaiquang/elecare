# Elecare · Ảnh bảo dưỡng BSS

Ứng dụng chạy trên máy cá nhân hoặc trong một môi trường Cloud riêng. Ảnh gốc, bản sửa và note được lưu trong SQLite tại `data/elecare.db`. Khi đổi máy, dừng ứng dụng và sao lưu cả thư mục `data`. Ứng dụng xử lý ảnh tại máy chạy máy chủ, không tự gửi lên Drive hay VOMS.

## Cài nhanh từ CMD trên Windows 10 hoặc 11 x64

Mở **Command Prompt (CMD)**, dán cả dòng dưới đây và nhấn Enter.

```bat
curl.exe -fsSL https://raw.githubusercontent.com/phamthaiquang/elecare/main/install.ps1 -o "%TEMP%\Elecare-Setup.ps1" && powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%TEMP%\Elecare-Setup.ps1"
```

Nhấn Enter để cài vào `%LOCALAPPDATA%\Elecare`, gõ `?` để mở hộp chọn thư mục hoặc nhập đường dẫn theo ý bạn. Khi dùng hộp chọn, chương trình tạo thư mục con `Elecare` nếu thư mục đã chọn có tên khác. Ưu tiên đường dẫn ngắn và có quyền ghi.

Bộ cài kiểm tra Python 3.12 x64, Visual C++ x64 và Tesseract OCR, tải thành phần còn thiếu và kiểm tra SHA-256. Windows có thể yêu cầu quyền cài đặt. Sau đó chương trình cài thư viện Python riêng cho Elecare, tạo lối tắt trên Desktop và mở trình duyệt. Giao diện và dữ liệu OCR tiếng Việt, tiếng Anh đã được đóng gói sẵn.

Nếu lần cài đầu tiên của bản 1.1.0 dừng ở lỗi `Thiếu dữ liệu Tesseract.`, chạy lại lệnh trên và nhấn Enter để dùng thư mục mặc định. Bạn có thể giữ nguyên Python và Tesseract đã cài. Từ bản 1.1.1, bộ cài chạy thử OCR riêng cho từng ngôn ngữ.

Nếu đang dùng bản ZIP cũ, dừng máy chủ bằng Ctrl+C rồi nhập đường dẫn đến đúng thư mục có `app.py` và `data` khi chạy lệnh trên. Kiểm tra thư viện sau khi cài. Lần sau mở lối tắt **Elecare** hoặc chạy **Elecare.cmd** tại thư mục đã chọn. Giữ cửa sổ máy chủ mở trong lúc dùng. Cổng mặc định là 3000.

## Cập nhật trong web

Khi mở ứng dụng, Elecare kiểm tra phiên bản trên GitHub. Nút làm mới ở cuối thanh bên cho phép kiểm tra lại. Khi có bản mới, nhấn **Cập nhật** một lần. Elecare tải bản mới vào thư mục riêng, kiểm tra mã SHA-256, cài thư viện và chạy thử với dữ liệu tạm. Máy chủ hoàn tất các yêu cầu đang chạy trước khi sao lưu SQLite tại `.elecare/backups/` và chuyển phiên bản. Trang tự tải lại khi máy chủ sẵn sàng.

Nếu kiểm tra thất bại, bản hiện tại tiếp tục hoạt động. Nếu máy chủ mới khởi động lỗi, trình quản lý mở lại bản trước. Phiên bản và bản sao lưu cũ nằm trong `.elecare`. Dữ liệu sử dụng chung nằm tại `data/elecare.db`.

## Phát triển trên Linux

Cần Python 3.12, uv, Node.js 22.12+ và npm, Tesseract 5, font DejaVu Sans và Liberation Sans.

```sh
uv venv --allow-existing --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python prepare.py
npm ci
npm run build
.venv/bin/python manager.py run
```

Khi phát triển trực tiếp trên mã nguồn, có thể chạy `.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 3000` và `npm run dev` ở hai terminal. Vite chuyển yêu cầu API tới cổng 3000. Tính năng chuyển phiên bản cần chạy qua `manager.py run`.

## Phát hành bản mới

Từ checkout đã cài thư viện, tăng phiên bản trong `package.json` và `package-lock.json` bằng `npm version patch --no-git-tag-version` hoặc chọn số phiên bản mới dạng `x.y.z`. Chạy `.venv/bin/python build_release.py` để build giao diện, đóng gói `frontend.zip` và cập nhật `release.json`. Kiểm thử bản mới bằng `.venv/bin/python manager.py verify`.

Commit mã nguồn cùng hai tệp phát hành, sau đó gắn tag `vX.Y.Z` khớp với phiên bản vừa tạo. Đẩy tag cùng commit lên `main` bằng `git push --atomic origin HEAD:main refs/tags/vX.Y.Z`. Trình cài đọc `release.json` trên `main` và tải mã nguồn chính xác theo tag. Luôn tạo tag mới cho mỗi bản phát hành.

## Kho hồ sơ theo kỳ

Phần này mô tả nhánh phát triển. Bộ cài trên `main` vẫn lấy bản phát hành đã gắn tag. Để chạy thử từ mã nguồn, dùng các lệnh phát triển ở trên. Sao lưu thư mục dữ liệu trước khi thử với thư viện cũ. Xem [các ca kiểm thử và cách khôi phục](docs/qa/workspace.md).

1. Trong **Kho hồ sơ**, tìm theo mã trạm hoặc lọc kỳ và loại trạm. Dùng **Tạo hồ sơ** để nhập mã đầy đủ, kỳ bắt đầu và kết thúc, lần bảo dưỡng, số tủ, ngày bảo dưỡng và mã phiếu nếu đã xác nhận. Kiểm tra lại thông tin ở bước xem trước. Cùng một mã có thể có nhiều kỳ và nhiều lượt.
2. Thư mục cũ nằm ở **Cần xác nhận kỳ và lần bảo dưỡng**. Chọn **Gán kỳ**, xem lại ánh xạ và xác nhận. Mã, loại trạm, kỳ và lần sẽ được cố định để tránh nhập nhầm. Album giữ ID ban đầu, các ảnh và ghi chú vẫn ở cùng vị trí.
3. Mở một lần bảo dưỡng. **Tải ảnh lên** nhận JPG, PNG, WebP, HEIC/HEIF, PDF, thư mục và ZIP. Giới hạn mỗi tệp 32 MB, mỗi ảnh tĩnh 40 megapixel, mỗi PDF 300 trang và không khóa. Khi chuyển ảnh giữa các hồ sơ, Elecare bỏ liên kết tủ, trạng thái duyệt và mẫu học của ảnh, giữ nhãn làm việc để đối chiếu.
4. Mở từng PDF, kiểm tra trang và chọn **BBBD** hoặc **BBKK** trước khi duyệt. Tên tệp chỉ gợi ý loại biên bản. Có thể đặt BBKK thành **Không áp dụng** trong thông tin hồ sơ.

### Hộp ảnh Drive

Trên máy chạy Elecare, mở **Drive → Chọn thư mục** và chọn riêng thư mục nhận đã đồng bộ bằng Google Drive for desktop. Giữ SQLite ở ổ cục bộ, ngoài Drive. Có thể đặt biến môi trường `ELECARE_INBOX` thành đường dẫn tuyệt đối tới thư mục thử riêng trước khi khởi động. Biến này có ưu tiên cao hơn lựa chọn trong ứng dụng. Không cần token Drive.

- Đặt tệp trực tiếp trong thư mục con, ví dụ `B.HCM00001_2026-12_2027-01_L1`. Hậu tố `_L1` chỉ lần bảo dưỡng. Nếu bỏ hậu tố, tự nhập chỉ hoạt động khi mã và kỳ khớp duy nhất hoặc đã ghi nhớ lựa chọn cho thư mục đó.
- Elecare quét khi khởi động, mỗi phút và khi bấm **Quét lại**. Nếu muốn kiểm tra từng tệp trước, tắt **Tự nhập** trước khi chọn thư mục. Tệp chưa rõ đích nằm trong **Cần xác nhận**. Chỉ ghi nhớ đích khi cả thư mục dành riêng cho một lần bảo dưỡng. Tệp đã nhập được giữ khi Drive mất kết nối.
- Đổi tên tệp trong cùng thư mục không tạo thêm bản gốc. Tệp trùng nội dung ở hồ sơ khác cần xác nhận. Khi tệp chưa tải đủ hoặc lỗi, đợi đồng bộ xong rồi quét lại. Ứng dụng chỉ đọc nguồn, không dọn tệp trên Drive.

### Duyệt ảnh và chuẩn bị gửi

Nhập số tủ theo BBKK hoặc xác nhận bằng tay. Trong **Kiểm tra góc chụp**, chọn nhóm toàn trạm hoặc từng tủ và xác nhận thiết bị. Khi có thiết bị, ứng dụng phân biệt thiếu ảnh, có ảnh chờ kiểm tra và đã đủ minh chứng. Chọn đúng tủ trong trình duyệt ảnh. Có thể liên kết một ảnh với nhiều hạng mục. **Đổi hạng mục** trên thanh chọn thay nhãn làm việc cho cả lô.

Mở **Chuẩn bị gửi** để tính gợi ý V03 và xem trước ảnh, PDF đã duyệt theo đúng lần bảo dưỡng. Đối chiếu mã trạm, kỳ, lần và mã phiếu. Bản này chỉ xem trước cục bộ, chưa gửi VOMS hay thực hiện Hoàn công.

**Duyệt nhãn** chỉ xác nhận nhãn cho hồ sơ. **Lưu nháp** và **Duyệt nhãn** đều giữ nguyên mẫu AI đang dùng, kể cả khi đổi hạng mục. **Bỏ duyệt** ảnh sẽ gỡ cả mẫu huấn luyện của ảnh đó.

Để dạy AI, nhấp chuột phải vào hồ sơ hoặc dùng nút menu rồi chọn **Thêm mẫu huấn luyện**. Mở một ảnh đã duyệt, chọn riêng hạng mục và góc muốn dùng rồi bấm **Xác nhận mẫu huấn luyện**. Có thể dùng một phần nhãn đã duyệt. **Xác nhận thay mẫu** cập nhật cùng một mẫu. **Gỡ mẫu khỏi AI** giữ nguyên trạng thái duyệt hồ sơ. Ảnh minh họa, PDF và hạng mục biên bản 11, 14 không dùng để học. Mẫu tự tạo từ bản cũ được cách ly khi nâng cấp, nhãn hồ sơ được giữ lại.

### Note và hoàn tác

Chọn **Note** hoặc mở Note trong từng ảnh. Ctrl+V hiển thị bản xem trước tạm, chọn hồ sơ đích và bấm nhập mới lưu ảnh. Có thể khoanh vùng chữ gốc để đọc OCR, đối chiếu và lưu bản chép vào kho note. Tìm kiếm bỏ qua dấu tiếng Việt, dấu chấm và khoảng trắng.

Lọc **Ảnh có note** hoặc **Ảnh không có note**, chọn ảnh, bấm **Ghi chú**, viết nội dung bổ sung và chọn khung trên ảnh. Có thể lưu mẫu gồm chữ và vị trí khung. Không lấy ngày chụp, tọa độ hoặc mã trạm từ ảnh khác. Kiểm tra các ảnh ở **Xem trước** rồi áp dụng. **Gỡ lớp** chỉ bỏ ghi chú Elecare. Thao tác thêm, thay hoặc gỡ lớp đưa bản xem về chờ duyệt. Với ảnh đã sửa trên bản cũ, hãy kiểm tra và khôi phục bản gốc trước khi dùng lớp mới.

**Hoàn tác lô** khôi phục lô gần nhất trong hồ sơ, gồm cả lô đổi hạng mục. Nếu một ảnh đã bị sửa, chuyển hoặc xóa sau đó, toàn bộ thao tác hoàn tác sẽ dừng.

**Xuất ảnh** tạo ZIP theo hạng mục kèm CSV. Bản xuất có lớp Elecare kèm ảnh gốc và cột ghi chú bổ sung riêng trong `phan-loai.csv`. Ngày chụp theo EXIF và thời điểm nhập được ghi riêng nếu có. Nếu thiếu nội dung của bản gốc, ô này để trống và **Nguồn ghi chú** ghi **Chưa trích xuất**. Tệp `ghi-chu.csv` liệt kê note đã lưu trong kho theo ảnh nguồn. Tùy chọn **Chỉ xuất ảnh đã duyệt** cũng lọc hai bảng. Nếu ảnh đã thay đổi ở tab khác, ứng dụng dừng xuất và tải lại danh sách để bạn kiểm tra trước khi tải ZIP.

Để xóa hẳn ảnh đã chọn, mở **Thao tác khác** trên thanh chọn, chọn **Xóa ảnh đã chọn** và kiểm tra số lượng trước khi xác nhận.

Để chạy bộ kiểm thử với ảnh mô phỏng và SQLite tạm, dùng `.venv/bin/python -m unittest discover -s tests -v` từ thư mục dự án sau khi cài thư viện.

[Kết quả kiểm thử bản 1.2.1 và cách chạy lại các ca trình duyệt](docs/qa/v1.2.1/README.md)

Bộ minh họa được tạo bằng AI để thử giao diện. Mô hình, danh mục và ngưỡng trong `v03/` lấy từ gói BSS-Chon-Anh-V03 do người dùng cung cấp. Dữ liệu OCR lấy từ dự án [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast).
