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
| [23 — Nền phụ đề và nhạc nền](23-caption-and-music.md) | Kích thước/màu/độ mờ nền, chữ và trộn nhạc local |
| [24 — Tải Douyin](24-douyin-download.md) | Link Jingxuan/modal_id, chọn cookie local và giới hạn kiểm chứng |
| [25 — Tiến độ từng bước](25-step-progress.md) | Phần trăm, đồng hồ và ước tính thời gian còn lại theo tác vụ |
| [26 — Link chia sẻ RedNote](26-rednote-share.md) | Giữ token/query, tự nhận dạng hostname và chọn video dọc |
| [27 — Hỗ trợ và đăng ký](27-support-registration.md) | Phiên bản, QR Zalo trước kích hoạt; thay đổi local chưa build |
| [28 — Theme cố định](28-fixed-theme.md) | Nền ảnh toàn app, màu chữ/control riêng, không theo palette Windows |
| [29 — Hàng loạt, nhân vật, cắt/khung](29-batch-voices-clips.md) | Ưu tiên 2–4–6: nguồn/cấu hình chung, giọng theo cue và xuất đoạn video |
| [30 — Lưu và tiếp tục tác vụ](30-resume-checkpoints.md) | Giữ phần trăm, ASR từng câu, giọng và xuất video theo đoạn sau khi đóng app |
| [31 — Cài đặt khi chạy và CPU/GPU](31-ai-device-runtime.md) | Chỉ xem cấu hình khi có tác vụ, kiểm tra phần cứng và thiết bị model thực |
| [32 — Dịch và tạo giọng song song](32-translation-speech.md) | Tạo/cache giọng từ nhóm dịch vừa xong, dùng lại khi xuất và tiếp tục tác vụ |
| [33 — Tối ưu và đo tốc độ](33-speech-speed.md) | Tránh tổng hợp trùng, decode không spawn FFmpeg từng câu và chẩn đoán ASR/dịch chậm |
| [34 — Key thử dùng chung nhiều máy](34-shared-trial-key.md) | Owner 1.2.0/API v4, cùng hạn C–D, giữ Key paid một máy và hướng dẫn triển khai |
| [35 — Cấu hình và đề xuất model](35-hardware-recommendations.md) | Tự đọc CPU/RAM/GPU/VRAM, đề xuất thiết bị và model, áp dụng/lưu có chủ đích |
| [36 — Bộ cài thành phần GPU](36-gpu-components.md) | NVIDIA tải/cài thư viện, nhận ba hãng GPU, driver đúng hãng và giới hạn AMD/Intel |
| [37 — Nhận dạng chờ lâu](37-asr-waiting.md) | Thiết bị thực, trạng thái chờ SDK, ETA và tiếp tục khi đổi CPU/GPU; đã build 0.5.5 |
| [38 — Ollama CUDA/PTX](38-ollama-cuda-toolchain.md) | Lỗi runner ở bước dịch, tương thích driver GTX 1080 và hướng dẫn khôi phục |
| [39 — Phiên bản driver và Ollama](39-driver-versions.md) | NVAPI đọc driver, ngưỡng tài liệu, link cập nhật và phiên bản dịch vụ local |
| [40 — Di chuyển phụ đề](40-caption-position.md) | Kéo lên/xuống, vị trí %, preset, lưu tác vụ/draft và xuất video |
| [41 — Nội dung đăng và khám phá](41-content-and-discovery.md) | AI đọc phụ đề, đề xuất bài đăng, tìm link nhiều nền tảng, từ khóa Trung/Anh và thư viện ý tưởng |
| [42 — Tìm ngầm trên nền tảng](42-platform-background.md) | Browser riêng đọc link vào bảng, hủy/lỗi dọn session và đóng trước 100%; YouTube live đã đo |
| [43 — Chất lượng Khám phá](43-discovery-quality.md) | Tìm kết hợp, bổ sung khi thiếu, xếp khớp tiêu đề và ba từ khóa khách; số đo và giới hạn từng nguồn |
| [44 — Telegram riêng từng khách](44-telegram.md) | Ghép bot/tài khoản, nhận link/chọn cấu hình, hàng đợi và gửi video/bản nhẹ giữ gốc |
| [45 — Tên tác vụ và đăng nhập Khám phá](45-task-names-and-platform-login.md) | Tên theo ngày giờ/thời lượng, phiên đăng nhập Douyin/Rednote được lưu và dùng lại khi tìm |
| [46 — Nội dung đăng trả về Telegram](46-telegram-post-text.md) | Tiêu đề/hashtag, nút copy, AI local theo revision, gửi lại chữ riêng và phục hồi |
| [47 — Edit video](47-video-editor.md) | Timeline cắt/tách/đổi thứ tự/ghép, phụ đề theo đoạn, kéo vị trí và xuất có checkpoint |
| [48 — Video từ ảnh](48-images-to-video.md) | Nền/ảnh gốc cố định, OCR local/nguyên văn/dịch, giọng và ảnh đổi theo thời lượng thật |
| [49 — Mẫu bình luận đọc](49-comment-video-layout.md) | Ảnh gốc toàn khung, thẻ giữa màn hình, vùng riêng từng ảnh, intro và lọc nội dung bình luận |
| [50 — Nền phụ đề tự co giãn](50-adaptive-subtitle-cover.md) | OCR local dò chữ gốc, co nền theo từng câu, vùng dò/khoảng đệm và xuất có checkpoint |
| [51 — Album Douyin thành video](51-douyin-albums.md) | Tải ảnh đúng thứ tự, ghép MP4 với nhạc gốc, cache/resume và ưu tiên nguồn ảnh hiển thị |
| [52 — Khung che và chữ](52-editable-cover.md) | Nền trắng/chữ sửa được, kéo vị trí/kích thước, xuất video và ảnh album theo revision |
| [53 — API đăng bài cũ](53-social-publishing.md) | Tham chiếu OAuth/Apps Script, đã thay bằng luồng OpenClaw |
| [54 — Đăng bài bằng OpenClaw](54-openclaw-publishing.md) | Trình duyệt riêng, model do khách cấu hình, nơi đăng/lịch/kết quả, đối chiếu và tránh đăng trùng |
| [55 — Đăng nhiều nơi và Telegram](55-multi-platform-telegram.md) | Fanpage/Shorts/TikTok, nhiều Page, menu chọn video/đích, xác nhận bền vững và link từng nơi |
| [56 — Luồng từng nơi đăng](56-publishing-workflow.md) | Tám bước, thời gian/lỗi thật, theo dõi dòng đang chạy và thứ tự batch trước khi chuyển nơi |
| [57 — Thư viện giọng đọc](57-voice-library.md) | Giọng có tên, nghe thử, catalogue Edge, giọng Windows và tải Piper offline CPU |
| [58 — VieNeu 25 giọng Việt](58-vieneu-voices.md) | Tải một bộ chung, chọn nam/nữ/vùng miền, gồm Adam bựa; offline CPU và bộ chạy riêng |
| [README gốc](reference-original-readme.md) | Bản lưu tài liệu trước khi tạo khung code |

Luồng đọc khi bắt đầu phiên: `../AGENTS.md` → `10-status.md` → `08-roadmap.md`
→ tài liệu chuyên đề của task. Không cần đọc lại toàn bộ wiki cho mọi thay đổi nhỏ.
