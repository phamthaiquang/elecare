# Đề xuất: Duyệt hồ sơ Elecare theo trạm

Bản triển khai thử và các bước chưa kiểm chứng được ghi trong [báo cáo kiểm thử](qa/workspace.md). Tiêu chí huấn luyện đã cập nhật theo [PR #15](https://github.com/phamthaiquang/elecare/pull/15).

## 1. Một màn hình làm việc theo trạm

- Danh sách hiển thị mã trạm, kỳ và phần việc còn lại. Ví dụ giả: **B.HCM00001 · Kỳ 12–1 · 24 ảnh mới · có BBBD · chưa thấy BBKK · 2 góc cần xem**.
- Mở một hồ sơ để thấy ảnh mới từ Drive hoặc nhập thủ công, hai loại biên bản và checklist cùng chỗ. Xem được ảnh gốc và PDF mà không mất ngữ cảnh; phân biệt Chờ duyệt, Đã duyệt và Cần xác nhận. Số ảnh và trạng thái tài liệu tính từ tệp đã đọc được, không tính tệp đang chờ tải.
- Chọn nhiều ảnh để đổi hạng mục trong hồ sơ hiện tại. Xem số ảnh và hạng mục đích trước khi áp dụng; hoàn tác theo lô, không xóa ảnh gốc. Hoàn tác không được ghi đè chỉnh sửa mới hơn; nếu xung đột thì báo rõ. Không gộp hồ sơ khi trùng mã nhưng khác kỳ hay khác khóa hồ sơ.

## 2. Kiểm đủ ảnh theo từng tủ và từng góc

- Tạo danh sách tủ từ số lượng người dùng xác nhận theo BBKK; có thể nhập tay nếu BBKK chưa có hoặc chưa đọc được. Tách **Tủ 1 / Tủ 2 / Tủ 3** và dùng checklist/góc theo bộ mẫu đã duyệt, không dùng tổng ảnh để đo độ đủ. Hạng mục cấp trạm chỉ hiển thị một lần.
- Tách **Có thiết bị nhưng thiếu ảnh**, **Không có tại trạm** và **Chưa xác nhận**. Thiếu ảnh không tự đổi thành không có. Hiện riêng góc đã đủ minh chứng được duyệt và góc mới có ảnh chờ kiểm tra. Không suy số tủ từ số lượng ảnh hoặc OCR chưa được xác nhận.
- Một ảnh gốc có thể được tham chiếu cho hai hạng mục nếu thật sự cho thấy cả hai (ví dụ ảnh vệ sinh thấy rõ bệ bê tông), trong cùng trạm/kỳ/lần bảo dưỡng. Không nhân tệp hay dùng ảnh tủ này làm bằng chứng cho tủ khác. Xóa liên kết hạng mục không xóa ảnh gốc.

## 3. Lưu nháp không dạy AI

Hành vi đã tái hiện ở bản PR 1.2.1 với dữ liệu giả: đổi nhãn khi chưa duyệt tạo mẫu học, sau đó ảnh tương tự ở hồ sơ khác nhận gợi ý từ mẫu đó. Không dùng nhãn nháp làm dữ liệu học.

- **Lưu nháp** cập nhật bản làm việc. **Duyệt nhãn** xác nhận hồ sơ. Cả hai giữ nguyên mẫu huấn luyện. Theo [PR #15](https://github.com/phamthaiquang/elecare/pull/15), chỉ thao tác xác nhận riêng trong **Thêm mẫu huấn luyện** mới tạo hoặc thay mẫu từ các nhãn đã duyệt.
- **Bỏ duyệt** loại mẫu khỏi gợi ý. **Gỡ mẫu khỏi AI** giữ nguyên duyệt hồ sơ. Mẫu thiếu xác nhận huấn luyện cần được cách ly, giữ lại ảnh và nhãn. Xem [kiểm thử vòng đời mẫu](qa/workspace.md).
- Gợi ý AI không được tự duyệt, tự đánh dấu đủ ảnh hoặc kích hoạt gửi.

## Nghiệm thu

- [ ] Dùng bộ giả gồm một trạm 3 tủ, 48 ảnh và 2 PDF. Mở đúng hồ sơ từ danh sách và xem được cả hai PDF. Cùng mã nhưng khác kỳ vẫn tách biệt; nhập lại không trùng như yêu cầu PR #11.
- [ ] Bố trí nhiều ảnh nhưng thiếu một góc của tủ thứ ba: ứng dụng chỉ rõ góc thiếu; thiết bị được xác nhận không có không tính thiếu. Một ảnh phù hợp có thể dùng ở hai mục với một bản gốc. Đổi hạng mục theo lô và hoàn tác được.
- [x] Lưu nháp hoặc duyệt hồ sơ không sinh mẫu. Xác nhận mẫu huấn luyện mới thêm hoặc thay mẫu. Lặp lại không tạo mẫu trùng. Bỏ duyệt loại mẫu. Mẫu cũ chưa xác minh không ảnh hưởng gợi ý.
- [ ] Kiểm thử qua giao diện Windows ở độ rộng desktop và cửa sổ hẹp, cộng kiểm thử dữ liệu cho thao tác theo lô và vòng đời mẫu học. Báo riêng phần chưa kiểm chứng với Drive thật.
- [ ] Không gọi VOMS, không tự hoàn công, không thay đổi ảnh gốc. Không thêm server, app iPhone hoặc chức năng upload VOMS vào đợt này. Không đưa dữ liệu thực địa vào repo công khai.

**Thứ tự đề xuất:** Tách và khóa việc học từ bản nháp trước; sau đó dựng màn hình hồ sơ và checklist theo tủ, cuối cùng nối nguồn Drive từ PR #11. Không cần chờ Drive để viết hoặc thử quy tắc duyệt.
