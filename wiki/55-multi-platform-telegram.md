# Đăng nhiều nơi và điều khiển từ Telegram

Nguồn local ngày 2026-12-07, **chưa build**. Mở lại ứng dụng từ mã nguồn để nạp thay đổi;
gói product 0.5.11 cũ chưa có chức năng này. Xem [kiểm chứng](13-validation.md) trước khi dùng cho khách.

## Chuẩn bị trên máy

1. Vào **Nền tảng → Đăng qua OpenClaw → OpenClaw & nơi đăng**.
2. Cài/kiểm tra OpenClaw và lưu model trong **Cài đặt OpenClaw / model**.
   Dùng Ollama local hoặc API tương thích đã cấu hình; không cần ứng dụng developer Facebook/Google.
3. Bấm mở Facebook, YouTube hoặc TikTok để đăng nhập trong **trình duyệt riêng của ứng dụng**.
   Chủ tài khoản tự xử lý đăng nhập, 2FA và CAPTCHA.
4. Nhập đúng tên hiển thị và URL rồi bấm **Thêm nơi đăng mới**. Facebook dùng URL Fanpage;
   YouTube dùng URL kênh; TikTok dùng `https://www.tiktok.com/@tenkenh`.
   Có thể lưu nhiều Fanpage, tối đa 25 nơi đăng trên máy.
   URL đã có sẽ báo trùng và giữ nguyên trang cũ; không dùng đổi tên để thêm trang mới.
   Thêm thành công form được xóa trống và danh sách chọn sang dòng vừa thêm.
5. Chọn từng nơi và bấm **Kiểm tra nơi đăng (không đăng bài)**. Lưu URL không có nghĩa đã đăng nhập hoặc có quyền đăng.
   Facebook chuyển sang đúng Fanpage, mở composer trống để kiểm tra editor/tên tư cách đã tải đủ;
   không nhập nội dung, tải video hay đăng bài, không ghi đè draft. YouTube/TikTok kiểm tra bằng model,
   cần đúng tài khoản/kênh đang đăng nhập.

Một profile trình duyệt được dùng cho hàng đợi. Các lượt tự động dọn tab nền tảng cũ an toàn,
dùng một tab làm việc và chỉ định đúng targetId cho OpenClaw; đổi Page vẫn dùng tab đó.
Tự kiểm tra/chuyển tư cách trước đăng. Draft/tệp/upload/login được giữ lại và báo dừng,
không tự xóa nội dung chưa rõ kết quả; tab ngoài nền tảng cũng không bị dọn.
Nhiều Fanpage cần tài khoản đang đăng nhập có quyền với từng Page.
Không tự đăng nhập các tài khoản khác hoặc vượt xác minh. Kiểm tra từng nơi trước khi đăng hàng loạt.

## Đăng từ giao diện

- **Chọn video…** cho chọn ngay export của tác vụ đã hoàn thành; vẫn có thể chọn tệp bên ngoài.
- Đánh dấu một hoặc nhiều nơi đăng, hoặc **Chọn tất cả**. Tooltip cho biết URL chính xác để phân biệt Page trùng tên.
- Nhập tiêu đề và nội dung/hashtag. Nội dung được dùng chung trong một lần tạo lịch;
  TikTok dùng nội dung làm caption, hoặc tiêu đề khi nội dung trống.
- Chọn quyền xem và khai báo AI cho YouTube/TikTok; chọn câu trả lời nội dung trẻ em khi có YouTube.
  Fanpage luôn Công khai. TikTok trong luồng này nhận Công khai/Riêng tư, không tự đổi Không công khai thành Công khai.
- Video YouTube Shorts phải vuông/dọc và không dài hơn 180 giây; kiểm tra tệp thật trước khi tạo lịch.
  Điều kiện theo [hướng dẫn tải Shorts của YouTube](https://support.google.com/youtube/answer/12779649?co=GENIE.Platform%3DDesktop&hl=en).
- Chọn đăng ngay hoặc hẹn giờ, đọc thông báo sử dụng model rồi đồng ý/xác nhận.

Muốn sửa giờ sau khi tạo lịch: vào **Lịch & kết quả đăng**, chọn dòng, chọn **Giờ đăng mới**
(có lịch chọn ngày) rồi **Lưu giờ đăng**. Giờ phải trong tương lai; lịch đó sẽ tự chạy khi tới giờ,
kể cả dòng trước đó lỗi/tạm dừng nhưng chưa gửi đăng. Không tạo lại video hay tác vụ.
Chỉ sửa từng nơi đang chọn, các Fanpage/kênh khác giữ giờ của chúng. Đang nhập giờ mà bảng cập nhật
tiến độ tác vụ khác vẫn giữ giá trị đang chọn. Lịch đang chạy/đã đăng/chưa rõ kết quả không được đổi giờ;
dừng hoặc kiểm tra bài trước theo luồng retry. Lịch/video thật hiện có không bị thay đổi khi cài mã mới.

Mỗi nơi có một dòng lịch, tiến độ, lỗi và permalink riêng. Xử lý lần lượt bằng hàng đợi hiện có;
một đích lỗi không biến các đích khác thành thành công. Phần trăm là mốc xử lý, không phải % byte upload.
Bảng tám bước của từng dòng, nhật ký/thời gian và điều kiện chờ nơi trước: [tài liệu 56](56-publishing-workflow.md).
Trong cùng batch mới, một nơi lỗi/dừng/chưa rõ giữ nơi sau ở trạng thái đợi cho tới khi được xử lý hoặc hủy.
Máy, ứng dụng, mạng và bản quyền cần hoạt động tới giờ đăng; không có server chạy hộ khi máy tắt.
Nếu dùng model online, nội dung và thông tin trang cần thiết có thể gửi tới dịch vụ đó và phát sinh phí.

## Ra lệnh từ Telegram

Thiết lập Bot Token riêng và ghép tài khoản trong cửa sổ **Telegram** theo [tài liệu 44](44-telegram.md).
Chỉ tài khoản đã ghép, trong chat riêng, được tạo/xác nhận lệnh; không nhận lệnh từ nhóm/người lạ.
Model và nơi đăng dùng cấu hình đã lưu trên PC. Không nhập mật khẩu, cookie hoặc API key vào chat.

| Thao tác | Cách dùng |
| --- | --- |
| Chọn video đã xử lý | Gửi `/publish`, chọn video trong danh sách mới nhất trước |
| Dùng kết quả bot vừa trả | Bấm **Đăng video này** dưới yêu cầu đã hoàn thành, hoặc `/publish <mã_yêu_cầu>` |
| Mở lại bản soạn | `/publish <mã_bản_soạn>`; mã hiện trên menu |
| Sửa tiêu đề | `/publish_title <mã_bản_soạn> Tiêu đề mới` tại bước chọn nơi đăng |
| Sửa caption/hashtag | `/publish_caption <mã_bản_soạn> Nội dung mới #hashtag` tại bước chọn nơi đăng |
| Xem kết quả | `/posts` trả trạng thái và link từng nơi của năm lần tạo lịch gần nhất |

Sau chọn video, bấm từng nơi đăng để bật/tắt; chọn quyền xem, trẻ em, AI và thời gian.
Bot có Đăng ngay hoặc sau 30 phút/1 giờ/24 giờ. Bấm **Xem lại**, kiểm tra toàn bộ caption, danh sách URL
và thời gian rồi **Xác nhận đăng**. Chỉ xác nhận cuối mới đưa vào hàng đợi. Bấm Quay lại để sửa;
nút xác nhận của menu cũ không xác nhận được nội dung mới.

Video dùng để đăng là **bản đầy đủ trên PC**, không phải bản nén nhẹ gửi về Telegram.
Danh sách chỉ lấy export hoàn thành trong thư mục kết quả đang cấu hình; không nhận đường dẫn tùy ý qua chat.
Bot tự gửi trạng thái thay đổi và link kết quả riêng cho từng nơi. `/posts` cũng dùng được sau khi mở lại ứng dụng.
`/posts` hiển thị giờ đã cập nhật trên PC. Chưa có lệnh bot đổi giờ một lịch đã đưa vào hàng đợi.
Đây là lệnh/menu cố định, chưa phải trợ lý hiểu mọi câu lệnh tự nhiên.

## Lưu lịch và tránh đăng trùng

- Bot ghi ý định xác nhận xuống đĩa trước khi tạo lịch, dùng một `request_id` ổn định.
  Bấm lặp hoặc phục hồi sau khi queue đã commit dùng lại các dòng cũ, không sao chép/tạo lịch thêm.
  Nếu đã sửa giờ trên PC, đối chiếu ý định bằng giờ gốc và giữ nguyên giờ mới của từng dòng.
- Thoát giữa xác nhận và tạo lịch: lần bật bot sau hiện ý định tạm dừng. Dùng `/posts` hoặc mở lại bản soạn,
  xem rồi bấm Tiếp tục; không tự gửi một lệnh quá giờ sau khi khởi động lại.
- Nếu lịch đã chạy nhưng kết quả bên ngoài chưa rõ, mở **Lịch & kết quả đăng** trên PC để kiểm tra.
  Bot không tự đăng lại bài có thể đã được gửi. Chỉ 100% khi adapter đọc được trang video phù hợp;
  lời khẳng định của AI không thay thế bằng chứng trang.
- Đổi bot hoặc hủy ghép không gửi lệnh/kết quả cũ sang tài khoản mới.
- Giữ tối đa 100 menu: chỉ dọn menu đã hủy/lỗi trước enqueue, hoặc đã hoàn tất/hủy và đã gửi đủ kết quả.
  Giữ lịch đang chạy/chưa rõ/chưa gửi kết quả. Không xóa video hay lịch sử đăng trên PC khi dọn menu.

Tính chống trùng áp dụng việc tạo hàng đợi local. Thao tác ngoài nền tảng có thể mất phản hồi;
không hứa exactly-once cho bài đăng hoặc tin nhắn Telegram.

## Mã nguồn và kiểm chứng

- `domain/social.py`, `storage/social.py`, `services/social.py`: ba loại đích, lịch riêng từng nơi,
  snapshot video, replay theo ý định, fallback sao chép khi ổ đĩa không hỗ trợ hardlink.
- `providers/openclaw.py`, `storage/openclaw.py`: URL và hướng dẫn riêng từng nền tảng/thao tác,
  đối chiếu permalink TikTok đúng @handle, Facebook không nhận URL bình luận làm kết quả.
- `providers/social_browser.py`: mở composer Facebook đang hiển thị, bỏ nút ẩn/clipped, chờ thấy dialog thật;
  helper không chọn file, gõ nội dung hoặc bấm Đăng.
- `providers/facebook_session.py`: prepare Facebook bằng DOM, làm mới tab bị cũ sau chuyển Page,
  chờ actor/editor/Quản lý trang đúng; giữ draft, không gọi model generate hoặc đăng bài.
- `providers/browser_tabs.py`: dọn tab nền tảng, dùng lại một tab, giữ nội dung chưa lưu/tải/xác thực;
  OpenClaw nhận targetId cụ thể và lượt dispatch kiểm tra lại ID.
- `services/telegram_publishing.py`: menu/ý định chủ chat, lịch dùng chung với desktop, thông báo kết quả.
  Network/sao chép media chạy ở worker; UI đổi VI/EN tại chỗ.
- `cache/telegram/<bot-id>/publishing.json`: metadata menu/ý định/trạng thái thông báo;
  có thể chứa caption/đường dẫn/ID chủ chat, không chứa Bot Token. Không đưa cache vào Git/gói khách.

Đã kiểm tra media/queue thật bằng tệp MP4 nhỏ, mô phỏng API/CLI cho hợp đồng,
Chromium thật với trang fixture và giao diện Windows VI/EN. **Chưa đăng thật YouTube/TikTok,
chưa chạy nhiều Fanpage thật và chưa gửi/nhận Telegram thật trong đợt này.**
Reel Facebook đã đăng ngày 2026-12-07 có operator hỗ trợ thuộc lượt trước, không phải bằng chứng model tự đăng đạt.
Model Qwen local từng lặp thao tác. Native prepare mới đã chuyển và mở composer đúng actor trên bốn
Fanpage thật đã lưu; giữ accounts/queue/sessions, không upload/post. Lượt helper riêng trước đó từng lỗi
khởi động profile; QA mới dùng browser ứng dụng đang mở và đối chiếu thực tế, xem `13-validation.md`.
Không khẳng định tự động hoàn toàn hay ổn định thương mại trước khi thử các tài khoản thật.
