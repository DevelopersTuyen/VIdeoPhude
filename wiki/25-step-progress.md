# Phần trăm và đồng hồ từng bước

EXE 0.4.2 đã build/kiểm tra/cập nhật. Sidebar 7 bước, dòng dưới thanh tiến độ và danh sách Tác vụ có số liệu theo video.

- Chờ bắt đầu: `0%`. Khi bước bắt đầu: tối thiểu `1%`, đồng hồ `mm:ss` hoặc `hh:mm:ss`.
- Đang chạy: phần trăm, **Đã chạy**, **Còn lại khoảng** khi đã quan sát đủ tiến độ.
- Hoàn tất: `100%` và thời gian xử lý; không tiếp tục cộng sau khi xong.
- Chờ tài nguyên: có nhãn riêng và ngừng cộng thời gian xử lý. Tạm dừng/lỗi cũng giữ số đã chạy.
- Bỏ qua: hiện **Bỏ qua**, không giả là đã chạy đủ 100%.
- Chưa có tiến độ đo được: giữ % đã biết và hiện **đang ước tính**; không tự tăng % theo đồng hồ.

Thanh lớn thể hiện **bước đang xử lý**, không phải tổng % toàn video.
Nguồn video được tính từ lúc worker nhận diện bắt đầu. Thời gian người dùng chọn tùy chọn/chỉnh sửa
không tính vào thời gian xử lý. Đổi ngôn ngữ VI/EN hoặc xem video khác không khởi động lại đồng hồ.

## Dữ liệu tiến độ

Tải/copy: tiến độ byte yt-dlp/Python; nhận dạng: mốc thời gian Whisper đã xử lý;
dịch: số dòng/nhóm đã dịch xong. Lúc nạp model/chờ phản hồi chưa có số đo, % được giữ lại.
Thời gian còn lại lấy tốc độ % quan sát được trong chính bước đó, loại thời gian chờ tài nguyên.
Đây là ước tính có thể thay đổi theo mạng, model, bộ nhớ, retry và nội dung; chưa đo độ chính xác ETA
trên tập video dài hoặc nhiều loại máy. Không có ước tính cho bước chưa chạy.

Bước tạo/xuất gồm ghi SRT/JSON (5%), các phần thực sự được chọn (tạo giọng, gắn phụ đề, trộn âm thanh)
chia đều 94% tiếp theo; 1% cuối dành hoàn tất. Đây là phần trăm công việc theo pha, không phải phần trăm thời gian.
Tạo giọng chia 70% tổng hợp nhóm và 30% ghép/căn nhịp; FFmpeg báo `out_time_us` so với thời lượng video.
Phần trăm không giảm khi chuyển pha/retry, tối đa 99% cho tới khi bước hoàn thành. Bước xuất chỉ báo 100%
sau khi revision và manifest đã ghi thành công.

`services/progress.py` không phụ thuộc Qt; dùng đồng hồ monotonic, mỗi tác vụ có tracker riêng.
Qt timer 500 ms cập nhật thời gian tại chỗ; danh sách Tác vụ cập nhật mỗi giây.
FFmpeg có reader stdout riêng vì `communicate()` trên Windows không trả stdout từng phần trước EOF;
reader đẩy số đo vào queue, callback chạy trong worker xuất. Hủy vẫn terminate/kill và chờ dọn reader.
Không chạy FFmpeg, đọc media hoặc request mạng trong Qt timer/main thread.

## Lưu và kiểm chứng

Thời gian nhận diện nguồn/preflight và các bước hoàn tất được lưu trong `job.json/timings`.
Mở lịch sử hiển thị thời gian đã lưu; job cũ thiếu dữ liệu dùng `—`. Xuất lại khởi động đồng hồ mới
cho bước xuất, giữ thời gian các bước trước. Tiếp tục tác vụ có thể dùng checkpoint và thời gian hoàn tất
đã lưu; không cộng khoảng thời gian ứng dụng đóng/tạm dừng vào thời gian xử lý.
Ở bản 0.4.2 phần trăm và đồng hồ đang chạy chỉ ở bộ nhớ. Source 2026-12-01 đã lưu snapshot
qua queue, khôi phục đúng mốc hiển thị và không cộng thời gian đóng ứng dụng;
xem [30-resume-checkpoints.md](30-resume-checkpoints.md).

Kiểm thử gồm đồng hồ giả có kiểm soát (ETA/wait/pause/error), luồng chờ tài nguyên thật,
đổi video/ngôn ngữ và tick Qt, re-export reset clock; FFmpeg/video/audio tổng hợp thật để kiểm tra
tiến độ trong khi đang chạy và hủy. Pipeline tạo giọng/provider giả + FFmpeg thật kiểm tra % tăng
qua nhiều pha, commit trước 100% và đọc được MP4/manifest. Không suy ra chất lượng giọng hoặc ETA
video khách từ media tổng hợp. Ảnh kiểm tra VI/EN và 960×700 tại `logs/step-progress-*-0.4.2.png`.

## Bảng Tác vụ — 0.4.3

Đã có trong EXE chính/alias 0.4.3; 228 Python + 25 JavaScript và kiểm tra đóng gói/startup gate đạt.

Mặc định **Mới nhất trước** theo `JobResult.created_at` (UTC); hiển thị ngày giờ theo giờ máy người dùng.
Ngày tạo được giữ khi tạm dừng/tiếp tục/khôi phục hoặc xuất lại cùng video, không dùng giờ kết thúc
hoặc giờ cập nhật tiến độ để đổi vị trí. Cùng timestamp thì tác vụ được thêm sau hiển thị trước;
ngày cũ không đọc được đưa xuống dưới và hiện `—`.

Sắp xếp hiển thị tách khỏi thứ tự ưu tiên tài nguyên. Chọn **Ưu tiên xử lý** để xem/kéo thả thứ tự chạy.
Chế độ Mới nhất khóa kéo thả; nút **Ưu tiên xử lý trước** vẫn đổi ưu tiên nhưng không đổi ngày tạo.
Đổi ngôn ngữ hoặc thêm/cập nhật tác vụ giữ lựa chọn theo ID, không gắn thao tác với số dòng cũ.
