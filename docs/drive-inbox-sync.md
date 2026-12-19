# Đề xuất: Hộp ảnh Drive cho Elecare

Bản triển khai thử và các bước chưa kiểm chứng được ghi trong [báo cáo kiểm thử](qa/workspace.md). Các tiêu chí bên dưới là đặc tả ban đầu.

## Mục tiêu

Kỹ thuật viên chụp ảnh và scan PDF tại trạm. Khi về nhà, mở Elecare trên Windows để thấy ảnh và biên bản đúng hồ sơ, không phải tải từng tệp từ Drive hay để laptop chạy cả ngày. Giữ quy trình duyệt trước khi gửi VOMS.

## Luồng và phạm vi

1. **Giai đoạn 1 – Hộp ảnh Drive trên Elecare web.** Người dùng chọn một thư mục nhận riêng trên Google Drive for desktop (chế độ stream) hoặc thư mục thường để kiểm thử. Người dùng tự đưa ảnh và PDF vào Drive. Elecare trên Windows đọc một chiều khi mở ứng dụng và quét định kỳ trong khi chạy. Có thể quét lại thủ công khi gặp sự cố. Không cần mở cổng, triển khai công khai hay thuê máy chủ. Giai đoạn này không gọi VOMS, nhận phiếu, đánh dấu hạng mục, tải tệp lên VOMS hay thực hiện Hoàn công.
2. **Giai đoạn 2 – Tích hợp VOMS.** Sau khi quy trình nhập và duyệt hồ sơ trên Elecare ổn định, ưu tiên tích hợp VOMS ngay trên Windows. Chỉ gửi ảnh và biên bản đã được người dùng duyệt đúng trạm và kỳ. Việc quét Drive không tự kích hoạt gửi hồ sơ. Hai giai đoạn đầu có thể hoàn thành độc lập với app iPhone.
3. **Giai đoạn 3 – App iPhone riêng.** Phát triển sau khi hoàn thành tích hợp VOMS. Kỹ thuật viên chọn trạm và kỳ một lần, sau đó chụp ảnh, scan A4 (xem lại và lưu PDF nhiều trang) hoặc mở Google Maps từ tọa độ đã xác minh. Khi mất mạng, app xếp tệp vào hàng đợi trên máy. Khi có mạng, app dùng OAuth để gửi tệp đến thư mục Drive đã cấp quyền và tiếp tục lượt tải dở khi có thể. Hiển thị trạng thái từng tệp và cho phép thử lại. Kiểm thử gửi nền trên iPhone thật. Không bảo đảm gửi tệp khi người dùng buộc đóng app.

## Màn hình Hộp ảnh Drive

- Một hàng cho mỗi **mã trạm + kỳ**, có số ảnh mới, số đã nhập, số đang chờ và trạng thái BBBD/BBKK độc lập. Ví dụ dữ liệu giả: `Elecare Inbox/B.HCM00001_2026-12_2027-01/`.
- Có ảnh thu nhỏ, xem PDF và bộ lọc **Mới / Đã nhập / Cần xác nhận / Cần thử lại**. Hồ sơ khớp duy nhất được tự nhập vào **Chờ duyệt**; người dùng vẫn có thể tắt tự nhập và duyệt trước. Lỗi một tệp không chặn các tệp khác.
- Dùng mã trạm đầy đủ (giữ tiền tố loại trạm và số 0 đầu), kỳ gồm năm, và khóa hồ sơ nội bộ. Nếu một mã/kỳ khớp nhiều hồ sơ, không chọn hồ sơ đầu tiên; yêu cầu người dùng chọn, lưu ánh xạ và hiển thị hồ sơ đích. Thiếu mã/kỳ hoặc không tìm thấy hồ sơ thì để **Cần xác nhận**. Không suy kỳ từ thời điểm Drive tải tệp.
- BBBD/BBKK có thể dùng tên hoặc dữ liệu khai báo làm gợi ý; không xác nhận loại tài liệu nếu không rõ. “Chưa có BBKK” khác “không áp dụng”. Không suy đoán hạng mục, tọa độ, thời gian chụp hay trạng thái VOMS. AI nếu bổ sung sau chỉ gợi ý.

## An toàn dữ liệu và phục hồi

- Chỉ đọc thư mục được người dùng chọn; không nhận đường dẫn tùy ý từ frontend, không đi theo shortcut/symlink ra khỏi thư mục, không tải cả Drive. Không công khai thư mục hay lưu token trong repo.
- Giữ nguyên ảnh/PDF nguồn, EXIF và dữ liệu gốc. File Drive chưa đọc được, đang thay đổi hoặc chưa tải đủ phải **Chờ tải / Thử lại**, không được ghi là đã nhập. Kiểm tra định dạng và đọc được toàn bộ trước khi báo thành công.
- Chống trùng theo SHA-256 của nội dung gốc trong cùng hồ sơ, không theo tên. Nếu cùng nội dung được gán sang trạm/kỳ khác thì cảnh báo để kiểm tra, không tự gán. Dùng nhật ký nhập bền vững, có trạng thái từng tệp: ghi vào vùng tạm, xác minh, lưu vào kho Elecare và ghi nhận hồ sơ trước khi báo thành công. Sau lỗi hoặc restart, dọn bản dở an toàn và thử lại mà không tạo bản trùng.
- Giữ SQLite và dữ liệu đang chỉnh sửa trên ổ cục bộ, không đặt database trong thư mục đồng bộ Drive. Không tự di chuyển, đổi tên hay xóa tệp Drive; việc dọn bộ nhớ iPhone là tính năng riêng, chỉ dọn bản tạm sau khi xác minh bản sao từ xa. Khi mất kết nối Drive, giữ nguyên hồ sơ đã nhập.
- Kiểm thử với dữ liệu giả: không commit hình thực địa, tài liệu nội bộ, token, ảnh ví dụ thật hoặc thông tin đăng nhập.

## Tiêu chí nghiệm thu giai đoạn 1

- [ ] Thử một trạm với 48 ảnh và 2 PDF; laptop tắt lúc ảnh được thêm vào nguồn. Bật lại và mở app: thấy đủ 48 ảnh và 2 PDF ở **Chờ duyệt**, có thể mở được; Drive không đổi.
- [ ] Thử mất mạng, Drive chưa sẵn sàng, tệp chưa đủ và restart giữa lúc nhập. Các tệp đã xác minh giữ nguyên; phần chưa hoàn tất được xử lý tiếp, không báo thành công sớm.
- [ ] Đổi tên ảnh đã nhập không sinh bản trùng; tệp trùng tên nhưng nội dung khác không bị bỏ sót. Hai kỳ cùng mã và hai hồ sơ cùng kỳ không được gán nhầm.
- [ ] Giao diện phân biệt ảnh mới/đã nhập/chờ/lỗi, giữ nguyên chỉnh sửa thủ công và hiển thị tình trạng BBBD/BBKK. Kiểm thử bằng trình duyệt và một lượt với Drive for desktop thật trên Windows; ghi rõ phần chưa kiểm chứng.
- [ ] Xác minh quét Drive không gọi VOMS và không xóa tệp nguồn. Báo cáo kết quả từng ca và lỗi còn lại. Chưa phát hành tự động.

Tham khảo: [Google Drive for desktop](https://support.google.com/drive/answer/13401938), [Drive API: tải lên tiếp nối](https://developers.google.com/workspace/drive/api/guides/manage-uploads?hl=vi), [Apple: chuyển tệp nền](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29).
