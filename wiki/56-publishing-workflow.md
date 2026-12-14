# Luồng từng yêu cầu và từng nơi đăng

Nguồn local cập nhật 2026-12-14, chưa build. Tiếp nối [OpenClaw](54-openclaw-publishing.md)
và [nhiều nơi/Telegram](55-multi-platform-telegram.md).

## Cách dùng

Trong **Lịch & kết quả đăng**, bảng thêm cột **Bước hiện tại**.
Bên dưới là **Luồng xử lý từng nơi đăng**, gồm trạng thái và thời gian của tám bước:

1. Kiểm tra cấu hình/AI.
2. Dọn tab/mở trang đăng.
3. Kiểm tra tài khoản/kênh/tư cách Page.
4. Chuẩn bị bản tệp video.
5. Đưa tệp vào trình duyệt.
6. Điền nội dung.
7. Gửi lệnh đăng.
8. Kiểm tra link kết quả.

| Nền tảng | Bước tài khoản | Tệp và nội dung |
| --- | --- | --- |
| Fanpage | Kiểm tra/chuyển đúng tư cách Page | Chọn tệp trên Page, nội dung Fanpage |
| YouTube | Kiểm tra đúng kênh | Tệp trong YouTube Studio, tiêu đề/mô tả Shorts |
| TikTok | Kiểm tra đúng tài khoản | Tệp trong TikTok Studio, caption |

Bật **Tự theo dõi yêu cầu đang chạy** để tự chọn đúng dòng khi chuyển nơi đăng.
Bấm một dòng khác sẽ tắt chế độ đó, giữ dòng đang xem; bật lại để theo dõi tiếp.
Đổi VI/EN tại chỗ, giữ nguyên widget và lựa chọn.

## Thứ tự chạy

Mỗi lần tạo lịch cho nhiều nơi có một `batch_id`, thứ tự nơi đăng và lịch riêng từng dòng.
Hàng đợi chọn theo giờ đăng, sau đó thứ tự đã chọn. Nếu đổi giờ một nơi sang muộn hơn,
các nơi tới hạn sớm hơn được chạy trước; không giữ mọi dòng theo thứ tự giờ cũ.

Một nơi phải kết thúc lượt hiện tại trước khi chuyển tới nơi tiếp theo.
Nếu đang đợi nền tảng xử lý, lịch mới không chen vào trong lúc chờ lượt kiểm tra kế tiếp.
Theo quy tắc cập nhật 12/12, nơi trước còn queued/uploading/committing/processing thì nơi sau ghi
**Đợi nơi đăng trước**. Nơi trước đã hoàn tất, lỗi, tạm dừng, hủy hoặc chưa rõ thì nơi sau được chạy tiếp;
bài lỗi giữ riêng để người dùng kiểm tra. Bản soạn chưa giải quyết trong browser vẫn có thể chặn bước mở Trang
để tránh mất nội dung; quy tắc batch không tự xóa draft hoặc tự đăng lại.
Không tự hủy/đăng lại một bài có thể đã được gửi. Một yêu cầu khác không cùng batch vẫn có thể chạy
khi không có lượt xử lý nền tảng đang chờ và trình duyệt không còn nội dung cần bảo vệ.

Các lịch cũ chưa có batch/nhật ký vẫn mở được, không tự ghép nhóm theo suy đoán.
Nhật ký được ghi từ lượt thực hiện tiếp theo; không tự chạy lại lịch cũ khi nâng mã.

## Tiến độ có ý nghĩa gì

- Mốc 5%/50%/95% là mốc tổng của lượt đăng, không phải phần trăm byte tải mạng.
- Bước 5 hoàn tất nghĩa là công cụ trình duyệt đã chấp nhận thao tác chọn tệp;
  không bảo đảm upload mạng đã hoàn tất. Bước 6 phản ánh thao tác nhập nội dung đã được công cụ chấp nhận.
  Với Fanpage, ứng dụng trực tiếp chọn tệp staging vào input video trong composer đã kiểm tra tư cách;
  đối chiếu tên/kích thước từ change và preview trước khi đánh xong bước này. Fanpage đi tiếp bằng các bước native;
  YouTube/TikTok vẫn dùng công cụ browser của agent.
- Chờ model không tự làm các bước hoàn tất. Khi browser tool báo lỗi, ghi số lỗi tại bước đang xử lý,
  giữ trạng thái chờ/chạy để thấy OpenClaw có phục hồi hay không.
- Fanpage: theo yêu cầu 12/12, sau khi gửi Đăng một lần chỉ tìm link tối đa khoảng 60 giây. Chưa thấy link
  vẫn có thể hoàn tất 100% bằng biên nhận `facebook_submit`; Facebook có thể còn xử lý video.
  Vì vậy 100% không bảo đảm video đã công khai/xử lý xong hoặc có permalink để mở.
  Có link tìm được thì đối chiếu và lưu như cũ. YouTube/TikTok vẫn cần biên nhận/link theo provider.
- Một bước không quan sát được có thể ghi **Xác nhận từ kết quả** sau khi kết quả cuối đã được đối chiếu.
  Không bịa thời gian đo riêng cho bước đó. Thời gian chờ/đã chạy được giữ tại lần lưu cuối,
  dừng khi pause/lỗi; mở lại không tính thời gian máy đã tắt vào thời gian chạy.

Thông tin nguồn thực thi được lưu trong `flow_steps` và `flow_updated` của từng lịch;
không chỉ giữ ở UI. Retry mới ghi luồng của lượt mới; Verify giữ phần đã ghi và kiểm tra kết quả,
không phát lại upload/post. Đây là nhật ký, không phải checkpoint cho phép tự replay lệnh đăng đã gửi.

## Cách lấy sự kiện và giới hạn

Khi lượt publish kiểm tra tab lần hai sau chuẩn bị tệp và bị lỗi, bước trình duyệt được đánh dấu lỗi;
không giữ toàn bộ các mốc trước màu xanh mà không chỉ ra bước dừng. Với lịch cũ có lỗi tab cụ thể,
giao diện suy ra bước trình duyệt để hiển thị, không ghi đè nhật ký đã lưu.
Lịch chưa rõ kết quả vẫn cần kiểm tra bài trên Page trước khi cho phép chạy lại.

- `domain/social_flow.py`: các bước/trạng thái và đồng hồ, không Qt/provider.
- `services/social.py`: cập nhật nhật ký từ các mốc kiểm tra/tab/tài khoản/tệp và kết quả;
  rào thứ tự batch/processing, giữ nguyên chống đăng trùng và uncertainty.
- `providers/openclaw_progress.py`: đọc **chỉ đọc** metadata browser-tool của đúng thư mục state
  tạm của lượt OpenClaw hiện tại. Đã đối chiếu schema `transcript_events` bản npm 2026.11.1 trên máy.
  Theo dõi đúng targetId/profile, đường dẫn tệp và nội dung đã chọn; phân biệt upload/type/click nút Đăng.
  Prepare/Verify chỉ báo bước kiểm tra tương ứng, không diễn giải thành upload.
- `ui/social_flow.py`: bảng bước, trạng thái, thời gian, nhãn theo nền tảng; không chạy provider.

Không có CLI stream ổn định trong help của bản đã cài; dùng callback đọc metadata trong worker.
Schema không hỗ trợ, event nén/không có dữ liệu hoặc DB đang khóa thì giữ tiến độ chưa biết;
không đánh xong bằng timer. Không ghi/sao chép transcript, snapshot, caption hoặc lỗi thô từ công cụ
sang nhật ký bước. Không thêm dependency hay gửi nội dung tới dịch vụ mới.

Riêng Fanpage, chọn tệp và các màn đăng thực hiện trực tiếp qua CDP trong worker; không gọi model.
Checkpoint ghi trước chọn tệp, khi dừng/lỗi vẫn giữ phiên và bản soạn để kiểm tra, không tự xóa hoặc chọn lại.
`facebook_publish.py` nhận diện composer → Edit reel → Reel settings/post settings,
kiểm tra caption/video/Public/AI, chờ upload, bấm Post một lần. Gợi ý WhatsApp chỉ chọn Lúc khác khi đúng hộp đã biết.
Sau đó chỉ tìm permalink/đối chiếu; không tự Post lại. Caption khác, thiếu quyền/setting hoặc màn lạ thì giữ bản soạn.
Caption tối thiểu tám ký tự để đối chiếu; thấy bài có cùng nội dung thì dừng kiểm tra thay vì đăng thêm.
Đây là đối chiếu DOM, không phải API nền tảng hoặc chứng minh nội dung video bằng hash remote.
YouTube/TikTok vẫn để agent OpenClaw chờ xử lý/soạn/submit theo prompt;
không phải sandbox ép mọi browser action. UI/test/metadata không chứng minh model tự đăng đạt
trên mọi nền tảng; xem bằng chứng thực tế và giới hạn tại [kiểm chứng](13-validation.md).
