# Backlog triển khai

`[x]`: đã nghiệm thu phạm vi ghi rõ; `[-]`: có phần còn cần kiểm chứng; `[ ]`: mở rộng chưa triển khai.
MVP hiện tại là nguồn video → phụ đề → editor/xuất lại. Không đồng nhất MVP với toàn bộ lộ trình TTS/live.

## MVP đã hoàn thành

- [x] F00: Package, setup/run, tài liệu và quy ước agent.
- [x] F00C: Đổi tên hiển thị sang Video.O.T, dùng logo.png cho UI/cửa sổ/thanh tác vụ/EXE;
  tài nguyên trong bundle và metadata Windows, giữ cấu hình/ngôn ngữ/dữ liệu đã có.
- [x] F00A: UI VI/EN cập nhật tại chỗ, nhớ ngôn ngữ, không thay nội dung video.
- [x] F00B: Sidebar tiến độ 7 bước, nhận diện tự động và chạy toàn pipeline sau một lần chọn.
- [x] F01: Cấu hình/preflight cho chức năng hiện tại; AI Settings trong app, tìm model local,
  khởi động dịch vụ Ollama đã cài khi cần; giữ config cá nhân. Trường tương lai chưa dùng vẫn được giữ.
  Có hướng dẫn cài model VI/EN; nút khởi động dịch vụ/nạp model, kiểm tra đã cài/đang chạy,
  tải model Ollama và kiểm tra/tải Whisper, tiến độ và hủy trong worker nền.
- [x] F02: File picker local, metadata/kiểm tra video bằng PyAV, copy giữ nguồn, nhận dạng trực tiếp media.
  Không cần extract WAV/FFprobe riêng cho luồng này.
- [x] F03: Whisper lazy/cached model, CPU/int8, VAD, timestamp, xử lý không có lời nói.
  Đã chạy base trên clip giọng đọc tổng hợp; đánh giá giọng người tự nhiên là bước tiếp theo.
- [x] F04: Ollama local, batch, timeout/cancel/retry/ID validation; Qwen3.5 4B đã dịch thật bốn câu mẫu.
  Bản 0.1.1: JSON schema, khắc phục token repetition bằng chia nhóm, lưu từng nhóm dịch;
  đã hoàn thành tác vụ thực 110 dòng từng bị HTTP 500.
- [x] F05: SRT/JSON/revision/manifest; pipeline backend và UI với model thật đã chạy đầu-cuối.
- [x] F06: MP4 H.264/AAC/mov_text; player/seek/caption editor, nhận frame thật, tái xuất sau sửa.
- [x] F07: yt-dlp/Deno, chất lượng tải, ghép luồng; HTTP/DASH thật và YouTube 480p đã kiểm tra.
  Chưa bao quát mọi nguồn giới hạn vùng/đăng nhập.
- [x] F08: Sửa/thêm/xóa dòng, validation, xuất SRT, bản nháp, revision an toàn và không chạy lại AI.
- [x] F09: History mở lại tác vụ/bản nháp; tiếp tục checkpoint video/transcript/translation sau lỗi.
- [x] F18A: Phụ đề gắn trực tiếp: dải riêng dưới hình hoặc đè lên hình với nền đen bán trong suốt;
  chọn kiểu ở tùy chọn/editor, xuất lại không chạy AI, giữ SRT và track mềm tùy chọn.
- [x] F11A: Giọng đọc Edge/Windows, nam/nữ, tốc độ/cao độ/nghỉ, nghe thử, mute/mix tiếng gốc,
  timeline/cache, xuất MP4/WAV và phát đúng bản mới. Đã kiểm tra với giọng thật và audio/spectrum.
  Source 0.3.3: phục hồi lỗi 1006 bằng retry có backoff và metadata dự phòng cùng giọng;
  giữ nhịp nghỉ, không nhận audio dở dang, thông báo nhóm bị lỗi và dùng lại cache.
  WAV Hoài My/Nam Minh thật đã đạt bằng câu mẫu; chưa chạy toàn bộ 110 cue khách, **chưa build theo yêu cầu**.
- [x] F12A: Edge-TTS online có opt-in rõ ràng; chỉ gửi văn bản khi nghe thử/xuất, không tự fallback online.

## Bản phân phối

- [x] F22: 0.3.2 phát hiện offline, thông báo VI/EN, khóa tính năng Internet ở UI và backend;
  hủy request online, giữ chức năng local theo lease còn hạn; nối lại phải xác thực Key trước khi mở nút.
  Test chính sách/provider/UI, kết nối HTTPS thật và Whisper cache offline đã đạt;
  chưa ngắt card mạng thật hoặc thử trên một máy Windows sạch khác.
- [-] F21: Ứng dụng quản lý riêng `ungdungquanlykey` cho chủ sở hữu: xem/sửa Sheet, tạo Key,
  gia hạn/trạng thái/reset thiết bị; API quản trị có xác thực riêng và kiểm tra revision.
  Đã kiểm thử local; đã có URL trong cấu hình máy, còn xác minh deployment và quyền truy cập Google thực.
  1.1.0: Gen Key chống trùng, cấp Key dòng trống với revision, lịch chọn ngày và tự tính thời gian;
  có test ép trùng, xung đột, lịch/ngày nhuận/vĩnh viễn. Cần deploy Code.gs mới trên Google.
  1.1.1: Gen cục bộ tức thì, đối chiếu qua list cũ, tên tự do/chỉ kiểm tra trùng, lỗi trạng thái cụ thể;
  đã tái hiện Gen legacy lỗi invalid và kiểm tra đối chiếu mới với Google thật. Lưu tên yêu cầu deploy API v3.
  1.1.2: nền bg.png đồng bộ Video.O.T, bảng bán trong suốt/hộp thoại nền đặc; 23 test liên quan và smoke EXE đạt.
  Bản quản lý chính đã cập nhật, giữ settings DPAPI/kết nối; không sửa dữ liệu Google trong lần cập nhật giao diện.
- [-] F20: Đã triển khai bản quyền Sheets/Apps Script, UI VI/EN, chữ ký RSA, DPAPI, một thiết bị,
  ngày/trạng thái do chủ sở hữu nhập, offline có hạn và build thương mại tách khỏi bản phát triển.
  0.3.1: mọi lần mở kiểm tra trước MainWindow, không vào bằng cache trước khi kiểm tra xong,
  báo hết hạn/khóa/thu hồi và tự vào khi online hợp lệ; offline còn hạn phải xác nhận.
  Source/build mặc định đều bắt buộc Key. Đã có URL trong cấu hình máy; còn kiểm thử Google thực.
  Source 0.3.3: nhập/lưu Key một lần, nạp lại và hiện/ẩn Key; Xóa → Lưu mới → Kiểm tra,
  không xóa ô sau xác thực, giữ proof khi nhập lại Key cũ. 123 test đạt; **chưa build theo yêu cầu**.
  Người dùng đã cung cấp ảnh kích hoạt thật thành công; QA tự động dùng Key giả, không sửa binding khách.
- [-] F17: Đã có lockfile, spec/build script, portable EXE, guide/notices và smoke kiểm tra trên máy phát triển.
  Cần máy Windows sạch khác, bộ codec/thiết bị rộng hơn và quy trình ký số trước phân phối rộng.

## Mở rộng sau MVP

- [ ] F10: Piper CLI, voice tiếng Việt, giấy phép voice, nghe thử và đo duration.
- [ ] F10C: Đọc giọng Windows OneCore (WinRT `Windows.Media.SpeechSynthesis`) để dùng giọng Việt offline
  "Microsoft An" cài từ Cài đặt Windows; System.Speech hiện chỉ thấy giọng SAPI 5. Giảm phụ thuộc Edge online.
- [ ] F11B: Lip-sync, chọn nhiều người nói/voice theo câu và công cụ biên tập timeline giọng.
- [ ] F12B: Online translation/Azure có API key và opt-in; Edge không cần API key.
- [ ] F13: WASAPI loopback, chọn thiết bị, bounded queue và Stop cleanup.
- [ ] F14: Live ASR/dịch, overlap/dedup, p50/p95/drop benchmark.
- [ ] F15: TTS live có routing tránh vòng lặp.
- [-] F16: Đã có checkpoint resume, draft, revision và queue nhiều job (F24); chưa có timeline đồ họa, SQLite.
- [x] F24: Chạy nền nhiều video theo dây chuyền tài nguyên (tải 2, nhận dạng/dịch/giọng đọc/xuất 1), tối đa 3 video
  cùng lúc; hộp Tác vụ kéo thả ưu tiên, tạm dừng/chạy tiếp/xóa; xem tiến độ trực tiếp từ Tác vụ/Lịch sử; đóng cửa sổ
  hỏi thu nhỏ xuống khay hay đóng hẳn; khôi phục tác vụ dở ở lần mở sau. Đã test local; chưa đo với model thật nhiều
  video cùng lúc. Xem `22-background-queue.md`.
  2026-12-01: đã sửa Đóng hẳn không hủy edit/export và resume trước thread-finished làm queued→failed.
  Ba ca regression mới bằng worker thật đạt; 187 Python + 25 JavaScript đạt, EXE 0.3.3 đã build/kiểm tra và cập nhật.
- [ ] F18B: Export profiles, diarization/tách nhạc.
- [-] F19A: Nút i/Kiểm tra/Tải xuống cho Hy-MT3 1.8B, NLLB 600M, M2M100 418M trong Cài đặt AI;
  tải file ghim commit vào cache Hugging Face, đối chiếu kích thước, xác nhận trước khi tải.
  Đã test local và kiểm tra metadata/file nhỏ thật; chưa tải trọn model lớn trên máy thật.
- [ ] F19B: Tích hợp ba model vào pipeline dịch và cho phép chọn: Hy-MT3 qua llama.cpp/Ollama
  (GGUF, prompt riêng của Tencent), NLLB/M2M100 qua CTranslate2 (cần tokenizer sentencepiece).
  NLLB là CC-BY-NC-4.0: không bật trong bản thương mại nếu chưa có giấy phép khác.
- [x] F23A: Đăng bán tự động qua nút "Nền tảng" (header) và "Đăng lên nền tảng" (bước 07): TikTok,
  Facebook Fanpage (Meta Business Suite), Facebook trang cá nhân. App tách hashtag từ tiêu đề, cho sửa
  caption (giữ riêng từng nền tảng), lưu `publish/<nền tảng>.txt`, sao chép clipboard, mở thư mục MP4 và
  trang đăng trên trình duyệt mặc định; người dùng tự tải lên, dán và bấm Đăng/Lên lịch. Không đăng nhập,
  không gửi dữ liệu, không tự bấm; khóa khi đang xử lý, mất mạng chỉ khóa mở trang đăng.
  Đã test local và kiểm tra ba URL trả HTTP 200; chưa đăng thử bằng tài khoản thật.
- [x] F22B: Trạng thái mạng dạng chấm màu cạnh Video.O.T, bỏ nút Kiểm tra kết nối (cửa sổ chính, Bản quyền);
  đỏ kèm lời nhắc kiểm tra Internet khi mất mạng, bấm chấm để kiểm tra lại.
- [ ] F23B: Đăng/lên lịch qua API chính thức: Facebook Graph API cho Fanpage (app review),
  TikTok Content Posting API (cần audit; chưa audit chỉ đăng riêng tư). Trang cá nhân Facebook
  không có API đăng. Không làm tự động bấm trình duyệt vì vi phạm điều khoản nền tảng.

Ưu tiên kiểm chứng tiếp: giọng nói tự nhiên/nhiều ngôn ngữ, video dài, codec và máy sạch.
Bằng chứng hiện có ở `13-validation.md`; không suy ra chất lượng AI tổng quát từ một clip mẫu.
