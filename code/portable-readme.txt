Video.O.T 0.3.3 — WINDOWS 64-BIT

Mở Video.O.T.exe. Giữ nguyên thư mục _internal bên cạnh EXE.
Bản portable không cần cài Python. Cấu hình, cache và kết quả nằm cạnh EXE.

Bản quyền: mỗi lần mở đều kiểm tra trước khi vào màn hình xử lý video.
Chưa kích hoạt/hết hạn/khóa/thu hồi được báo ngay; chỉ Key hợp lệ mới cho xử lý.
Kiểm tra online hợp lệ tự mở ứng dụng; mất mạng còn giấy phép offline thì hiện hạn và cần xác nhận tiếp tục.
Kích hoạt online lần đầu. Offline mặc định tối đa 72 giờ,
không vượt ngày kết thúc; trạng thái khóa/thu hồi được nhận ở lần kiểm tra online tiếp theo.
Chuyển máy phải chờ giấy phép offline máy cũ hết hạn để một Key không chạy trên hai máy.
Key chỉ nhập một lần: Lưu Key rồi Kiểm tra / cập nhật hạn. Mở lại tự dùng Key đã lưu;
Hiện Key để xem, Xóa Key rồi nhập/lưu Key mới khi cần thay. Xóa không giải phóng thiết bị trên server.

Chấm mạng cạnh tên ứng dụng: xanh khi online, vàng khi đang kiểm tra, đỏ kèm nhắc khi offline.
Mất Internet khóa link video, tải model và giọng đọc online.
Chọn tệp trên máy, model đã tải đầy đủ, Ollama local và giọng Windows vẫn dùng được
nếu giấy phép offline còn hạn. Khi có mạng lại, phải kiểm tra bản quyền thành công
trước khi mở lại chức năng online. Bấm chấm mạng để kiểm tra lại ngay.

1. Dán link video hoặc chọn tệp từ máy.
2. Chọn chỉ tải, phụ đề tiếng gốc hoặc dịch phụ đề; chọn ngôn ngữ và mô hình.
3. Bấm Bắt đầu tự động một lần. Menu bên trái thể hiện tiến độ từng bước.
4. Khi hoàn thành, bấm Phát để xem video. Sửa/thêm/xóa dòng, rồi Lưu / xuất lại video.
5. Lịch sử cho mở lại tác vụ; bản nháp được giữ và có thể tiếp tục sau lỗi.

Tác vụ: thêm nhiều video, tối đa 3 video chạy nền, từng bước dùng chung giới hạn tài nguyên.
Mở Tác vụ để kéo thả thứ tự, tạm dừng/chạy tiếp; Thêm video khác để đưa video tiếp theo vào hàng đợi.
Đóng cửa sổ có thể thu nhỏ xuống khay hoặc đóng hẳn. Đóng hẳn dừng cả xử lý lẫn xuất lại video;
tác vụ chạy đầy đủ còn dở được giữ trong hàng đợi và hiện tạm dừng khi mở lần sau.

AI: mở Cài đặt AI → Model và hướng dẫn để xem hướng dẫn cài, khởi động Ollama,
kiểm tra model đã cài/đang nạp, tải và khởi động model dịch. Bấm Lưu cài đặt để
áp dụng lựa chọn cho tác vụ sau. Các thao tác chạy nền, có tiến độ và nút Dừng.
Tải Ollama từ https://ollama.com/download . Mô hình mặc định: qwen3.5:4b.
Whisper có nút kiểm tra/tải trước ngay trong Cài đặt AI; tự nạp khi nhận dạng.
Các nhóm phụ đề đã dịch được lưu dần để tiếp tục sau lỗi.
Hy-MT3 1.8B, NLLB 600M và M2M100 418M có nút thông tin, kiểm tra cache và tải file model;
chưa tích hợp để dịch/chọn làm model xử lý. NLLB có giấy phép không thương mại được ghi rõ trong phần thông tin.
FFmpeg và Deno có sẵn trong bản portable. Model AI không đóng gói cùng EXE.

Giao diện: Tiếng Việt / English ở góc trên bên phải.
Chọn Cách gắn phụ đề: chữ luôn hiện ở dải dưới hình (mặc định), đè lên video
với chữ sáng/nền đen bán trong suốt, hoặc track phụ đề có thể bật/tắt.
Trong editor, đổi kiểu rồi bấm Lưu / xuất lại video để dùng phụ đề đã có, không dịch lại.
Âm thanh & giọng đọc: tắt tiếng gốc hoặc giảm làm nền; chọn nam/nữ, chỉnh tốc độ,
cao độ/nghỉ và Nghe thử trước khi Áp dụng rồi xuất video.
Edge online có Hoài My/Nam Minh tiếng Việt, cần bật cho phép gửi văn bản tới Microsoft.
Giọng Windows offline cần giọng đúng ngôn ngữ/giới tính đã cài trên máy.
MP4 có giọng đọc và narration.wav nằm trong revision mới; player trong app phát bản audio mới.
Edge có retry hữu hạn, tạo trước 2 nhóm song song và giữ cache. Dịch vụ có thể ngắt 1006;
nhìn cảnh báo kết quả nếu video đang xem chưa có giọng, nghe thử rồi xuất lại để dùng tiếp cache phù hợp.
Chỉ kiểu track mềm cần trình phát hỗ trợ/bật phụ đề. File source.mp4 vẫn là video gốc.
Nội dung đã sửa tạo revision mới, video gốc được giữ nguyên.

Nền tảng: chuẩn bị caption/hashtag cho TikTok, Facebook Fanpage hoặc trang cá nhân,
mở thư mục video và trang đăng bằng trình duyệt. Bạn tự upload và bấm Đăng/Lên lịch.

ENGLISH
Open Video.O.T.exe and keep the _internal folder beside it.
Save your Key once, then Check / refresh expiry. Show Key reveals it; Remove Key allows replacement.
Without Internet, URL downloads, model downloads and online voices are disabled.
Local files, cached models, local Ollama and installed Windows voices remain available
with a valid offline license. Online features unlock after license revalidation.
Paste a link or choose a local video, select your options, and start once.
Edit subtitles after completion; History restores tasks and drafts.
Local Ollama and a downloaded translation model are required for translation.
AI Settings includes setup instructions, service/model startup, installed/loaded
model checks, and download buttons for Ollama and Whisper. Save to apply your choices.
Hy-MT3 1.8B, NLLB 600M and M2M100 418M support file downloads and cache checks;
they cannot yet be selected for translation. NLLB is marked as non-commercial.
Speech recognition may download Whisper on first use. AI model weights are not bundled.
Subtitle display supports text below the picture, overlay on a translucent black
background, or switchable tracks. Change the style in the editor and Save / export video.
Always-visible and Overlay styles require no subtitle-track support. source.mp4 is the original.
Audio & narration supports muting/quieting original audio, male/female voices,
speed/pitch/pauses and a preview before export. Edge online requires explicit text-sharing
permission; offline Windows voices require matching installed system voices.
Narrated MP4 and narration.wav are stored in the new revision.
Tasks queues multiple videos in the background, with pause/resume, ordering and tray controls.
Quitting cancels processing and re-export; unfinished full runs can resume on the next launch.
Platforms prepares captions/hashtags and opens the upload page. You upload and publish yourself.
