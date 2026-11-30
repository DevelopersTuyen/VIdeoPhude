# Pipeline dự kiến

Workflow URL đã triển khai: xem `12-url-workflow.md` cho hành vi và artifact thực tế.
Bảng file local và các mục TTS/live bên dưới giữ làm thiết kế tương lai. Đường URL hiện
dùng faster-whisper/PyAV đọc media trực tiếp, chưa có bước extract WAV riêng.

## File local → SRT → MP4

| Bước | Đầu vào | Đầu ra | Lỗi cần xử lý |
| --- | --- | --- | --- |
| Validate | Đường dẫn video | Metadata FFprobe | File mất, không đọc được, không có audio |
| Extract | Video | WAV mono phù hợp ASR | FFmpeg lỗi, hết dung lượng |
| Transcribe | WAV | Segment nguồn | Thiếu model, inference lỗi, không có lời nói |
| Translate | Segment nguồn | Segment tiếng Việt | Ollama tắt, timeout, output sai cấu trúc |
| Write subtitles | Segment dịch | SRT UTF-8 và JSON | Timestamp sai, lỗi ghi file |
| Optional TTS | Segment dịch | Audio theo segment | Voice thiếu, CLI lỗi, audio rỗng |
| Align/mix | Audio TTS + timing | Track giọng Việt | Slot chồng lấn, giọng dài hơn slot |
| Export | Video + SRT + audio tùy chọn | MP4 | Codec không tương thích, mux thất bại |

Ghi manifest sau mỗi stage. Không có lời nói là kết quả cần thông báo rõ, không tạo
thông điệp thành công chung rồi để người dùng tìm file rỗng.

Phụ đề mềm là mặc định. Giữ SRT/JSON để sửa bên ngoài. MP4 phải kiểm tra bằng FFprobe
và player; nếu codec nguồn không mux được, báo rõ hoặc dùng profile encode được chọn.

## Dịch và fallback

- Giữ ID và timestamp; tách văn bản nguồn và bản dịch.
- Dùng context phù hợp để dịch nhưng phải ánh xạ lại đủ segment.
- Validate response; không coi văn bản lỗi/chat giải thích là phụ đề.
- Retry có giới hạn đối với lỗi tạm thời; không retry mù cho lỗi cấu hình.
- Online chỉ chạy khi cho phép, endpoint hợp lệ và có key khi provider yêu cầu.
- Model download có thể cần mạng dù inference local; UI phải phân biệt hai thao tác này.

## Giọng đọc

Piper ưu tiên offline. Chọn voice thực tế sau khi nghe và đo. TTS dài cần chính sách
tăng tốc giới hạn và cảnh báo chất lượng; không âm thầm cắt lời để vừa slot.
Âm lượng gốc mặc định dự kiến `0.15`, không phải tách giọng khỏi nhạc.
Các segment chồng lấn phải được mix theo timestamp, không nối tuần tự làm lệch video.

## Dịch trực tiếp, làm sau pipeline local

Capture WASAPI → queue có giới hạn → ASR → dịch → UI → TTS tùy chọn.
Block đầu tiên dự kiến 5 giây; đây là cấu hình thử nghiệm, không phải SLA realtime.
Cần đo p50/p95 theo stage, tổng độ trễ và số block bị bỏ.

Mặc định chỉ hiển thị phụ đề. Nếu bật TTS, chọn thiết bị phát khác nguồn loopback
và kiểm tra routing để tránh thu lại giọng dịch. VAD, overlap và dedup chỉ thêm sau
khi có benchmark capture/ASR thực tế.
