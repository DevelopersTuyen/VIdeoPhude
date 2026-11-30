# Giao diện và tương tác

Màu sắc tham khảo [`download.svg`](../Ảnh%20giao%20diện/download.svg).
Bố cục đã đổi theo yêu cầu người dùng: **sidebar tiến độ tác vụ** thay cho menu 8 module.
Quy trình đầy đủ ở [URL workflow](12-url-workflow.md).

## Bố cục hiện tại

- Header: Video AI Studio, bộ chọn Tiếng Việt/English.
- Header hiện có thêm Lịch sử và Cài đặt AI; ô nguồn có Chọn tệp để nạp video local.
- Sidebar: 7 bước, số thứ tự, icon trạng thái và màu tương ứng.
- Vùng chính: link video luôn thấy được; thông tin video, lỗi và panel theo bước hiện tại.
- Thanh trạng thái: thao tác đang chạy, kết quả hoặc nguyên nhân dừng.

## Các bước

| Bước | Hành vi |
| --- | --- |
| 1. Link video | Tự nhận diện sau debounce 700 ms; chưa tải toàn video |
| 2. Chọn cách xử lý | Tải, phụ đề gốc hoặc dịch; ngôn ngữ đích; model; có xuất MP4 |
| 3. Tải video | Tiến độ từ yt-dlp, không dùng đồng hồ giả |
| 4. Nhận dạng lời nói | Chuẩn bị model rồi transcribe; tiến độ từ timestamp khi có |
| 5. Dịch phụ đề | Ollama local, tiến độ theo số segment đã dịch |
| 6. Tạo phụ đề / xuất | SRT/JSON; MP4 nếu được chọn; indeterminate khi chưa có phần trăm thật |
| 7. Hoàn thành & chỉnh sửa | Bảng thời gian/lời gốc/phụ đề; lưu; mở video/thư mục; video mới |

Chỉ bước đã tới mới chọn được. Bước bỏ qua theo tùy chọn hiện rõ trạng thái skipped.
Khi chạy, ô link và tùy chọn bị khóa; vẫn đổi ngôn ngữ UI được. Lỗi/hủy dừng ở đúng bước,
không chuyển sang hoàn thành giả. Trong lúc bận có nút Dừng xử lý.

## Panel tùy chọn

Panel tự hiện khi metadata thật trả về. Link sai chỉ hiển thị lỗi; không tạo metadata mẫu.
Người dùng chọn một lần rồi bấm Bắt đầu tự động. Không yêu cầu bấm tiếp giữa các stage.
Chọn chỉ tải thì vô hiệu hóa model/ngôn ngữ/embedding. Chọn phụ đề gốc bỏ qua bước dịch.

## Editor

Start/end tính bằng giây; cột lời gốc chỉ đọc, cột phụ đề được sửa. Kiểm tra số hữu hạn,
start không âm, end > start và văn bản không trống. Lưu cập nhật SRT/JSON; nếu có MP4,
chạy lại riêng bước xuất từ video đã tải. Đã có thêm/xóa dòng, tự lưu bản nháp và player
phát/tạm dừng/seek với caption từ bảng. Chưa có timeline đồ họa.

## Bản địa hóa

Tất cả nhãn, tùy chọn, thông báo tiến độ/lỗi được lấy từ catalog `ui/i18n.py`.
Đổi VI/EN giữ widget, lựa chọn, job và nội dung editor. Tên video, lời gốc và phụ đề là dữ liệu,
không tự dịch theo ngôn ngữ UI. Ngôn ngữ đích video là tùy chọn độc lập.
