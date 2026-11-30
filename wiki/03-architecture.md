# Kiến trúc dự kiến

Workflow URL đã có triển khai theo ranh giới dưới đây. Chi tiết hành vi hiện tại ở
`12-url-workflow.md`; module `live` và các mục TTS/online vẫn là thiết kế tương lai.

## Hướng phụ thuộc

```text
Qt UI / worker adapter
         |
         v
Application services -----> Provider contracts
         |                         ^
         v                         |
Domain entities             Local / online adapters
         ^                         |
         +----------- Media / storage helpers
```

UI gửi yêu cầu cho service, nhận sự kiện tiến độ/kết quả/lỗi. Domain chứa dữ liệu
và quy tắc thuần Python. Service không biết widget; provider không cập nhật UI.
`app.py` chịu trách nhiệm ghép các thành phần khi các adapter đã được triển khai.

## Module

| Package | Đầu việc chính | Tránh đặt vào đây |
| --- | --- | --- |
| `ui` | Màn hình, điều hướng, worker Qt, presenter | Logic dịch, gọi FFmpeg trực tiếp trong slot UI |
| `domain` | Segment, Job, trạng thái, validation | Qt, HTTP, thao tác filesystem |
| `services` | Pipeline, cancellation, fallback policy | Widget hoặc lệnh FFmpeg rải rác |
| `providers` | Hợp đồng và adapter ASR/dịch/TTS/download | Quyết định bật online thay người dùng |
| `media` | FFmpeg runner, metadata, SRT, audio alignment | Logic điều hướng màn hình |
| `storage` | Cấu hình, manifest, cache, lịch sử | Lưu API key vào JSON |
| `live` | Capture, buffer, dedup, điều phối stream | Dùng queue tăng vô hạn |

## Xử lý nền

- MVP xử lý một job tại một thời điểm. Dùng worker QObject/QThread hoặc Qt thread pool.
- Mọi cập nhật widget chạy trên main thread thông qua Qt signal.
- Tải model theo nhu cầu, tái sử dụng giữa job; không tải khi vừa mở app.
- Hủy cooperative giữa các bước; subprocess phải có chính sách terminate/cleanup rõ ràng.
- Request mạng có timeout. Không cam kết hủy tức thì trong inference đang chạy.
- Shutdown dừng capture, đánh dấu hủy và chờ worker theo giới hạn xác định.

## Hợp đồng sẽ tạo ở task pipeline

- ASR: audio → danh sách segment có timestamp và ngôn ngữ nguồn.
- Translation: segment nguồn + ngôn ngữ đích → segment dịch giữ định danh/thời gian.
- TTS: văn bản + voice → đường dẫn audio và duration thật.
- Download: URL → đường dẫn media local và metadata.
- Progress: `job_id`, `stage`, tiến độ trong stage, thông điệp ngắn.
- Cancellation token: service và adapter kiểm tra tại ranh giới công việc.

Hợp đồng downloader/transcriber/translator hiện có trong `providers/contracts.py`,
dùng `Options`, `Segment`, `Progress`, `JobResult` từ domain. TTS/capture chưa triển khai.
