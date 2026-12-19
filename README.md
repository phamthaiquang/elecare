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

## Quản lý ảnh theo trạm

Mỗi bộ ảnh của phiên bản cũ xuất hiện trong **Thư mục trạm**. Tạo thư mục theo mã trạm và kỳ bảo dưỡng, ví dụ `B.HCM00001 T12`. Bạn có thể đổi tên, thêm ảnh hoặc chọn nhiều ảnh và dùng **Chuyển thư mục**. Các note đã lưu gắn với ảnh nguồn cũng đi theo ảnh. Nếu thư mục đích có ảnh trùng, cả lần chuyển sẽ dừng để bạn kiểm tra.

Dùng **Tải ảnh lên** để nhập JPG, PNG, WebP, thư mục hoặc ZIP. Bạn cũng có thể kéo thả hoặc dán bằng Ctrl+V. Mỗi ảnh tối đa 32 MB và 40 megapixel. Tìm kiếm bỏ qua dấu tiếng Việt, dấu chấm và khoảng trắng. Khi cần, ứng dụng đọc chữ trên các ảnh có note chưa được lập chỉ mục. Chữ nhận dạng để tìm kiếm được lưu riêng với nội dung bạn đã kiểm tra.

## Lấy, xóa và ghép note

1. Trong **Note**, mở ảnh nguồn và chọn **Đọc vùng chọn**. Kéo khung để giới hạn phần chữ cần đọc. Bỏ khung để tìm tự động hoặc chọn **Tự tìm lại**. Kiểm tra ngày giờ, GPS, hướng và mã trạm. Cảnh báo giúp phát hiện định dạng sai nhưng không xác nhận thông tin thực tế.
2. Bật **Lưu cả nét chữ gốc trong khung** rồi **Lưu vào kho note**. Sau khi đổi khung, hãy đọc lại hoặc sửa và xác nhận văn bản nhập tay. Nếu tách được chữ trắng và bóng trên nền trong suốt, kho lưu cả lớp chữ và nội dung OCR. Sửa văn bản OCR không sửa nét chữ gốc. Nếu không tách được lớp chữ, ứng dụng chỉ lưu văn bản và khung. Với note cũ từ 1.1.x, hãy mở lại ảnh nguồn, khoanh đúng vùng rồi lưu lại để có lớp chữ.
3. Chọn ảnh đích rồi **Xóa note**. Kiểm tra từng khung trước khi áp dụng. **Chỉ xóa chữ** ước tính nền dưới nét chữ. **Xóa cả vùng** ước tính lại nền của toàn bộ khung. Khi chỉ xóa một phần, ảnh vẫn ở **Ảnh có note** và chưa thể ghép. Trong lô có cả hai kết quả, ứng dụng chọn lại các ảnh cần xử lý tiếp. Dùng **Chọn toàn bộ note**, xem trước và kiểm tra ở 4× trước khi ghép.
4. Nhấn **Ghép note**, chọn note đã lưu. **Nét chữ gốc** dùng lớp ảnh đã tách. **Văn bản OCR** dùng chữ có thể chỉnh sửa. Khung được lưu theo tỷ lệ chiều rộng và chiều cao của ảnh nguồn. Khi ảnh khác tỷ lệ, mặc định ứng dụng giữ hình dạng nét chữ trong khung và căn về góc gần nhất. Bỏ chọn **Giữ tỷ lệ nét chữ trong khung** nếu muốn kéo lớp chữ vừa cả hai chiều.
5. Kiểm tra từng ảnh ở **Xem trước** rồi ghép. Ảnh còn note cũ cần xóa note trước. Thời gian và vị trí đã ghép là thông tin từ ảnh nguồn. Bản gốc vẫn có thể khôi phục trong **Note**.

## Phân loại và học từ nhãn đã sửa

Trong **Phân loại**, đối chiếu ảnh với hạng mục và góc chụp VOMS rồi lưu hoặc duyệt. Khi bạn sửa nhãn và lưu, Elecare thêm hoặc cập nhật một mẫu trong SQLite trên máy. Mẫu gồm đặc trưng của ảnh gốc do MobileNetV2 tính và các nhãn đã sửa. Bộ phân loại láng giềng gần nhất dùng mẫu này cho ảnh nhập sau ở mọi thư mục. Điểm V03 giữ nguyên. Nếu độ tương đồng cosin dưới 0,90 hoặc hai nhóm nhãn dẫn đầu cách nhau dưới 0,03, ứng dụng dùng gợi ý V03.

Số mẫu hiện ở thanh công cụ. Xóa ảnh hoặc gỡ hết nhãn có thể học sẽ xóa mẫu của ảnh đó. Ảnh minh họa và hai mục biên bản 11, 14 không dùng để học. Dữ liệu học ở lại máy và được sao lưu cùng thư viện khi cập nhật. Ảnh mới vẫn cần duyệt thủ công. Chỉnh sửa điểm ảnh đưa ảnh về trạng thái chờ duyệt.

**Xuất ảnh** tạo ZIP theo hạng mục kèm CSV. Trong `phan-loai.csv`, **Ghi chú** theo phiên bản ảnh được xuất. Nếu thiếu nội dung của bản gốc, ô này để trống và **Nguồn ghi chú** ghi **Chưa trích xuất**. Tệp `ghi-chu.csv` liệt kê note đã lưu trong kho theo ảnh nguồn. Tùy chọn **Chỉ xuất ảnh đã duyệt** cũng lọc hai bảng. Nếu ảnh đã thay đổi ở tab khác, ứng dụng dừng xuất và tải lại danh sách để bạn kiểm tra trước khi tải ZIP.

Để xóa hẳn ảnh đã chọn, mở **Thao tác khác** trên thanh chọn, chọn **Xóa ảnh đã chọn** và kiểm tra số lượng trước khi xác nhận.

Để chạy bộ kiểm thử với ảnh mô phỏng và SQLite tạm, dùng `.venv/bin/python -m unittest discover -s tests -v` từ thư mục dự án sau khi cài thư viện.

[Kết quả kiểm thử bản 1.2.1 và cách chạy lại các ca trình duyệt](docs/qa/v1.2.1/README.md)

Bộ minh họa được tạo bằng AI để thử giao diện. Mô hình, danh mục và ngưỡng trong `v03/` lấy từ gói BSS-Chon-Anh-V03 do người dùng cung cấp. Dữ liệu OCR lấy từ dự án [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast).
