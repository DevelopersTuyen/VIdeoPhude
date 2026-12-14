# Album Douyin thành video có nhạc gốc

Đã đóng gói trong **0.5.11**; kiểm tra EXE và ZIP giải nén mới đạt. Xem [bản phát hành](14-windows-release.md) để biết gói gửi khách và giới hạn kiểm chứng.

## Cách dùng

Dán link `v.douyin.com/...`, `/note/<id>` hoặc `/share/note/<id>`. Khi nhận album,
giao diện ghi số ảnh và mặc định chọn **Chỉ tải video**. Bấm Bắt đầu: tải các ảnh theo thứ tự,
tải nhạc của chính bài, chia đều thời gian theo độ dài nhạc và ghép MP4. Sau đó mở video,
Edit video, cắt khung hoặc đăng như nguồn video bình thường.

Muốn nhận dạng/dịch lời trong bài nhạc thì đổi nhu cầu trước khi chạy. Nhánh phụ đề dùng ASR
từ âm thanh, không tự OCR chữ trong ảnh. Đọc chữ từng ảnh là chức năng **Tạo video từ ảnh** riêng.
Album tĩnh được hỗ trợ; chưa dùng phần chuyển động của Live Photo hoặc tự canh ảnh theo nhịp nhạc.

Thư mục tác vụ có `source.mp4`, `album/001.<định dạng>`, `002...`, nhạc `album/music.*` và
`album/album.json`. Các ảnh nhận được không bị đổi nội dung để dựng video. Bấm **Mở ảnh album**
để mở ảnh nguồn, hoặc bộ ảnh đã chỉnh của revision hiện tại nếu có khung che/chữ.
Khung trắng và chữ thay thế xem `52-editable-cover.md`.

## Dữ liệu và xử lý

- Link ngắn dùng browser khách đang có để nhận đúng loại bài; khi gặp album, chuyển sang trang
  chia sẻ mobile công khai. Link note trực tiếp đọc metadata mobile trong worker, không cần mở browser.
  Một lần vào trang share/video khởi tạo phiên khách mới trước trang share/note; cookie chỉ ở client đó.
  Đọc JSON `_ROUTER_DATA`/script JSON và chỉ nhận item đúng ID. Không đọc tài khoản/cookie cá nhân,
  không tự giải CAPTCHA/đăng nhập, không gọi dịch vụ phân tích link bên thứ ba.
- Chọn ảnh từ `url_list`/`urlList` trước `download_url_list`: trên bài mẫu, danh sách download là
  biến thể `...-water:...` có đóng ID, còn ảnh hiển thị có bản không đóng ID đó. Không sửa chuỗi URL
  để đoán biến thể; chỉ dùng URL website cung cấp. Ảnh đã có chữ trong nội dung vẫn có thể cần khung che.
  Dấu vân tay ảnh gồm URI và đường dẫn biến thể, tránh dùng lại bản có dấu từ cache cũ.
- Ưu tiên âm thanh của bài trong `video.play_addr`, kể cả trường hợp URL audio nằm trong tham số
  `video_id`; có nguồn `music.play_url` dự phòng. Chỉ nhận URL CDN cho phép và kiểm tra redirect từng
  bước, không gửi request tới host ngoài danh sách/mạng nội bộ. Không ghi signed query/cookie vào job.
- Tối đa 100 ảnh, mỗi ảnh 50 MB/40 megapixel; nhạc 150 MB, phải giải mã được và dài 0,1–1.800 giây.
  Metadata tối đa 6 MB. Nếu thiếu ảnh/nhạc hoặc nhạc không đọc được thì báo lỗi, không ghép video câm.
- Kích thước dựa ảnh đầu, cạnh ngắn theo chất lượng 480/720/1080, không phóng lớn ảnh nhỏ;
  cạnh dài tối đa 2160. Ảnh sau giữ trọn hình bằng contain, có nền đen khi khác tỉ lệ.
  30 fps, chia số frame đều cho các ảnh; thời lượng lấy từ audio thực, làm tròn lên một frame.
  Mỗi ảnh dựng một clip H.264 không âm thanh, ghép một lần với nhạc AAC liên tục, không lặp nhạc mỗi ảnh.
- Tệp tải được xác minh trước commit; cache có SHA-256 từng ảnh/nhạc/clip. Hủy/đóng app giữ phần
  đã xong; lần tiếp tục chỉ tải/dựng phần thiếu hoặc sai hash. Link CDN lỗi được lấy mới một lần.
  Thư mục cache không đúng chủng loại được giữ và báo lỗi. FFmpeg dùng slot export chung với tác vụ khác.
- `VideoInfo.media_kind/image_count` có mặc định cho job cũ. Pipeline lưu thời lượng video thật sau
  khi ghép; khi resume chấp nhận chênh lệch giữa số giây ước lượng trên trang và audio đã giải mã.
  Tác vụ giữ quyền/mạng/hủy/tiến độ hiện có, có thể vào hàng đợi, lịch sử và đường xử lý Telegram hiện tại.
  Chưa kiểm tra album gửi/nhận bằng tài khoản Telegram thật trong lượt này.

## Kiểm chứng

Link người dùng `https://v.douyin.com/ic8wwApd-tw/` → ID `7551027449367366946`:

- Provider thật tải đủ **6 ảnh**, nhạc gốc, MP4 480×638 trong lượt đầu. Native UI VI/EN tải và ghép
  **720×956, 34,933333 giây, 1.048 frame**, có audio. So sánh 6 ảnh ở giữa từng khoảng: MAE 2,03–3,15/255;
  audio output so với nguồn tương quan **0,99854** sau chuyển cùng PCM, không khởi động lại theo ảnh.
- Qt player nạp/phát được, có audio, duration 34.933 ms và frame 720×956 hợp lệ từ video sink.
  `QWidget.grab()` không lấy nội dung surface video native; frame được kiểm tra riêng.
- Bản ưu tiên ảnh hiển thị đã tải thật và kiểm tra ảnh đầu không có dòng ID do biến thể download thêm.
  Đây là quan sát bài mẫu, không đảm bảo mọi ảnh/nền tảng đều có nguồn không dấu.
- 79 test Douyin/album/browser đạt sau chốt trường hợp thiếu dữ liệu, giới hạn, hủy, mạng,
  private redirect, resume và thời lượng. Hồi quy gần nhất bao gồm cả khung che ở `10-status.md`.

Report: `logs/douyin-album-native-ui/result.json`, `playback.json`, `qt-frame.png`,
`logs/douyin-cover-native/original-selection.json`, `logs/douyin-album-final-tests.txt`.
Video/ảnh/metadata thật chỉ để kiểm tra trong logs, không commit/phân phối cùng phần mềm.
Chưa build EXE mới hoặc xác minh máy Windows sạch khác; trạng thái Douyin vẫn có thể đổi theo phiên/IP.
