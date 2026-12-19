# Đề xuất: Duyệt hồ sơ Elecare theo trạm

**Trạng thái:** Đặc tả cho Codex, chưa triển khai. Phạm vi là Elecare web trên Windows. [PR #11: Hộp ảnh Drive](https://github.com/phamthaiquang/elecare/pull/11) đặc tả đồng bộ; tài liệu này không yêu cầu viết lại phần nhập Drive. Có thể làm và kiểm thử luồng duyệt với tệp nhập thủ công trước khi nối Drive.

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

- **Lưu nháp** chỉ đổi bản làm việc, không tạo/cập nhật mẫu học. Giữ phiên bản nhãn đã duyệt trước đó tách riêng nếu vẫn được duyệt. **Duyệt nhãn** là hành động riêng, ghi mẫu từ phiên bản được duyệt, kể cả khi nhãn không đổi; thực hiện lại không tạo mẫu trùng.
- **Bỏ duyệt** loại mẫu khỏi nguồn gợi ý đang dùng. Duyệt nhãn đã sửa thay mẫu cũ, không để hai mẫu mâu thuẫn. Kiểm tra dữ liệu học hiện có: cách ly khỏi nguồn gợi ý các mẫu không truy được về nhãn đã duyệt; không xóa ảnh/nhãn người dùng. Cho biết việc xử lý chỉ mục hoặc bộ nhớ đệm để mẫu đã bỏ không tiếp tục ảnh hưởng gợi ý.
- Gợi ý AI không được tự duyệt, tự đánh dấu đủ ảnh hoặc kích hoạt gửi.

## Nghiệm thu

- [ ] Dùng bộ giả gồm một trạm 3 tủ, 48 ảnh và 2 PDF. Mở đúng hồ sơ từ danh sách và xem được cả hai PDF. Cùng mã nhưng khác kỳ vẫn tách biệt; nhập lại không trùng như yêu cầu PR #11.
- [ ] Bố trí nhiều ảnh nhưng thiếu một góc của tủ thứ ba: ứng dụng chỉ rõ góc thiếu; thiết bị được xác nhận không có không tính thiếu. Một ảnh phù hợp có thể dùng ở hai mục với một bản gốc. Đổi hạng mục theo lô và hoàn tác được.
- [ ] Lưu nháp không sinh mẫu; duyệt nhãn không đổi sinh một mẫu; duyệt lại không nhân đôi; sửa/duyệt hoặc bỏ duyệt thay đổi gợi ý đúng theo phiên bản được phép dùng. Mẫu cũ không rõ nguồn duyệt không ảnh hưởng gợi ý.
- [ ] Kiểm thử qua giao diện Windows ở độ rộng desktop và cửa sổ hẹp, cộng kiểm thử dữ liệu cho thao tác theo lô và vòng đời mẫu học. Báo riêng phần chưa kiểm chứng với Drive thật.
- [ ] Không gọi VOMS, không tự hoàn công, không thay đổi ảnh gốc. Không thêm server, app iPhone hoặc chức năng upload VOMS vào đợt này. Không đưa dữ liệu thực địa vào repo công khai.

**Thứ tự đề xuất:** Tách và khóa việc học từ bản nháp trước; sau đó dựng màn hình hồ sơ và checklist theo tủ, cuối cùng nối nguồn Drive từ PR #11. Không cần chờ Drive để viết hoặc thử quy tắc duyệt.
