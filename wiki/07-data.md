# Dữ liệu và cấu hình dự kiến

Các cấu trúc dưới đây là thiết kế ban đầu. Workflow hiện đã có parser, serializer và các
dataclass trong `domain/workflow.py`. Artifact thực tế ở `12-url-workflow.md`.
Segment đang dùng `id` kiểu int, `start`, `end`, `source_text`, `text` (nội dung phụ đề có thể sửa).
Ngôn ngữ detect lưu ở JobResult/manifest. Manifest hiện có created_at, stage, timings và checkpoint resume.

## Segment

| Trường | Kiểu / đơn vị | Quy tắc |
| --- | --- | --- |
| `id` | string | Ổn định trong job, bản dịch giữ nguyên ID |
| `start` | float, giây | Không âm |
| `end` | float, giây | Lớn hơn `start` |
| `source_text` | string | Văn bản nhận dạng |
| `translated_text` | string | Bản tiếng Việt, có thể trống trước bước dịch |
| `source_language` | string/null | Ngôn ngữ detect hoặc người dùng chọn |

Sắp xếp theo start khi xuất, nhưng không tự xóa các đoạn chồng lấn.
SRT dùng `HH:MM:SS,mmm`, chỉ số bắt đầu từ 1 và UTF-8. Kiểm tra rounding để không
tạo mốc milliseconds bằng 1000 hoặc duration bằng 0 sau làm tròn.

## Job và trạng thái

Manifest dự kiến có `schema_version`, `job_id`, `created_at`, `updated_at`, `source`,
`settings_snapshot`, `status`, `stage`, `artifacts`, `timings` và `error`.
Thời gian lưu dạng ISO 8601 có timezone, ưu tiên UTC; UI chuyển theo giờ máy.

```text
queued -> validating -> running -> completed
                    \-> failed
running -> cancelling -> cancelled
```

Các trạng thái kết thúc không tự đổi thành completed khi worker ném lỗi.
Ghi manifest atomically bằng file tạm rồi replace; snapshot cấu hình không chứa key.
Resume hiện kiểm tra source/options và dùng video/transcript/translation đã lưu hợp lệ;
chưa checkpoint tới mức từng câu trong batch đang dịch. Cấu trúc chính xác xem `12-url-workflow.md`.

## Artifact dự kiến

```text
output/<job_id>/
  job.json
  source.wav
  transcript.json
  translated.json
  subtitles.vi.srt
  tts/                 # chỉ khi bật giọng đọc
  voice.vi.wav         # chỉ khi bật giọng đọc
  translated.mp4       # chỉ khi có yêu cầu xuất video
```

Không ghi đè file nguồn. Tên job dùng ID an toàn trên Windows. Giữ intermediate ở
MVP để chẩn đoán, sau này thêm chính sách dọn dẹp.

## Cấu hình

Mẫu tại [`code/config.example.json`](../code/config.example.json).
File local tại `config.json` ở gốc và được Git bỏ qua.

| Nhóm | Trường | Quy tắc cần triển khai |
| --- | --- | --- |
| ASR | `whisper_model`, `device`, `compute_type` | Mặc định base/cpu/int8; validate tổ hợp thiết bị |
| Ngôn ngữ | `source_language`, `target_language` | auto → vi cho MVP |
| Dịch local | `ollama_url`, `ollama_model` | Mặc định loopback; timeout ở adapter |
| TTS | `generate_voice`, `tts_engine`, `piper_executable`, `piper_model`, `voice` | Mặc định không tạo voice; kiểm tra voice khi bật |
| Online | `allow_online_fallback`, `online_url`, `online_model` | Mặc định false; HTTPS cho endpoint ngoài máy |
| Live | `chunk_seconds` | Số dương; mặc định 5, benchmark trước khi chốt |
| Audio | `original_volume` | Trong đoạn 0..1 |
| File | `output_dir`, `cache_dir` | Resolve tương đối theo thư mục cấu hình |

Key API đọc qua `VIDEO_AI_API_KEY`, không ghi vào manifest/log.
UI/pipeline đã đọc các trường của workflow URL: output_dir, whisper_model, target_language,
ollama_url, ollama_model, device, compute_type, source_language. Các trường TTS/live/online
trong mẫu chưa được sử dụng. Lỗi cấu hình được hiển thị trong UI; file không bị ghi đè.
