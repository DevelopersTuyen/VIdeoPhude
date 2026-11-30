> Tài liệu gốc được lưu trữ ngày 2026-11-30. Các mô tả chức năng và kết quả test bên dưới chưa được xác minh từ mã nguồn trong workspace. Xem README.md ở thư mục gốc và wiki/10-status.md để biết trạng thái hiện tại.

# Video AI Translator — Windows MVP

## Cài đặt
- Windows 10/11, Python 3.12 64-bit. FFmpeg và FFprobe trong PATH; Ollama đã chạy.
- Cài Deno nếu extractor YouTube yêu cầu JavaScript runtime.
- PowerShell tại thư mục project:
```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
ollama pull qwen3:4b
powershell -ExecutionPolicy Bypass -File .\run.ps1
```
Whisper tải model lần đầu nếu chưa có cache. Sau đó ASR và Ollama chạy local. Tải URL luôn cần mạng. Chỉ xử lý nội dung có quyền sử dụng.

## TTS offline
Cài Piper CLI tương thích `piper --model ... --output_file ...` và tải model tiếng Việt vi_VN có file ONNX và JSON đi kèm từ https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN . Kiểm tra license của từng voice. Điền đường dẫn `piper_model` và `piper_executable` trong config.json. Dùng dấu / cho đường dẫn Windows trong JSON. Không có model đóng gói sẵn. Nếu không cài TTS, bỏ chọn Generate Vietnamese voice để tạo SRT hoặc cho phép online fallback dùng Edge-TTS. Edge-TTS không có SLA và có thể thay đổi.

## Fallback dịch
Điền online_url (base URL HTTPS tương thích OpenAI, ví dụ https://api.openai.com/v1), online_model (model có quyền sử dụng) và đặt biến môi trường VIDEO_AI_API_KEY trong phiên PowerShell. Bật checkbox Allow online fallback trong UI. Nội dung có thể gửi ra ngoài, phát sinh chi phí. Không lưu API key trong source. Nếu không bật, lỗi local sẽ dừng tác vụ thay vì tự gửi dữ liệu.

## Dịch video
Nhập URL hoặc chọn file local. Bấm Start processing. Kết quả tại output/<job_id>. Phụ đề MP4 là track mềm có thể bật/tắt; không hardcode. SRT và JSON có sẵn để chỉnh bên ngoài. Âm thanh gốc giảm đồng đều, chưa tách nhạc nền hay giữ track gốc riêng. TTS dài được tăng tốc để vừa slot, có thể thiếu tự nhiên hoặc bị cắt do sai số. Các đoạn chồng lấn được trộn. Các file WAV trung gian được giữ để debug.

## Realtime
Chọn tab Live translation; Subtitles only là mặc định. App thu âm thanh của thiết bị phát mặc định Windows theo block 5 giây, hiện kết quả trong app. Để đọc tiếng Việt, chọn thiết bị phát KHÁC thiết bị thu loopback, ví dụ tai nghe riêng hoặc virtual audio cable cho nguồn video. Không chọn cùng thiết bị: có thể tạo vòng lặp tiếng dịch. Chưa tự kiểm tra routing. Khi xử lý chậm, bỏ block cũ; có thể mất câu. Chưa có VAD theo ranh giới câu liên tục, overlay toàn màn hình hay đồng bộ phát video. Stop là cooperative, không hủy ngay subprocess/model/network request đang chạy.

## Cấu hình
- whisper_model: base mặc định; small nếu cần độ chính xác hơn.
- device: cpu, compute_type: int8; CUDA cần driver và thư viện tương thích CTranslate2 trước khi đổi.
- ollama_model: qwen3:4b (có thể thay model đã tải).
- chunk_seconds: 5; thay đổi theo benchmark. Không bảo đảm realtime trên CPU.
- original_volume: 0.15 (0..1).
- voice: vi-VN-HoaiMyNeural hoặc vi-VN-NamMinhNeural cho Edge-TTS.

## Kiểm thử
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Đã compile Python và chạy 4 unit test trên môi trường Linux tạo artifact. Chưa kiểm thử end-to-end trên Windows, thiết bị WASAPI, GPU, model AI hoặc dịch vụ online. Không khẳng định ứng dụng đã chạy thành công trên máy Windows thực tế.

## Lộ trình tiếp theo
1. Kiểm thử URL và file local, độ chính xác STT, SRT, TTS, MP4; đo thời gian từng bước.
2. Tách engine thành provider interfaces; thêm VieNeu-TTS, lựa chọn giọng, cache và retry; editor timeline, queue/SQLite và resumable jobs.
3. Streaming VAD, overlap/dedup, hàng đợi riêng ASR/translation/TTS, overlay, audio routing an toàn; đo độ trễ p50/p95 và tỉ lệ drop.
4. Tách nhạc nền, diarization, dịch nhiều nhân vật, hard subtitles, export profile; đóng gói EXE và kiểm tra giấy phép từng dependency/model.
