# Wiki Video.O.T

Tài liệu làm việc cho việc triển khai bằng coding agent và chỉnh sửa thủ công.
Tạo ngày 2026-11-30. Các mô tả kiến trúc bên dưới là thiết kế dự kiến, trừ khi
[trang trạng thái](10-status.md) xác nhận đã triển khai và kiểm chứng.

| Tài liệu | Nội dung |
| --- | --- |
| [01 — Sản phẩm](01-product.md) | Mục tiêu, phạm vi MVP, hành trình sử dụng |
| [02 — Công nghệ](02-technology.md) | Stack, dependencies và lý do lựa chọn |
| [03 — Kiến trúc](03-architecture.md) | Module, hướng phụ thuộc và xử lý nền |
| [04 — Môi trường phát triển](04-development.md) | Cài đặt, chạy, lint, kiểm thử và chẩn đoán |
| [05 — Giao diện](05-interface.md) | Màn hình theo SVG, trạng thái và tương tác |
| [06 — Pipeline](06-pipeline.md) | Luồng video offline, fallback và dịch trực tiếp |
| [07 — Dữ liệu](07-data.md) | Segment, manifest, cấu hình và artifact |
| [08 — Lộ trình](08-roadmap.md) | Task theo thứ tự và tiêu chí nghiệm thu |
| [09 — Vibe coding](09-vibe-coding.md) | Cách giao task, prompt mẫu và bàn giao |
| [10 — Trạng thái](10-status.md) | Đã có gì, đã kiểm tra gì, quyết định đang mở |
| [11 — Ngôn ngữ giao diện](11-localization.md) | Đổi tiếng Việt/Anh, lưu lựa chọn và thêm bản dịch |
| [12 — URL workflow](12-url-workflow.md) | Dán link → tùy chọn → chạy tự động → chỉnh phụ đề |
| [13 — Kiểm chứng](13-validation.md) | Test, model thật, YouTube và số đo trên máy |
| [14 — Bản Windows](14-windows-release.md) | Portable EXE, build an toàn và smoke check |
| [15 — Quản lý AI và khôi phục dịch](15-ai-models-and-recovery.md) | Cài/tải/khởi động model, checkpoint nhóm và lỗi Ollama 500 |
| [16 — Hiển thị phụ đề](16-visible-subtitles.md) | Chữ luôn hiện dưới video, đè lên video với nền mờ và track bật/tắt |
| [17 — Âm thanh và giọng đọc](17-narration.md) | Nam/nữ, nghe thử, nhịp đọc, mute/mix tiếng gốc và xuất video |
| [18 — Nhận diện Video.O.T](18-branding.md) | Logo, tên hiển thị, icon EXE và giữ dữ liệu cũ |
| [19 — Bản quyền](19-licensing.md) | Sheets, Apps Script, ngày nhập tay, một thiết bị và offline |
| [20 — Ứng dụng quản lý Key](20-key-manager.md) | Ứng dụng riêng cho chủ sở hữu xem và sửa Google Sheets |
| [21 — Mất mạng và chức năng offline](21-offline-network.md) | Thông báo, khóa tính năng Internet và xác thực khi có mạng lại |
| [22 — Chạy nền và hàng đợi](22-background-queue.md) | Nhiều video chạy nền, kéo thả ưu tiên, thu nhỏ/đóng và chạy tiếp lần sau |
| [README gốc](reference-original-readme.md) | Bản lưu tài liệu trước khi tạo khung code |

Luồng đọc khi bắt đầu phiên: `../AGENTS.md` → `10-status.md` → `08-roadmap.md`
→ tài liệu chuyên đề của task. Không cần đọc lại toàn bộ wiki cho mọi thay đổi nhỏ.
