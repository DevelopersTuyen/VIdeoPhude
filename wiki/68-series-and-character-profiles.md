# Hồ sơ bộ phim, nhân vật và từng tập

Nguồn local 2026-12-16, chưa build/push. Đây là phần lưu hồ sơ và liên kết tập phim của luồng hoạt hình,
không bổ sung model sinh nhân vật hoặc giọng diễn xuất mới.

## Cách dùng

Cập nhật giao diện: thao tác được gom vào ba bước ở `70-creation-simple-ui.md`.

1. Mở **Tạo video**, chọn chế độ **Hoạt hình 2D/3D** hoặc một mẫu nhân vật.
2. Bước **Mẫu và nhân vật** → **Bộ phim · không bắt buộc** → **Hồ sơ nhân vật…**.
   Muốn tạo bộ phim khác, chọn mục đầu **Chọn bộ phim…** rồi mở hồ sơ.
3. Tab **Bộ phim**: nhập tên, phong cách, quy tắc xuyên suốt, thời lượng mục tiêu, ngôn ngữ và mẫu mặc định.
   Mặc định là hoạt hình 3D cartoon, khung dọc 9:16, 60 giây, đối thoại nhanh/hài tình huống/triết lý vô tri.
4. Ba tab nhân vật: sửa tên, màu/ngoại hình mô tả, tính cách, cách nói, tiếng cười và câu cửa miệng; bấm **Lưu hồ sơ bộ phim**.
5. Chọn hồ sơ và bấm **Tiếp tục** để gắn hồ sơ vào tập đầu. Tập tiếp theo dùng
   **Dự án ▾ → Tạo tập mới của bộ phim**; tập được đánh số, đặt tên và lưu nháp riêng.
   Sửa tên tập, nhập kịch bản/yêu cầu của tập vào ô nội dung hiện có.
6. Bấm viết kịch bản hoặc tự dựng theo luồng hiện có; sửa cảnh, chọn giọng, xem và duyệt thành phẩm.
   Tập sau chỉ cần chọn lại bộ phim và bấm **Tạo tập mới**.

Muốn cập nhật hồ sơ video đang chỉnh, dùng **Dự án ▾ → Áp dụng hồ sơ vào tập đang mở**.
Nút này giữ cảnh/lời đã nhập, gắn hồ sơ và thiết lập của bộ phim, yêu cầu duyệt lại.
Các tập khác và video/revision đã xuất được giữ nguyên.

## Hồ sơ mẫu điền sẵn

| Đặc điểm | Vịt Báo | Heo Lươn | Chó Khịa |
| --- | --- | --- | --- |
| Ngoại hình | Vịt đỏ đen | Heo đen | Chó vàng |
| Tính cách | Sĩ diện, thích làm đại ca | Ham ăn, cơ hội, nhiều mưu | Thông minh, mỏ hỗn |
| Cách nói | Tự tin, hùng hồn | Ngây ngô, lươn lẹo | Tỉnh bơ, châm biếm |
| Tiếng cười | Há há há há! | Hề hề hề, ụt ịt! | Hơ hơ hơ! |
| Câu cửa miệng | Anh em cứ tin tao! | Thế có được ăn không? | Tao lạy hai thằng chúng mày! |

Tên bộ phim mẫu là **Bộ ba vô tri**; người dùng được sửa tên và các mô tả.
Vai trong bộ dựng vẫn là `duck`, `pig`, `dog`; tên nhân vật được ánh xạ vào vai ổn định.

## Dữ liệu và tính liên tục

- Thư viện: `cache/creative-series/<id>.json`, lưu hồ sơ và bộ đếm tập, ghi atomic.
  Chặn trùng tên bộ phim/nhân vật theo khoảng trắng/hoa thường; tên tệp chỉ dùng ID hợp lệ.
- Mỗi `CreativeProject` giữ **snapshot hồ sơ**, ID bộ phim, số tập và kịch bản riêng; mở lại không cần nhập lại.
  Hồ sơ thư viện thay đổi chỉ áp dụng cho tập mới hoặc khi người dùng bấm Áp dụng.
- Tạo tập mới giữ giọng/cấu hình âm thanh hiện tại nhưng có ID, nháp, lời và output riêng.
  Bộ đếm trong ứng dụng không tái dùng số đã cấp; nếu lưu nháp lỗi/hủy có thể có khoảng trống số tập.
  Khi tạo tập từ dự án đã nhập ở máy mới, số tiếp theo ít nhất lớn hơn số tập đang mở.
- Dự án export/import có hồ sơ nhúng trong JSON; thư viện có thể lưu lại từ snapshot của dự án được mở.
  Dự án cũ không có hồ sơ vẫn mở được, hash duyệt cũ được giữ tương thích.
- AI local nhận cấu trúc hồ sơ, số tập, phong cách, quy tắc và tên/vai ổn định; không chạy mã do AI sinh.
  Việc gửi đúng hồ sơ đã có test hợp đồng; chưa coi đây là nghiệm thu chất lượng mọi kịch bản AI.
- Kịch bản có mốc thời gian được đọc trực tiếp: bỏ nhãn tên trước lời thoại nhưng giữ nguyên lời/cười;
  ánh xạ tên nhân vật trong diễn biến vào đúng động tác. Nhãn tên trên cảnh 2D cũng lấy từ hồ sơ, escape HTML.

Ví dụ nhập một tập 60 giây:

```text
0–30s
Hành động: Vịt Báo chỉ tay, Chó Khịa ngủ.
Lời thoại: Vịt Báo: Anh em cứ tin tao! Heo Lươn: Thế có được ăn không?
30–60s
Hành động: Heo Lươn phun lửa, Chó Khịa nướng thịt.
Lời thoại: Chó Khịa: Tao lạy hai thằng chúng mày! Hơ hơ hơ!
```

Bộ đọc hiện hỗ trợ 2–8 cảnh liên tiếp, tổng 15–180 giây. Có thể chia thành 6–8 cảnh ngắn hơn trong tập 60 giây.
60 giây trong hồ sơ là **mục tiêu**; kịch bản có mốc giữ thời lượng đã ghi, còn cảnh không có thời lượng
đi theo giọng đọc. Xem thời lượng thực khi xuất.

## Giới hạn hiện tại

Ngoại hình, tính cách và cách nói là hồ sơ cho kịch bản. Bộ dựng hiện giữ ba mẫu con vật và thư viện động tác
ở `67-animated-template-library.md`; đổi mô tả không tự tạo mesh/trang phục/màu mới.
Giọng vẫn dùng chung theo âm thanh của tập, chưa gắn voice riêng theo từng vai, chưa tự diễn xuất/chèn âm cười/lip-sync.
Tiếng cười chỉ được đọc khi có trong lời thoại; câu cửa miệng không bị tự chèn vào mọi câu.
Chưa nghiệm thu phim 3D 60 giây hoặc tính nhất quán chất lượng qua nhiều tập; kiểm chứng cụ thể ở `13-validation.md`.
