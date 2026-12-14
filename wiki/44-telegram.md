# Telegram riêng cho từng khách

## Bổ sung local 2026-12-07 — Ra lệnh đăng nhiều nền tảng (chưa build)

Sau khi lưu model OpenClaw và các nơi đăng trên PC, bot hỗ trợ `/publish` để chọn video đã hoàn thành,
chọn một/nhiều Fanpage, YouTube Shorts và TikTok, sửa nội dung, hẹn giờ, xem lại rồi xác nhận.
`/posts` trả tiến độ/link từng nơi; kết quả xử lý bot cũng có nút **Đăng video này**.
Sửa bằng `/publish_title <mã_bản_soạn> Tiêu đề` hoặc `/publish_caption <mã_bản_soạn> Nội dung #hashtag`.
Chỉ chủ ghép trong chat riêng được thao tác; không tạo lịch trước xác nhận, không tự đăng lại bài chưa rõ kết quả.
Đăng dùng video đầy đủ trên PC, không dùng bản nén trả chat. Máy/ứng dụng/mạng vẫn cần mở.
Xem cách thiết lập, khôi phục và giới hạn tại [tài liệu 55](55-multi-platform-telegram.md).
Đã kiểm tra local/fixture, **chưa thử bot thật hoặc đăng YouTube/TikTok thật trong đợt này**.

**0.5.10 đã build** phần tiêu đề/hashtag và nút Sao chép trả về cùng kết quả video.
Xem `46-telegram-post-text.md`; ZIP mới nhất ở `14-windows-release.md`.

Product **0.5.8**, build `rebuild-0.5.8-20261204-221937`, đã kiểm tra EXE/ZIP ngày 2026-12-04.
Chưa kiểm chứng bot thật; bằng chứng và giới hạn ở `13-validation.md`, gói tải ở `14-windows-release.md`.

## Phạm vi

Mỗi khách nhập **Bot Token của riêng họ trên máy họ**, không dùng bot chung của nhà phát hành.
Bot nhận link trong chat riêng, hiện nút chọn cấu hình, chạy bằng hàng đợi Video.O.T trên máy đó,
báo hoàn tất và gửi video kèm theo. Không cần thêm web server/VPS; dùng long polling.
Máy và ứng dụng phải đang chạy, có Internet và bản quyền hợp lệ. Thu xuống khay giữ bot hoạt động.

## Thiết lập

1. Tạo bot riêng qua `@BotFather` trên Telegram, lấy Bot Token.
2. Mở Video.O.T, kích hoạt bản quyền như bình thường; bấm **Telegram** cạnh phiên bản/Hỗ trợ ở góc dưới.
3. Nhập Token, chọn ngôn ngữ tin nhắn VI/EN. Token ẩn mặc định, lưu mã hóa bằng Windows DPAPI.
4. Có thể **Kiểm tra bot** rồi **Kết nối bot**. Bấm **Mở bot để ghép**, nhấn Start trong Telegram;
   hoặc sao chép và gửi đúng lệnh `/start <mã>` đang hiện. Mã ghép có hạn 10 phút, dùng xong mất hiệu lực.
5. Bot lưu ID tài khoản vừa ghép; chỉ tài khoản đó điều khiển được trong chat riêng. Nhóm và người khác bị bỏ qua.
6. Muốn đổi tài khoản: Dừng bot, chờ gửi/nhận dừng, Hủy ghép rồi Kết nối để tạo mã mới.
7. **Tự kết nối lại** chỉ chạy sau lần mở ứng dụng đã qua kiểm tra bản quyền, nếu lần trước bot đang bật.
   Dừng bot tắt tự kết nối cho tới lần bật tiếp; đóng hẳn ứng dụng giữ lựa chọn cho lần mở sau.

Mỗi máy cần một bot riêng. Bot đang dùng webhook hoặc một chương trình polling khác sẽ báo xung đột;
ứng dụng không tự xóa webhook hay chiếm tích hợp đang có. Cơ chế nhận lệnh theo
[Telegram getUpdates](https://core.telegram.org/bots/api#getupdates).

## Gửi yêu cầu

- Gửi **một link HTTPS** TikTok, Douyin, YouTube hoặc Rednote mỗi lần. Không nhận đường dẫn tệp/máy nội bộ.
- Bấm nút để đổi giá trị: dịch/nhận dạng/tải nguyên video; chất lượng; ngôn ngữ đích; model Whisper;
  giọng không đọc/nữ online/nam online/nữ Windows/nam Windows; bật/tắt âm gốc; phụ đề đè nền/gắn chữ.
- Model dịch Ollama, CPU/GPU/compute và thư mục kết quả dùng cấu hình của ứng dụng trên PC.
- Chọn giọng online là cho phép gửi nội dung phụ đề tới dịch vụ tạo giọng; thông báo này có ngay trước nút chọn.
  Giọng Windows phụ thuộc giọng đã cài trên máy, có thể báo thiếu giọng/ngôn ngữ.
- Bấm **Bắt đầu** mới nhận diện link và tạo tác vụ. Các yêu cầu vẫn tuân thủ giới hạn tài nguyên của hàng đợi.
- `/status`: hiện các yêu cầu gần đây; `/new` hoặc `/help`: hướng dẫn tạo yêu cầu mới.
- Đang chạy có nút Tạm dừng, đã dừng/lỗi có nút Tiếp tục từ phần đã lưu. Cấu hình của một tác vụ được giữ
  sau khi bắt đầu; gửi link mới nếu muốn chọn cấu hình khác.

Không bảo đảm tải được video khi nền tảng nguồn yêu cầu xác minh/đăng nhập hoặc hạn chế truy cập;
bot dùng provider tải sẵn có, không thay thế bước xác minh của Douyin/Rednote.

## Video trả về và khôi phục

- Hoàn tất/lỗi có tin nhắn mới; tiến độ được gộp vào menu, thể hiện bước và % thực của bước.
- Gửi MP4 kèm theo. Cloud Bot API hiện giới hạn khoảng 50 MB mỗi video; ứng dụng dùng ngưỡng
  **48.000.000 byte** và tạo bản H.264/AAC nhẹ khi cần. Theo [Telegram sendVideo](https://core.telegram.org/bots/api#sendvideo).
- Bản nén nằm riêng trong cache, không ghi đè video gốc. Hai lượt FFmpeg, kiểm tra byte/duration thực,
  cache theo nguồn và giới hạn. Video rất dài có thể cần xuất đoạn ngắn hơn để có bản nhẹ sử dụng được.
- Nén trả về dùng chung slot export để tránh tranh tài nguyên với xuất video; nhận lệnh vẫn ở luồng riêng.
- Tắt tùy chọn bản nhẹ thì tệp quá giới hạn báo lỗi gửi; video gốc trên PC vẫn còn.
- Gửi lại chỉ dùng kết quả đã có, không tải/ASR/dịch lại. Các tác vụ mới có ID riêng.
- Tác vụ dở phục hồi từ queue/checkpoint. Nếu video đã commit nhưng trạng thái Telegram chưa cập nhật,
  đọc manifest để trả lại kết quả, không chạy pipeline lại.
- Mất kết nối trong lúc upload có thể đã gửi thành công: đánh dấu **chưa rõ**, yêu cầu xem chat trước
  khi bấm Gửi lại. Không hứa gửi exactly-once vì Bot API không có khóa idempotency cho upload này.
- Dừng gửi lúc chuẩn bị không tự gửi lại; có nút Gửi lại khi muốn tiếp tục. Đóng app lúc đang chuẩn bị
  có thể tạo tiếp bản nhẹ khi bật bot lại. Đóng app lúc đang upload chuyển sang trạng thái cần kiểm tra chat.
- Chỉ giữ metadata các yêu cầu gần đây và yêu cầu đang xử lý; không tự xóa video kết quả của khách.

## Cách tổ chức và giới hạn

- `domain/telegram.py`: cấu hình, link cho phép, cài đặt/nút cố định.
- `providers/telegram.py`, `providers/contracts.py`: HTTP API có hủy, bỏ chi tiết chứa Token khỏi lỗi,
  tôn trọng lỗi hạn mức và không theo redirect. Không thêm Telegram SDK/dependency.
- `storage/telegram.py`: `.private/telegram.bin` dùng DPAPI, `cache/telegram/<bot-id>/state.json`
  lưu offset/yêu cầu và trạng thái gửi atomically. Cache có thể chứa link/ID chat; không đưa vào gói khách/Git.
- `services/telegram.py`: kiểm tra chủ chat, mã ghép, cập nhật offset và ý định trước enqueue;
  bot identity/owner gắn với từng yêu cầu để không gửi video cũ sang bot/tài khoản mới.
- `ui/telegram_controller.py`: slot Qt sửa hàng đợi trên UI thread; probe/khôi phục/network/FFmpeg chạy worker.
- `ui/telegram_dialog.py`, `ui/main_window.py`: cài đặt VI/EN tại chỗ, thu khay hoặc đóng hẳn khi chỉ bot đang chạy.
- `media/telegram.py`: bản gửi riêng, giữ gốc, kiểm tra dung lượng và hủy an toàn.

## Kiểm chứng thực hiện

- `logs/telegram-regression-final.txt` và `.json`: **633 Python hồi quy đạt**, process exit 0.
- `logs/telegram-focused-release-final.txt`: **54 ca liên quan đạt**; `telegram-final-check.txt`: 27 ca chốt
  thêm dừng gửi và khôi phục lúc nén. Ruff check/format 148 file đạt; không đổi lockfile.
- Kiểm tra API bằng MockTransport/fixture: ghép đúng người, bỏ nhóm/người lạ, bấm Start lặp, giữ offset,
  bot/owner đổi không gửi kết quả cũ, không lộ Token trong lỗi/cache, token lưu DPAPI thật trên Windows.
- Pipeline và Qt worker thật với nguồn/ASR/dịch fixture, FFmpeg và MP4 thật: chọn cài đặt → enqueue trên
  main thread → xuất → gửi file fixture; gửi lại/mở lại không gọi ASR/download thêm. Bản nhẹ dưới giới hạn,
  phát được, giữ SHA-256 video gốc, cache dùng lại.
- `logs/telegram-native-ui.json`: giao diện Windows VI/EN, đổi tại chỗ, Token ẩn, bot tắt mặc định;
  ảnh trong folder của report. Không gọi Telegram network trong phép kiểm tra này.
- `logs/telegram-source-smoke.json`: nguồn 0.5.8, setup Telegram offline, theme/background, Whisper base CPU,
  TTS Windows, FFmpeg, Deno/decoder, native cleanup/bản quyền. Cấu hình/dữ liệu cũ được giữ.

**Chưa gửi/nhận bot Telegram thật trong QA vì chưa có Token/tài khoản ghép được chủ sở hữu cấu hình.**
Không khẳng định live end-to-end hoặc chất lượng nén cho mọi video. Khách tự nhập Token trong ứng dụng,
ghép tài khoản và thử một clip ngắn để kiểm tra quyền bot/mạng/giọng/model thực trên máy họ.
