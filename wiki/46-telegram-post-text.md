# Telegram trả thêm tiêu đề và hashtag

Product **0.5.10**, build `rebuild-0.5.10-20261205-090726`, đã kiểm tra EXE/ZIP ngày 2026-12-05. Xem `14-windows-release.md`.

## Hành vi

Sau khi video đã gửi thành công, bot gửi thêm một tin nhắn trả lời đúng video đó:

```text
Tiêu đề gợi ý để đăng

#hashtag1 #hashtag2 #hashtag3
```

Tin nhắn có **Sao chép tiêu đề** và **Sao chép hashtag**. Nội dung thuần văn bản, không trộn mã tác vụ,
đường dẫn máy hoặc nhãn trạng thái vào phần cần đăng. Clipboard tối đa 240 đơn vị UTF-16 mỗi trường,
giữ nguyên từng hashtag, không cắt hashtag ở giữa. Nếu API từ chối các nút/reply bằng lỗi 400 rõ ràng,
gửi lại cùng nội dung thuần văn bản; lỗi mạng không tự gửi lại vì có thể tin nhắn đã tới.

Hai luồng gửi video và soạn/gửi chữ riêng biệt. AI chờ slot dịch dùng chung với pipeline, không chiếm slot
xuất video; bot tiếp tục nhận lệnh và gửi các video khác. Tạm dừng/đóng bot hủy cả worker và giữ điểm phục hồi.
Lỗi phần chữ không đổi trạng thái video đã gửi, không xóa kết quả và không chạy lại download/ASR/dịch/xuất.

## Nguồn nội dung

1. Ưu tiên bài đăng TikTok đã lưu trong tác vụ nếu có: dùng dòng đầu làm tiêu đề và các hashtag đã lưu.
2. Nếu có phụ đề, dùng gợi ý AI đã cache hoặc Ollama local đã cấu hình để đề xuất từ lời thoại.
   Model dịch của tác vụ được giữ; hỗ trợ ngôn ngữ đích Việt/Anh/Trung/Nhật/Hàn. AI không gửi phụ đề tới cloud.
3. Không có phụ đề, AI không sẵn sàng hoặc hết ngân sách chờ 90 giây: dùng tiêu đề/hashtag gốc.
   Thiếu hashtag thì dùng `#video`, tiêu đề chỉ là ID/không có chữ thì dùng tên chung.

Menu ghi rõ nguồn AI, bài lưu hoặc thông tin gốc. Không gọi nguồn trend và không khẳng định hashtag đang hot.
Gợi ý vẫn cần người dùng xem lại; model có thể viết hashtag chưa chuẩn.

Đường dẫn revision phụ đề được chốt khi desktop báo completed. Lần sau chỉnh/xuất lại trong desktop
không khiến bot lấy nhầm nội dung của một video chưa gửi. Với tác vụ cũ không có revision, nếu export
hiện tại khác video đã gửi thì chỉ lấy metadata thay vì tóm tắt nhầm phụ đề.

Kết quả lưu trong metadata Telegram, đồng thời có `publish/telegram-<request-id>.json` và `.txt` cạnh tác vụ.
Không ghi đè bài đăng người dùng đã soạn. Bấm gửi lại chữ dùng nội dung đã lưu, không tạo gợi ý mới.

## Gửi lại và tương thích

- Menu tác vụ hoàn tất có **Nhận / gửi lại tiêu đề & hashtag**. `/status` hiện lại tác vụ gần đây.
- Gửi lại video không tự lặp lại tin nhắn chữ đã gửi thành công.
- Mở lại sau lúc chuẩn bị: phần chữ tiếp tục. Đóng/mất mạng khi đang gửi: trạng thái **chưa rõ**,
  yêu cầu kiểm tra chat rồi bấm gửi lại để tránh trùng tin.
- Tác vụ đã gửi từ bản cũ không tự gửi hàng loạt khi nâng cấp. Dùng `/status` và nút nhận chữ để yêu cầu.
  Tác vụ cũ chưa gửi video xong vẫn nhận phần chữ khi video hoàn tất.
- Chỉ tài khoản đã ghép của đúng bot được yêu cầu/nhận chữ. Đổi bot/chủ chat không gửi nội dung cũ sang người mới.

## Mã và kiểm chứng

- `domain/telegram.py`, `storage/telegram.py`: trạng thái/nội dung/message ID/revision phần chữ riêng,
  migration dữ liệu cũ, giới hạn dữ liệu, outbox và phục hồi gửi không chắc chắn.
- `services/telegram_post.py`: bài đã lưu, phụ đề đúng revision, cache/gợi ý local, timeout và metadata fallback.
- `services/telegram.py`: worker riêng, trả lời video, nút copy, gửi lại chữ riêng và không làm lỗi video.
- `ui/telegram_controller.py`: chốt revision cùng artifact khi completed; chuỗi VI/EN trong `ui/i18n.py`.
- `services/content.py`: giữ phương thức đề xuất cũ, cho phép hai ngôn ngữ đích Nhật/Hàn của bot.
- `test_telegram_post.py`: 17 ca về copy payload/UTF-16, HTTP JSON, retry/không gửi video lại, restart,
  migration, phân quyền, revision, bài lưu, hết thời gian AI, hủy và không chặn polling/upload.
- `test_telegram_integration.py`: pipeline/Qt/FFmpeg/MP4 thật, Telegram/model fixture; kiểm tra tin chữ
  reply đúng video, nút copy và retry video không lặp chữ. Lượt chốt liên quan **88 ca đạt**, gồm guard
  revision và Event.wait của ngân sách AI khi Ollama đang khởi động.
- `.venv/Scripts/python.exe -m pytest code/tests UngdungQuanLyKey/tests -q`: **665 ca đạt**, 153,89 giây,
  log `logs/telegram-post-regression.txt` và `.json`; sau chốt thêm Event.wait đã chạy lại 88 ca liên quan.
  Ruff check/format **155 file** và pip check đạt. Không đổi dependency lock.
- `logs/telegram-post-local-ai.json`: Qwen 3.5 4B thật đã tạo đề xuất từ phụ đề mẫu, sau đó dùng lại cache
  đó để kiểm tra lời gọi `sendMessage` giả lập. Video trong phép này là fixture metadata; không đo FFmpeg.
  Không gọi Telegram thật, không dùng Token khách, không đánh đồng với kiểm chứng toàn trình qua dịch vụ thật.

Tham chiếu chính thức: [CopyTextButton](https://core.telegram.org/bots/api#copytextbutton),
[sendMessage](https://core.telegram.org/bots/api#sendmessage). Chưa kiểm chứng thao tác nút trên tài khoản
Telegram thật; người dùng cần thử sau khi cập nhật bản đóng gói có tính năng này.


Đóng gói 0.5.10: 665 hồi quy + 37 API đạt; 81 module khớp source, EXE/ZIP giải nén đã kiểm tra.
Token/dữ liệu khách được giữ ngoài ZIP; xem báo cáo product trong `13-validation.md`.
