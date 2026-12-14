# Tạo video từ ảnh và giọng đọc

Đã đóng gói trong **0.5.11**; kiểm tra EXE và ZIP giải nén mới đạt. Xem [bản phát hành](14-windows-release.md) để biết gói gửi khách và giới hạn kiểm chứng.

Đã bổ sung **Mẫu bình luận đọc** theo video người dùng gửi: ảnh gốc phủ khung, thẻ bình luận
căn giữa, vùng riêng từng ảnh, intro và OCR lọc nội dung. Xem [49](49-comment-video-layout.md).
Dự án mới dùng mẫu này; dữ liệu/bản nháp cũ giữ bố cục cũ cho đến khi bấm áp dụng mẫu.

## Cách dùng

Chạy lại bản local rồi bấm **Tạo video từ ảnh**, cạnh **Xử lý hàng loạt**.
Cửa sổ chạy riêng: vẫn mở được Cài đặt AI và các phần khác của màn hình chính.

1. Chọn **Ảnh nền** và **Ảnh gốc cố định**. Hai lớp này xuất hiện xuyên suốt video.
2. **Thêm ảnh đọc** theo thứ tự mong muốn. Dùng ↑/↓ để đổi thứ tự hoặc Bỏ ảnh.
3. Chọn **Đọc nguyên văn** hoặc **Dịch rồi đọc**. Chọn ngôn ngữ giọng đọc;
   đây cũng là ngôn ngữ đích khi dịch.
4. Chọn model Ollama hỗ trợ ảnh, bấm **Kiểm tra model ảnh** rồi **Đọc chữ ảnh chọn**
   hoặc **Đọc chữ tất cả ảnh**. Việc nhận chữ/dịch chạy local. Có thể nhập chữ tay.
5. Kiểm tra hai tab **Chữ gốc trong ảnh** và **Lời đọc có thể sửa**.
   **Dùng / dịch chữ gốc** áp dụng chữ đã nhập/sửa theo chế độ đang chọn.
   Thay chế độ/ngôn ngữ không tự gọi AI; giọng luôn đọc đúng ô Lời đọc.
6. Chọn giọng Nam/Nữ, online hoặc Windows, tốc độ và nghỉ giữa câu. Bấm **Nghe thử**.
   Giọng online cần Internet và ô cho phép gửi lời đọc; ảnh không gửi tới dịch vụ giọng.
   Windows dùng giọng/ngôn ngữ đã cài trên máy và báo thiếu nếu chưa có.
7. Chọn lớp cần căn chỉnh: ảnh gốc hoặc ảnh đọc. Kéo khung trên preview, hoặc chỉnh
   ngang/dọc/rộng/cao theo %. Bật Căn riêng để điều chỉnh một ảnh, hoặc dùng vùng chung cho danh sách.
   Ảnh giữ tỉ lệ bên trong vùng; nền phủ khung bằng cách cắt giữa ảnh.
8. Chọn 9:16, 16:9 hoặc 1:1; độ phân giải 480/720/1080 và khoảng nghỉ giữa ảnh.
9. **Tạo / tiếp tục xuất video**. Mỗi ảnh đọc hiện theo độ dài WAV tạo giọng thật;
   hết lời thì chuyển sang nền/ảnh gốc trong khoảng nghỉ, rồi sang ảnh kế tiếp.

Khi xong có **Mở video**, **Mở thư mục kết quả**, **Mở trong ứng dụng**.
Kết quả có trong Lịch sử và dùng tiếp được với Edit video, nhạc nền, phụ đề và phần đăng bài
hiện có. Âm thanh nguồn của video được tạo chính là giọng đọc đã ghép.

## Lưu và tiếp tục

- Bản nháp tự lưu ở `cache/image-video-draft.json`. Mở lại Tạo video từ ảnh để tiếp tục.
- **Lưu dự án ảnh / Mở dự án ảnh** dùng JSON để dùng lại các ảnh, chữ và cấu hình.
  JSON tự lưu tham chiếu các tệp ảnh gốc; nếu di chuyển ảnh cần chọn lại đường dẫn.
- **Dự án ảnh mới** giữ bản nháp cũ trong `cache/image-project-drafts/`, rồi tạo bảng trống.
- Dừng/đóng cửa sổ khi đang chạy sẽ yêu cầu hủy và chờ worker dừng trước khi đóng.
  Đóng màn hình chính cũng chờ worker ảnh, tránh hủy QThread khi đang hoạt động.
- Giọng đã tạo và các đoạn video hoàn tất được kiểm tra/cache để dùng lại khi xuất tiếp
  với cùng cấu hình. Sửa ảnh/nội dung/bố cục làm đổi fingerprint; cache giọng độc lập theo
  chữ, ngôn ngữ, giọng và thông số đọc nên vẫn dùng lại được khi chỉ sửa bố cục.
- Xuất lại vào revision mới; video/revision trước giữ nguyên. Một dự án hoàn tất có
  `project.json` và ảnh snapshot trong revision; mở JSON đó để dùng lại dù ảnh đầu vào đã chuyển chỗ.

## Đầu vào và giới hạn

- Tối đa 100 ảnh đọc. PNG/JPEG/WebP/BMP, mỗi tệp tối đa 50 MB / 40 megapixel.
- Lời đọc tối đa 12.000 ký tự mỗi ảnh; một ảnh có audio trên 20 phút cần chia nhỏ.
- Nhận chữ bằng model vision local cần được người dùng rà lại; thử nghiệm không bảo đảm
  nhận đúng chữ nhỏ/mờ, viết tay hoặc bố cục phức tạp. Có thể sửa lời đọc hoặc nhập tay.
- `qwen3.5:4b` trên máy thử đã báo `vision` và đọc được hai ảnh mẫu. Máy khách cần model
  phù hợp đã tải; nút kiểm tra không khẳng định model đã nạp/chạy GPU thành công.
- Không tạo chuyển động/khuôn miệng cho ảnh gốc. Bản này ghép lớp ảnh tĩnh và giọng đọc.
- Video 30 fps; thời điểm hiện/ẩn lượng tử hóa theo frame, container/audio còn có đệm AAC.
  Không khẳng định đồng bộ tới từng mili giây hoặc theo từng từ.
- Nếu chọn chế độ nguyên văn, ngôn ngữ giọng phải phù hợp chữ. Khi đổi ngôn ngữ/chế độ,
  cần Đọc chữ hoặc Dùng / dịch chữ gốc để cập nhật lời đọc.
- Cửa sổ ảnh có tiến độ và Dừng riêng; không thêm tác vụ đang chạy vào bảng hàng đợi URL.
  Khi hoàn tất, job/manifest được tạo để mở ở Lịch sử/editor hiện có.

## Triển khai

- `domain/image_video.py`: project, scene, vùng %, lựa chọn và kiểm tra dữ liệu; độc lập Qt.
- `providers/contracts.py:ImageReader`, `providers/image_reader.py`: đọc chữ qua model vision
  trên Ollama loopback, kiểm tra `/api/show` và phản hồi có cấu trúc. Không cho model cloud.
- `providers/content_ai.py`: tùy chọn ảnh cho request local; request văn bản cũ giữ nguyên.
- `media/image_video.py`: EXIF orientation, RGBA/fit/contain, frame và FFmpeg argv Unicode.
- `services/image_video.py`: cache OCR/giọng, thời gian theo số mẫu PCM24k, checkpoint/hash,
  ghép MP4, scene schedule, SRT/cue, snapshot và manifest/revision sau khi xuất thành công.
- `ui/image_video_canvas.py`, `ui/image_video_dialog.py`: preview kéo lớp, sửa chữ, VI/EN tại chỗ,
  project/draft, worker/hủy, policy mạng, nghe thử và kết quả. Nội dung cuộn trên cửa sổ nhỏ,
  giữ footer ngoài vùng cuộn; đã kiểm tra 800×600.
- ResourceGate dùng chung với queue cho model/giọng/FFmpeg. OCR, TTS, decode ảnh và FFmpeg
  chạy trong worker; GUI chỉ vẽ ảnh đã giải mã và nhận thao tác.
- `Pillow==13.0.0` thêm vào pyproject và Windows lock. Cài với
  `.venv/Scripts/python.exe -X utf8 -m pip install --no-deps -r code/requirements-windows.lock.txt`.
  Không đổi faster-whisper 1.2.1 hoặc PyAV 18.1.1. Khi build sau này cần dùng lock mới.

## Kiểm chứng

- 20 ca riêng: lựa chọn nguyên văn/dịch, OCR cache và request local, model không hỗ trợ ảnh,
  pixels/audio/time thật, ảnh gốc/nền tồn tại trong khoảng nghỉ, hủy/resume,
  cache hỏng/đổi giọng, giữ revision cũ, cổng bản quyền, draft, kéo bằng chuột,
  dịch tại chỗ VI/EN, offline, cửa sổ nhỏ, modeless và đóng màn hình chính khi worker chạy.
- Native Windows UI: `logs/image-video-smoke/ui-{vi,en,small}.png`, `ui-result.json`.
- Model thật: `qwen3.5:4b` đọc đúng hai ảnh tự viết, một ảnh tiếng Việt và một tiếng Anh;
  dịch tiếng Việt sang tiếng Anh, Windows TTS nữ tiếng Anh tạo MP4 **11,709 giây**.
  Đây là phép thử mẫu nhỏ, không phải đánh giá chất lượng OCR đa ngôn ngữ trên diện rộng.
- Ghi nhận ở `logs/image-video-local-smoke.txt`, `logs/image-video-smoke/result.json`;
  video và snapshot nằm dưới `logs/image-video-smoke/job/revisions/`.
  Không gửi ảnh/chữ mẫu tới dịch vụ online trong phép thử này. Giọng online dùng provider
  hiện có và fixture/kiểm tra policy, chưa gọi Edge thật trong lượt này.
- Hồi quy chung **702 đạt**, không lỗi/bỏ qua, 144,39 giây; Ruff check/format 166 file và pip check đạt.
  Báo cáo `logs/image-video-final-regression.txt` / `.xml`; không build product ở lượt này.

Tài liệu giao thức/model: [Ollama vision](https://docs.ollama.com/capabilities/vision),
[Qwen 3.5 4B](https://ollama.com/library/qwen3.5:4b), [Pillow](https://pypi.org/project/pillow/).
