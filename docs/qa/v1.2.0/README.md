# Elecare v1.2.0 · Kiểm thử thao tác với ảnh BSS

**Đề nghị xử lý bốn lỗi P1 trước khi phát hành bản tiếp theo.** Ở luồng chuẩn, lấy note của ảnh 01, xóa note trên 02–05 và ghép lại đều thực hiện được. Nếu chỉ xóa dòng đầu, ảnh nhỏ có thể nhận hai lớp chữ và vẫn xuất được. Khi xuất ảnh gốc, CSV lại mang thông tin của bản ghép.

[Danh sách việc cần làm](https://github.com/phamthaiquang/elecare/issues) · [Tải 11 ảnh giả lập](https://raw.githubusercontent.com/phamthaiquang/elecare/ba75bca8affb182195fa7ac9509413137d0f28ea/docs/qa/v1.2.0/mau-qa.zip) · [46 ảnh chụp giao diện](./screens/) · [CSV, ZIP và PNG đối chứng](./evidence/)

| Ghép sau khi xóa đủ khung | Ghép sau khi xóa một dòng, phóng 4× |
|---|---|
| ![Ghép đủ ở góc trên bên phải](screens/11-truoc.png) | ![Tọa độ và hướng bị chồng](screens/28-scroll.png) |
| [PNG 05 đã ghép](evidence/note-05.png) | [PNG 05 có chữ chồng](evidence/note-double.png) |

## Thứ tự xử lý

Mỗi liên kết mở một đầu việc có thao tác tái hiện và tiêu chí nghiệm thu. P1 có thể gây sai nội dung ảnh hoặc dữ liệu bàn giao. P2 ảnh hưởng khả năng tìm và kiểm tra ảnh. P3 là đề xuất cải thiện thao tác.

| Ưu tiên | Công việc trên GitHub | Dấu hiệu để kiểm tra lại |
|---|---|---|
| P1 | [#1 · Kiểm tra chữ còn sót sau khi xóa](https://github.com/phamthaiquang/elecare/issues/1) | Ảnh 05 chồng chữ. Ảnh 02 báo sạch rồi bị chặn. |
| P1 | [#2 · Đồng bộ nội dung OCR với vùng khoanh](https://github.com/phamthaiquang/elecare/issues/2) | Khoanh một dòng nhưng kho lưu bảy dòng. |
| P1 | [#3 · Ghép đúng CSV với phiên bản ảnh](https://github.com/phamthaiquang/elecare/issues/3) | 4/4 ảnh gốc có ngày giờ và tọa độ trong CSV của bản sửa. |
| P1 | [#4 · Kiểm tra thay đổi ở tab khác trước khi xuất](https://github.com/phamthaiquang/elecare/issues/4) | Đang lọc 08 nhưng xuất 04. Đang lọc đã duyệt nhưng ZIP có ảnh chờ duyệt. |
| P2 | [#5 · Giữ kết quả tìm theo mã sau khi duyệt](https://github.com/phamthaiquang/elecare/issues/5) | Kết quả giảm 2/3 → 1/3. Gõ lại được 2/3. |
| P2 | [#6 · Nhận diện note góc phải dưới](https://github.com/phamthaiquang/elecare/issues/6) | Bỏ sót 3/3 mẫu chữ trắng hai dòng. |
| P2 | [#7 · Đưa nhãn xem trước ra khỏi vùng chữ](https://github.com/phamthaiquang/elecare/issues/7) | Nhãn che dòng đầu trên cả màn hình dọc và ngang. |
| P3 | [#8 · Tách nút xóa ảnh khỏi nút xuất](https://github.com/phamthaiquang/elecare/issues/8) | Dọc thừa một hàng, ngang hai nút nhỏ sát nhau. |

## Hành trình kiểm thử

Giải nén bộ mẫu và tạo thư mục trống riêng cho từng phép thử. Dùng năm tệp `kiem-tra-01.png` đến `kiem-tra-05.png` cho luồng Note. Với ảnh thật, giữ dữ liệu trong thư viện thử nội bộ.

| Bước | Kết quả | Quan sát trực tiếp |
|---|---|---|
| 1. Nhập và dán ảnh | Đạt, có lưu ý | [Chọn năm ảnh](screens/02-nhap.png) → [thư viện nhận đủ](screens/03-anh.png). Ctrl+V thêm ảnh. ZIP thử có hai ảnh hợp lệ, một tệp trùng bị bỏ qua và một JPG hỏng được báo riêng. Hai PNG cùng điểm ảnh nhưng khác cách mã hóa vẫn có thể cùng xuất hiện. |
| 2. Quản lý trạm | Đạt | Tạo, đổi tên, chuyển ảnh kèm note, chặn chuyển trùng. [Tìm 00042](screens/40-stations.png) gom hai kỳ T11 và T12, số lượng từng kỳ tách riêng. |
| 3. Lấy note | Một phần | [Ảnh 01](screens/04-lay-note.png) và [ảnh 05](screens/05-small.png) đúng ngày giờ, tọa độ và mã trạm trên bộ thử. Ở 01, “Minh Họa” thành “Minh Hoa”, “Thành Phố” thành “Thanh Phố”. [Nhập cố ý dữ liệu sai](screens/06-canh-bao.png) có cảnh báo ngày, giờ, GPS, mã. |
| 4. Chỉnh vùng và lưu | Lỗi #2 | [Đọc lại vùng một dòng](screens/34-crop.png) trả đúng dòng ngày giờ. [Đổi khung](screens/17-select.png) rồi lưu ngay giữ [bảy dòng cũ](screens/18-kho.png). |
| 5. Xóa và ghép bốn ảnh | Một phần | [Chặn khi còn note](screens/07-chan.png) → [xem trước xóa](screens/08-xoa.png) → [4 ảnh không note](screens/09-da-xoa.png) → [chọn nét gốc](screens/10-ghep.png) → [5 ảnh có note, gồm cả 01](screens/12-sau.png). Nền ước tính có vết mờ. Lỗi #1 xuất hiện khi chỉ xóa một phần. |
| 6. Phân loại và học từ sửa nhãn | Đạt trên cặp mẫu | Sửa `cabinet.png` sang 08C và 12A, lưu và duyệt. Nhập `cabinet2.png` đã đổi độ sáng ở trạm khác. [Gợi ý đã học](screens/c05-learned.png) giữ hai nhãn, ảnh mới vẫn chờ duyệt. Chưa đo độ chính xác trên ảnh hiện trường. |
| 7. Tìm, lọc và dùng bàn phím | Một phần | [Kho note](screens/16-kho.png) tìm mã có hoặc không có dấu chấm ra cùng mục. [Lọc chờ duyệt](screens/33-pending.png) đúng 2/3. Ảnh sau giữ công cụ Note. Esc rồi Tab tiếp tục trong thẻ ảnh. Lỗi #5 và #6 ảnh hưởng tìm qua OCR. |
| 8. Xuất ZIP | Một phần | [Chỉ xuất ảnh đã duyệt](screens/c04-export.png) loại ảnh nháp, giữ một dòng CSV và hai tệp theo hai nhãn trong [ZIP](evidence/approved.zip). [Ảnh gốc](screens/13-xuat-goc.png) giữ đúng từng byte, nhưng sai note trong CSV (#3). Hai tab có thể cho kết quả sai bộ lọc (#4). |
| 9. Thao tác di động | Một phần | Không tràn ngang ở [320](screens/41-320.png), 360, [414](screens/42-414.png) và 896 px trên các màn hình đã thử. Xóa và ghép hai ảnh minh họa bằng cảm ứng thành công ở 360 và 896 px. Còn điểm vướng #7 và #8. |

## Vị trí và kích thước nét chữ gốc

Chọn **Nét chữ gốc** và giữ tùy chọn **Giữ tỷ lệ nét chữ trong khung**. Đo hình chữ nhật bao các điểm sáng trong 35% phía trên ảnh xuất, với cả ba kênh RGB lớn hơn 150. Phép đo này chỉ phù hợp với nền màu của bộ mẫu. Lề trên và chiều cao tính theo chiều cao ảnh, lề phải và chiều rộng tính theo chiều rộng ảnh.

| Ảnh | Kích thước | Lề trên | Lề phải | Rộng | Cao |
|---|---|---|---|---|---|
| 01 nguồn | 1152 × 2048 | 1,71% | 2,26% | 40,71% | 16,60% |
| 02 | 1368 × 1824 | 1,70% | 1,97% | 30,48% | 16,61% |
| 03 | 1026 × 1368 | 1,75% | 1,95% | 30,31% | 16,52% |
| 04 | 684 × 912 | 1,75% | 2,19% | 30,26% | 16,56% |
| 05 | 456 × 608 | 1,81% | 1,97% | 30,48% | 16,61% |

Góc trên phải và chiều cao tương đối gần với nguồn. Khi chuyển từ ảnh 9∶16 sang 3∶4, chiều rộng tương đối giảm từ 40,71% xuống khoảng 30,3–30,5% vì nét chữ giữ nguyên tỷ lệ. Hãy đối chiếu cả khung chọn lẫn nét chữ thực tế khi nghiệm thu.

## Đối chiếu nhanh

| Thư viện báo đã xóa, ảnh vẫn còn chữ | Khi ghép, hệ thống chặn vì còn chữ |
|---|---|
| ![Còn tọa độ](screens/24-incomplete.png) | ![Bị chặn](screens/25-final.png) |

| Khung chỉ có ngày giờ | Kho note vẫn có bảy dòng |
|---|---|
| ![Vùng một dòng](screens/17-select.png) | ![Kho lưu nội dung cũ](screens/18-kho.png) |

| Trước duyệt | Sau duyệt | Gõ lại cùng mã |
|---|---|---|
| ![2 trên 3](screens/30-before.png) | ![1 trên 3](screens/31-approved.png) | ![2 trên 3 sau khi tìm lại](screens/32-retype.png) |

| Cảm ứng 360 × 800 | Xoay ngang 896 × 414 |
|---|---|
| ![Nhãn đè lên dòng đầu](screens/360-touch-preview.png) | ![Chữ bị che khi xoay ngang](screens/896-touch-preview.png) |

## Phạm vi và nghiệm thu

Đã dùng trình duyệt Chromium trên Linux với giao diện và máy chủ Elecare [b7f0ae8](https://github.com/phamthaiquang/elecare/commit/b7f0ae80628f9f7f02453ba4591cd0130b9f7013). Màn hình máy tính từ 1260 × 820 đến 1440 × 940. Màn hình di động được mô phỏng. Dữ liệu gồm ảnh minh họa đi kèm, ảnh giả lập và tệp thử nhập lỗi trong các thư viện tách biệt. Các mốc thời gian, mã và tọa độ trên ảnh giả lập chỉ phục vụ kiểm thử.

Chưa xác minh trên ảnh hiện trường, điện thoại vật lý, trình cài đặt và cập nhật Windows hoặc trên hệ thống VOMS trực tiếp. Trước khi đóng nhóm P1, chạy lại ca một ảnh nguồn và bốn ảnh đích, thử cả xóa hết và xóa một dòng, mở cả hai bản ZIP và kiểm tra từng dòng CSV. Đối chiếu trên bộ thực địa nội bộ và chỉ đính kèm số liệu hoặc ảnh đã ẩn dữ liệu riêng tư.

