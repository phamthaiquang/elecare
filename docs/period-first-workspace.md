# Đề xuất: Kho hồ sơ theo kỳ là màn hình chính

**Trạng thái:** Chỉ là đặc tả cho Codex. [PR #11](https://github.com/phamthaiquang/elecare/pull/11) mô tả nguồn Drive; [PR #12](https://github.com/phamthaiquang/elecare/pull/12) mô tả màn hình duyệt, kiểm đủ theo tủ và AI chỉ học từ nhãn đã duyệt. Luồng dưới đây quy định nơi đặt các chức năng đó, không thay thế tiêu chí của hai PR.

## 1. Kho hồ sơ: Kỳ → Trạm → Lần bảo dưỡng

- Mặc định mở kho hồ sơ, ưu tiên kỳ hiện tại, tìm theo mã trạm và lọc BSS/trạm sạc. Kỳ có tháng và năm bắt đầu/kết thúc; hỗ trợ BSS hai tháng qua năm, ví dụ 12/2026–01/2027. Mã trạm giữ tiền tố và số 0 đầu.
- Ảnh, PDF và checklist nằm trong đúng lần bảo dưỡng. Dùng ID hồ sơ ổn định; cùng mã có thể có nhiều kỳ hoặc nhiều lượt. Kỳ hồ sơ, ngày bảo dưỡng, ngày chụp và ngày nhập là các trường riêng. Không đoán kỳ từ ngày Drive nhận ảnh, không sửa ngày chụp khi bổ sung vào hồ sơ.
- Giữ nguyên album/tệp cũ. Đọc thử và hiển thị ánh xạ trước khi chuyển; bản ghi chưa rõ kỳ/lượt vào **Cần xác nhận**, không gộp tự động, không di chuyển hay xóa tệp gốc. Có kế hoạch sao lưu và thử khôi phục trên dữ liệu giả trước thay đổi cấu trúc.

## 2. Note chỉ là công cụ phụ

- Mở Note từ ảnh hoặc menu công cụ. Chọn ảnh đã có trong kho; hoặc dán ảnh từ clipboard vào bản xem trước tạm, chỉ nhập khi người dùng chọn hồ sơ đích. Có thể chọn vùng để đọc chữ, sửa nội dung ghi chú hợp lệ và lưu **mẫu Note** vào kho mẫu riêng; không nhân bản thành một kho ảnh thứ hai.
- Chọn một hoặc nhiều ảnh, lọc **Có note / Chưa có note**. Phân biệt note nằm sẵn trên ảnh gốc và lớp ghi chú của Elecare. Xem trước từng ảnh hoặc theo lô trước khi áp dụng. Thay/gỡ được lớp ghi chú Elecare, có hoàn tác theo lô. Không tẩy chữ gốc, ghi đè ảnh hoặc sửa metadata gốc.
- Mẫu dùng lại cho bố cục và nội dung ghi chú; không lấy ngày giờ chụp/GPS/mã trạm từ ảnh nguồn để trình bày như thông tin của ảnh đích. Thông tin bổ sung phải hiện là ghi chú; giữ nguồn gốc và thời điểm chụp thực tế, kể cả khi xuất.

## 3. Không có màn hình Phân loại độc lập

- Bỏ mục điều hướng **Phân loại**, không xóa nhãn hay công cụ phân loại. Huấn luyện nằm trong menu chuột phải của thư mục, tên **Thêm mẫu huấn luyện**, có lối vào tương đương từ nút menu để dùng bằng bàn phím hoặc cảm ứng. Mở danh sách từng ảnh và nhãn đề xuất; không huấn luyện ngay khi chọn thư mục, không suy nhãn từ tên thư mục. Áp dụng vòng đời mẫu đã duyệt ở PR #12; giữ nguồn ảnh và các trạm kiểm thử độc lập với tập huấn luyện.
- Hằng ngày dùng **Hồ sơ → Chuẩn bị gửi**. Tự gợi ý theo checklist, nhóm theo từng tủ, đưa lên đầu ảnh chưa chắc hoặc mục/góc thiếu; giữ lựa chọn đã sửa tay. Hiển thị mã trạm, kỳ, lượt và mã phiếu đã xác nhận trước bước gửi. Người dùng duyệt ảnh/PDF và bấm gửi riêng. Không thay dữ liệu gốc, không tự tick, không tự Hoàn công.
- Đợt thay bố cục chỉ cần xem trước/gói hồ sơ hoặc dùng VOMS giả lập. Không gọi hay upload thật lên VOMS; phần nối VOMS có nghiệm thu riêng.

## Nghiệm thu

- [ ] Một mã có hai kỳ và một kỳ có hai lượt: vẫn mở, nhập và lọc đúng hồ sơ; kỳ qua năm hiển thị đúng. Ảnh chụp bổ sung giữ đúng metadata thực, hồ sơ chưa rõ không bị gán bừa.
- [ ] Chọn ảnh trong kho và dán ảnh ngoài đều mở được Note; lọc được có/chưa có note; cập nhật lô có xem trước và hoàn tác. Kiểm tra ảnh gốc và metadata không đổi; không sửa nhãn/mẫu ngoài ý muốn.
- [ ] Không còn tab Phân loại. Menu thư mục mở bước duyệt mẫu; lưu nháp không sinh mẫu, duyệt mới có, bỏ duyệt loại khỏi gợi ý. Chuẩn bị gửi tự gợi ý nhưng không gửi gì thật.
- [ ] Không phát sinh bản sao ảnh gốc nếu một ảnh cùng lượt được tham chiếu ở hai mục có chứng cứ phù hợp. Kiểm thử trên dữ liệu giả gồm 3 tủ, 48 ảnh và 2 PDF; không đưa ảnh thực địa hay thông tin truy cập vào repo công khai.

**Thứ tự:** Giữ an toàn dữ liệu cũ, dựng kho theo kỳ và hồ sơ; sau đó tách Note; cuối cùng chuyển Phân loại vào bước Chuẩn bị gửi và đặt huấn luyện vào menu ngữ cảnh. Nối Drive theo PR #11, không bắt luồng duyệt phụ thuộc vào một lần đồng bộ thành công.
