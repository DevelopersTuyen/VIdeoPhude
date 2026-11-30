# Ngôn ngữ giao diện

## Hành vi

- Chỉ hỗ trợ **Tiếng Việt** (`vi`) và **English** (`en`). Mặc định `vi`.
- Bộ chọn nằm ở góc trên bên phải, dùng được từ cả 7 bước của workflow hiện tại.
- Đổi ngay sidebar, tiêu đề cửa sổ/màn hình, mô tả, nút, placeholder và thanh trạng thái.
- Không tạo lại widget khi đổi ngôn ngữ: giữ trang đang xem và dữ liệu đang nhập.
- Tên sản phẩm Video AI Studio và hai tên ngôn ngữ giữ nguyên.
- Đây là ngôn ngữ hiển thị của app. Ngôn ngữ nguồn/đích của video không thay đổi.

## Lưu tùy chọn

`MainWindow` đọc/ghi key `ui/language` qua `QSettings("VideoPhuDe", "Video AI Studio")`.
Qt lưu theo tài khoản người dùng trên máy; Windows dùng nơi lưu settings native.
Tùy chọn này độc lập với `config.json` và parser cấu hình pipeline.

Thiếu hoặc không nhận ra giá trị đã lưu thì dùng tiếng Việt. Khi không ghi được settings,
giao diện vẫn đổi ngôn ngữ và hiện thông báo chưa lưu được lựa chọn bằng ngôn ngữ vừa chọn.

## Thêm chuỗi khi phát triển màn hình

1. Đặt một key ổn định trong `code/src/video_ai_studio/ui/i18n.py`, bổ sung cả `vi` và `en`.
2. Dùng key làm định danh; không so sánh tên màn hình đã dịch để quyết định logic.
3. Đăng ký setter text/placeholder/accessibility trong `_text_bindings` của khung hiện tại.
4. Với widget phức tạp sau này, cung cấp hàm cập nhật bản dịch tại chỗ tương đương.
5. Nội dung người dùng hoặc phụ đề là dữ liệu; không đưa vào catalog chuỗi UI.

Danh sách `STEPS` chứa ID ổn định, còn `_retranslate_ui()` cập nhật text trên widget có sẵn,
cả combobox options và tiêu đề editor. Tiến độ/log giữ theo message key để đổi ngôn ngữ tại chỗ.
Không cần tải model hoặc gọi dịch vụ mạng để đổi ngôn ngữ.

## Kiểm chứng phù hợp

Smoke check dùng `QSettings` INI trong thư mục tạm để không đổi tùy chọn thật của người dùng:

- Chọn English/Tiếng Việt từ combobox, kiểm tra sidebar, options, progress và editor.
- Giữ tham chiếu widget, trang hiện tại và dữ liệu khi đổi qua lại nhiều lần.
- Tạo cửa sổ mới với cùng settings, kiểm tra ngôn ngữ đã lưu được khôi phục.
- Settings có giá trị ngôn ngữ lạ hoặc sai kiểu phải dùng tiếng Việt.
- Catalog hai ngôn ngữ có đủ cùng tập key; cấu hình đích phụ đề không bị sửa.

Kết quả chạy thực tế ghi tại [trang trạng thái](10-status.md).
