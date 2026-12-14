# Nhận dạng lâu và xác định CPU/GPU

Đã có trong product **0.5.5**, build và kiểm tra ngày 2026-12-04.

## Kết luận từ báo cáo

Log `Whisper large-v3 đã nạp trên cpu / int8_float32 (yêu cầu: cpu)` nghĩa là cả yêu cầu
và engine thực đều CPU. `int8_float32` do engine chọn thực tế từ `int8`, không phải báo CUDA.
Đọc local chỉ ba trường cần thiết: root `large-v3/cpu/int8`, portable `base/cpu/int8`;
không sửa config người dùng. Chưa xác định được việc chọn GPU xảy ra ở máy/config nào.

Một job đã hoàn tất có âm thanh 272,44 giây, bước ASR 826,953 giây; model/device không lưu
trong manifest nên không dùng số đo này để gán benchmark CPU hoặc large-v3.
Ảnh 49%, đã chạy 1:54 nhưng còn 0:02 chưa chứng minh engine treo. Code cũ lấy tốc độ giữa
các câu vừa được trả liên tiếp sau một cửa sổ suy luận, có thể bỏ thời gian chờ trước đó.

Thiết bị Whisper độc lập GPU của Ollama và encoder FFmpeg. Để dùng NVIDIA: dừng tác vụ và chờ
worker dừng, mở Cài đặt AI → Cấu hình xử lý → chọn cuda hoặc auto, kiểu tính toán được hỗ trợ
(auto để engine chọn), **Lưu cài đặt**, rồi Tiếp tục. Cài đặt chỉ đọc trong khi có worker/job chờ.
Nạp model tiếp theo phải có log thiết bị thực `cuda`; chọn auto không cam kết dùng GPU.
AMD/Intel vẫn CPU theo phạm vi đã chọn; máy chỉ có hai hãng này nên cân nhắc base/small thay large-v3.

## Sửa source

- Nạp model, chuẩn bị âm thanh (decode/VAD/language detection), và iterator nhận dạng là những lệnh
  có thể chưa trả kết quả lâu. Theo dõi mỗi 15 giây, hiện model/thiết bị thực khi đã biết, thời gian
  chưa có phản hồi, số câu và mốc video đã lưu. Cảnh báo medium/large-v3 dùng CPU.
- Một luồng theo dõi nhỏ cho mỗi lượt nhận dạng, dọn/join trước khi provider trả về hoặc ném lỗi.
  Callback được serialize; không truy cập widget, chạy thêm inference hoặc tự tăng % trong luồng này.
  Cập nhật tải model thật reset thời gian chờ; các thông báo lặp ghi đè cùng dòng log.
- ETA ASR tính từ lúc bước chạy, gồm chờ trước câu đầu. Tiếp tục bắt đầu baseline từ mốc đã lưu;
  cần ít nhất 30 giây đo mới ước tính. Không tăng % trong 15 giây thì ẩn ETA, giữ phần trăm thật.
- Khi đổi model/device/compute, bỏ tham chiếu model cũ trước khi cấp phát model mới, tránh app giữ
  hai model trong cùng thời điểm. Không khẳng định toàn bộ VRAM hệ thống luôn được giải phóng.
- Checkpoint v2 gắn với danh tính file nguồn, model, ngôn ngữ; không gắn thiết bị/compute.
  Checkpoint v1 được xác minh chữ ký cũ cho các cấu hình hợp lệ rồi tiếp tục; lần ghi kế tiếp dùng v2.
  Đổi model/ngôn ngữ/file vẫn làm checkpoint không tương thích; không tự hạ model.
- Kiểm tra hủy ngay sau lệnh chuẩn bị/iterator trả về; không ghi thêm câu sau yêu cầu dừng.
  Thông báo chờ dừng vẫn tới UI nhưng không khởi động lại đồng hồ đã đóng băng.

## Giới hạn

Heartbeat chỉ nói ứng dụng đang chờ SDK, **không chứng minh native engine vẫn tiến triển**.
Không thể suy ra thời gian tối đa từ độ dài video hoặc ép ngắt một lệnh CTranslate2/PyAV bằng Event.
Giữ model/resource slot tới khi lệnh trả về để không tạo inference mồ côi hoặc nạp model chồng nhau.
Chưa thêm process isolation/hard timeout, chưa tái hiện lỗi máy khách hay inference NVIDIA thật.
Thiếu thư viện/driver/VRAM vẫn dùng chẩn đoán thiết bị hiện có, không âm thầm chuyển CUDA yêu cầu sang CPU.

## Kiểm chứng

438 Python hai app đạt; 42 ca ASR/thiết bị/tiến độ chạy lại sau chỉnh nhịp heartbeat cuối đạt.
Ruff check/format code 121 file đạt. Mẫu Whisper base/Windows TTS offline CPU thật: dừng sau một câu,
đổi int8→auto, tiếp tục 1→4 câu và checkpoint hoàn tất. Không dùng thời gian mẫu ngắn để hứa tốc độ.
UI Windows VI/EN trạng thái chờ/ETA kiểm tra trên dữ liệu tiến độ mô phỏng, ảnh đã xem.
Log `logs/asr-activity-tests.txt`, `logs/asr-activity-native.json`; chi tiết `13-validation.md`.

Tham chiếu: [faster-whisper Usage](https://github.com/SYSTRAN/faster-whisper#usage)
giải thích `segments` là generator, nhận dạng diễn ra khi duyệt; source đã đối chiếu bản ghim 1.2.1
trong môi trường local (decode/VAD/features trước trả iterator, generate khi duyệt).
