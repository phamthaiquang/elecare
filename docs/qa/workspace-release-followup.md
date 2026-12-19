# QA độc lập: việc cần chốt trước khi phát hành kho hồ sơ

**Phạm vi:** Bản triển khai [PR #14](https://github.com/phamthaiquang/elecare/pull/14), commit đã kiểm thử [`1f51d47`](https://github.com/phamthaiquang/elecare/commit/1f51d47dad656dbc14cccbd8e6bb5dcb712d9935). Tài liệu này không sửa mã ứng dụng và không phát hành.

Đã chạy lại trên Linux với dữ liệu giả: build TypeScript/Vite, **37/37 kiểm thử Python**, hai luồng Chromium 158, gói thử mới được tạo trong bản sao riêng và xác minh đủ 20 tệp. Mẫu 48 ảnh, 2 PDF, 3 tủ, hai kỳ và hai lượt chạy qua giao diện; phát hiện đúng góc 08C còn thiếu ở tủ 3. Không dùng Drive thật, dữ liệu thật hay VOMS.

## 1. Tách duyệt hồ sơ khỏi việc học của AI

**Hiện tại:** `src/Editor.tsx` gửi cùng thao tác duyệt từ luồng **Chuẩn bị gửi** và luồng huấn luyện. `review.py` gọi `learn` khi duyệt nhãn trong hồ sơ không phải demo. Lưu nháp đã không tạo mẫu, nhưng duyệt ảnh để báo cáo vẫn làm thay đổi nguồn gợi ý.

**Đề xuất cần triển khai:** Duyệt ảnh để gửi chỉ lưu phiên bản nhãn được xác nhận cho hồ sơ. **Thêm mẫu huấn luyện** từ menu thư mục cho phép xác nhận riêng nhãn nào được đưa vào nguồn gợi ý. Không tạo hai mẫu cùng ảnh. Sửa nháp không làm thay đổi mẫu đang hoạt động; bỏ duyệt ảnh phải loại mẫu liên quan khỏi nguồn gợi ý. Mẫu cũ chưa xác minh tiếp tục cách ly, không xóa ảnh hay bản nhãn.

- [ ] Với DB tạm, mở **Chuẩn bị gửi**, gán hạng mục hợp lệ rồi **Duyệt nhãn** cho một ảnh: ảnh hiện là đã duyệt trong hồ sơ, số mẫu học không tăng.
- [ ] Từ menu thư mục, thêm chính ảnh đó làm mẫu: số mẫu tăng một, thao tác lặp không tạo mẫu trùng. Nhãn mới chỉ thay mẫu khi được xác nhận huấn luyện. Bỏ duyệt loại mẫu khỏi gợi ý mới.

## 2. Đóng gói và nghiệm thu Windows/Drive trước khi cập nhật

**Hiện tại:** Gói cập nhật GitHub còn ở 1.2.1. Tại commit đã kiểm thử, `frontend.zip` và `release.json` trong repo chưa phải gói của tính năng mới; danh sách cũ không có `review.py` và `inbox.py`. Build lại trong bản sao hoạt động nhưng chưa phải bản phát hành mà người dùng có thể cập nhật.

- [ ] Trên Windows thử Google Drive for desktop ở chế độ Stream với thư mục riêng: 48 ảnh + 2 PDF; tắt/mở máy, ngắt mạng khi tải rồi nối lại. So khớp đủ tệp, mở được PDF, không nhập trùng, không thay nguồn Drive.
- [ ] Đặt SQLite ngoài Drive. Kiểm tra trước nâng cấp có bản sao mở được, sau nâng cấp giữ hồ sơ/ảnh gốc, và bản cũ đọc được bản sao trước nâng cấp độc lập. Không dùng thư viện thật làm nơi thử đầu tiên.
- [ ] Sau khi hai mục trên đạt, mới đặt số phiên bản mới, tạo lại `frontend.zip` và `release.json`, chạy `manager.py verify` và xác minh gói có cả hai module mới. Thử đường cập nhật từ 1.2.1 trên thư viện Windows thử. Chỉ tạo tag/cập nhật kênh phát hành khi được yêu cầu.
- [ ] **Chuẩn bị gửi** vẫn là xem trước; không upload thật, không bấm Hoàn công.
