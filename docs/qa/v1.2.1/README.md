# Elecare 1.2.1 · Kết quả kiểm thử trước phát hành

Đã chạy lại các ca [#1–#8](https://github.com/phamthaiquang/elecare/issues/9) trên Linux với Chromium 156.0.8078.79, Python 3.12.14 và Tesseract 5.5.0. Mốc đối chiếu là [1.2.0](https://github.com/phamthaiquang/elecare/commit/b7f0ae80628f9f7f02453ba4591cd0130b9f7013). **Còn bước nghiệm thu trên điện thoại thật ở #9.** Chưa kiểm tra trình cài Windows hoặc kết nối VOMS trực tiếp.

## Các ca đã chạy lại

| Issue | Thao tác và kết quả |
|---|---|
| [#1](https://github.com/phamthaiquang/elecare/issues/1) | Xóa đủ khung rồi ghép lớp chữ từ ảnh 01 thành công trên 4/4 ảnh đích. Xóa một dòng trên ảnh nhỏ vẫn giữ ảnh trong nhóm có note và chặn ghép ở cả xem trước lẫn ghi. Trong lô xóa một phần trên ảnh lớn và xóa đủ trên ảnh còn lại, ứng dụng chỉ chọn lại ảnh cần xử lý tiếp. |
| [#2](https://github.com/phamthaiquang/elecare/issues/2) | Thử bỏ khung, vẽ, di chuyển, từ chối thay chữ nhập tay và trả kết quả OCR cũ sau khi đổi khung. Khoanh dòng ngày giờ trên ảnh 05, đọc lại và lưu. Cả hai chế độ ghép, sao chép và CSV đều có một dòng. Note 01 giữ nguyên bảy dòng. |
| [#3](https://github.com/phamthaiquang/elecare/issues/3) | Đối chiếu hai phiên bản ZIP trước xóa, sau xóa, sau ghép và sau khôi phục. Tệp gốc khớp từng byte. CSV bản gốc của 4/4 ảnh đích chưa lưu nội dung gốc để trống ghi chú và ghi rõ nguồn. Trường hợp đã lưu nội dung gốc cũng có kiểm thử riêng. |
| [#4](https://github.com/phamthaiquang/elecare/issues/4) | Hai tab cùng thư mục, thử đổi nhãn khi lọc 08, bỏ duyệt khi lọc đã duyệt, xuất lựa chọn và xuất toàn bộ. Cả 8/8 lần trên hai bộ ảnh đều dừng trước khi tải ZIP, trả HTTP 409 và cập nhật danh sách. Xuất lại cả hai phiên bản sau khi tải lại thành công. Kiểm thử API bao gồm cả chuyển và xóa ảnh. |
| [#5](https://github.com/phamthaiquang/elecare/issues/5) | Duyệt ảnh 02 vẫn giữ 2/3 kết quả khi tìm mã. Thử dạng có dấu chấm, không dấu chấm và phần số. Chọn tất cả và xuất theo bộ lọc đều lấy hai ảnh. Lọc chờ duyệt chỉ còn một ảnh. |
| [#6](https://github.com/phamthaiquang/elecare/issues/6) | 3/3 ảnh có mã và ngày giờ ở góc phải dưới được nhận diện và tìm đúng theo mã khi chưa đánh dấu thủ công. Ảnh đối chứng có biển chữ ở giữa vẫn ở nhóm không có note. |
| [#7](https://github.com/phamthaiquang/elecare/issues/7) | Vẽ, di chuyển bằng cảm ứng mô phỏng, xem trước ở 1×, đổi ảnh trong lô và xem ảnh gốc. Nhãn trạng thái nằm ngoài hình trên 4/4 kích thước. Bốn ảnh ghép giữ kích thước ban đầu. |
| [#8](https://github.com/phamthaiquang/elecare/issues/8) | Trên 4/4 kích thước, vùng chạm trong thanh chọn đạt tối thiểu 44 × 44 px. Cuộn đến cuối vẫn thấy trọn thẻ cuối, không tràn ngang. Xóa ảnh nằm trong **Thao tác khác** và cần xác nhận đúng số lượng. |

Các kích thước mô phỏng là 320 × 690, 360 × 800, 414 × 896 và 896 × 414 px. Kiểm tra bổ sung gồm nhập ZIP lỗi, tệp trùng, dán ảnh, kéo thả, chuyển thư mục kèm note, duyệt nhiều nhãn và khôi phục ảnh. Máy chủ xử lý đúng 116 yêu cầu trong lượt thử API, bao gồm các trường hợp cần báo lỗi.

## Đối chiếu nội bộ theo [#9](https://github.com/phamthaiquang/elecare/issues/9)

Dùng bản sao trong thư viện riêng. Nhập 100 tệp, bỏ qua một tệp trùng, xử lý 99 ảnh và kiểm tra đủ 99 bản gốc trong ZIP. Ứng dụng tự đánh dấu 84 ảnh có note, đề xuất hạng mục cho 85 ảnh, trong đó 22 ảnh có nhiều nhãn. Còn 14 ảnh chưa có nhãn. Chưa có bộ nhãn chuẩn cho toàn bộ 99 ảnh để tính độ chính xác phân loại.

| Dấu hiệu trong kết quả OCR của 99 ảnh | 1.2.0 | 1.2.1 |
|---|---:|---:|
| Có chuỗi số trong mã trạm | 65 | 71 |
| Có cặp số dạng tọa độ | 71 | 83 |
| Có chuỗi dạng giờ | 84 | 86 |

Bảng trên chỉ đếm chuỗi khớp mẫu. Để đo độ chính xác, đối chiếu riêng một ảnh nguồn và bốn ảnh đích cùng trạm với chữ đọc trực tiếp trên từng ảnh, trước khi chỉnh tay. Bỏ qua khác biệt hoa thường và khoảng trắng, giữ dấu tiếng Việt. Tính cả địa chỉ nhiều dòng là một trường.

| Trường đúng trên 5 ảnh | Ngày | Giờ | Tọa độ | Hướng | Địa chỉ | Mã trạm | Tổng |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.2.0 | 4 | 5 | 5 | 3 | 1 | 4 | 22/30 |
| 1.2.1 | 5 | 5 | 5 | 5 | 3 | 4 | 27/30 |

Hai địa chỉ thiếu dấu và một mã trạm sai một chữ cái. Cần đối chiếu nội dung trước khi ghép. Kết quả trên năm ảnh chưa đại diện cho các trạm khác.

- Cả 4/4 ảnh đích đều bị chặn ghép sau khi xóa một phần. Sau khi xóa đủ, ghép được 4/4. Kiểm tra ở 1× và 4× không thấy chữ chồng. Nền sau xóa còn vệt mờ ở vùng có dây và phản sáng.
- Bốn ảnh đích cùng kích thước với ảnh nguồn. Vùng điểm ảnh thay đổi sau ghép trùng vị trí và kích thước khung bao lớp chữ nguồn trên cả bốn ảnh.
- Đối chiếu hai nhóm ảnh và hai kỳ của cùng trạm. Tìm theo mã có hoặc không có dấu chấm đều gom đúng hai kỳ. Một ảnh được mã hóa lại và nhập sang kỳ khác nhận gợi ý từ nhãn đã sửa, vẫn ở trạng thái chờ duyệt.
- Mở tám ZIP của bốn giai đoạn. Mỗi ZIP có năm dòng phân loại, một dòng kho note và chín tệp ảnh theo nhãn. Đã đối chiếu ID, tên, nhãn, góc chụp, trạng thái, phiên bản, ghi chú và nội dung tệp. Đã xuất lại và kiểm tra thêm hai ZIP sau thử nghiệm hai tab.

## Cách chạy lại

Sau khi cài các thư viện của dự án, chạy từ thư mục gốc trên Linux.

```sh
.venv/bin/python build_release.py
.venv/bin/python manager.py verify
.venv/bin/python -m unittest discover -s tests -v
```

Kết quả gồm 25/25 kiểm thử đạt, 18/18 tệp khớp SHA-256 trong `release.json` và `frontend.zip` đọc được đầy đủ.

Nếu có Python Playwright và Chromium, chạy thêm `python tests/qa_browser.py`. Dùng biến môi trường `CHROMIUM_EXECUTABLE` để chỉ định tệp thực thi Chromium khi cần. Kịch bản tạo thư viện tạm, kiểm tra đổi khung trong lúc OCR, xác nhận sửa tay, thanh chọn và nhãn xem trước ở bốn kích thước. Các ca còn lại có thể lặp theo hướng dẫn từng issue với [11 ảnh giả lập](https://raw.githubusercontent.com/phamthaiquang/elecare/ba75bca8affb182195fa7ac9509413137d0f28ea/docs/qa/v1.2.0/mau-qa.zip).

Khi kiểm tra trên điện thoại thật, ghi tên máy, hệ điều hành, trình duyệt, số ca đạt và còn lỗi khi xoay màn hình, vẽ và di chuyển khung, đổi ảnh trong lô, phóng 4× và tải ZIP. Chỉ chia sẻ kết quả tổng hợp của bộ thực địa.
