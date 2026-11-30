# Workflow video và phụ đề hiện tại

Nguồn URL hoặc file local → tùy chọn → tự tải/nạp → nhận dạng → dịch → tạo/xuất → hoàn thành/chỉnh sửa.
Nhận diện tự động mở bảng chọn; tải/AI chỉ bắt đầu sau một lần bấm Bắt đầu tự động.

## Tùy chọn

| Chế độ | Tải/nạp | ASR | Dịch | SRT/JSON | MP4 |
| --- | --- | --- | --- | --- | --- |
| Chỉ tải | Có | Bỏ qua | Bỏ qua | Không | Giữ nguồn |
| Phụ đề gốc | Có | Có | Bỏ qua | Có | Nếu chọn |
| Dịch phụ đề | Có | Có | Có | Có | Nếu chọn |

Đích dịch VI/EN/JA/KO/ZH; UI chỉ VI/EN. Model Whisper và model Ollama chọn riêng.
Chất lượng tải chọn 480/720/1080/best theo định dạng nguồn; nguồn không có định dạng phù hợp có thể dùng luồng sẵn có.
yt-dlp tải/ghép luồng riêng qua FFmpeg. Deno đi kèm package/bundle.

## Thực thi

1. Debounce 700 ms, probe nền, token loại kết quả link cũ. Một probe tại một thời điểm.
2. Local file được kiểm tra bằng PyAV; file không audio chỉ dùng chế độ tải/nạp.
3. Snapshot options/config và preflight ở bước tùy chọn; local Ollama chỉ dùng endpoint loopback.
   Tạo giọng online yêu cầu consent; dịch sang ngôn ngữ đích với Windows offline kiểm tra giọng trước khi tải/ASR.
4. Whisper base mặc định CPU/int8, đọc media trực tiếp và cache model giữa các job.
5. Ollama dịch batch 8, `think=false`, context giới hạn; validate đủ ID, retry hữu hạn.
   HTTP async cho phép hủy request đang chờ, không khóa UI.
6. MP4 dùng H.264/AAC. Phụ đề trực tiếp ở dải dưới hình là mặc định; có thể chọn overlay với nền bán
   trong suốt hoặc track `mov_text` bật/tắt. Editor cho đổi kiểu và xuất lại mà không chạy AI.
   Tiến độ lấy từ engine; không có phần trăm thì indeterminate.
7. Player chỉ tải media khi Phát/tìm đoạn; caption preview lấy trực tiếp từ bảng sửa.

## Lưu trữ

```text
output/<job_id>/
  source.<ext>
  job.json                  # status, stage, created_at, timings, artifacts
  transcript.json           # checkpoint ASR
  translated.json           # checkpoint dịch
  translation-progress.json # các nhóm dịch đã lưu, fingerprint source/model/ngôn ngữ
  revisions/<revision>/
    subtitles.srt
    segments.json
    subtitled.mp4           # nếu chọn
    narration.wav           # nếu tạo giọng đọc
    voice-alignment.json    # thời gian/hệ số tăng tốc theo nhóm
cache/drafts/<job_id>.json   # bản nháp UI chưa xuất
```

Revision được dựng đầy đủ rồi manifest mới chuyển sang revision mới, tránh ghi đè bản cũ khi lỗi.
Video gốc luôn là bản tải/copy riêng; không sửa file local người dùng. ID segment ổn định;
editor thêm ID mới, xóa dòng và chỉnh text/time được. SRT sắp theo start, giữ đoạn chồng lấn.

## History và resume

History đọc manifest từ thư mục output đang chọn; bỏ qua manifest hỏng. Khi mở, artifact được kiểm tra
thuộc chính job đó; không đi theo đường dẫn vượt thư mục job. Job hoàn thành mở editor/draft;
job chưa xong mở trạng thái lỗi và cho tiếp tục.

Resume xác nhận source/options phù hợp, dùng lại video, transcript và bản dịch hợp lệ theo stage.
Nếu đổi source/options thì tạo job mới. Từng nhóm dịch hoàn thành được lưu atomically;
fingerprint nguồn/model/ngôn ngữ tránh dùng nhầm cache. Tiếp tục chỉ dịch các dòng còn thiếu.
Nhóm đang xử lý chưa hoàn thành có thể phải dịch lại.
Model/config mặc định lưu riêng trong JSON; ngôn ngữ UI lưu bằng QSettings.

## Hủy và đóng

Cancellation token kiểm tra giữa công việc, trong download hook, sau ASR segment và request dịch.
FFmpeg terminate/kill có cleanup. ASR inference/model download vẫn cooperative, có thể chưa dừng ngay.
Đóng app ghi draft, nhả video, yêu cầu hủy rồi đợi worker; không terminate QThread cưỡng bức.

## Chưa thuộc MVP

Piper, dịch trực tiếp, queue nhiều job, timeline đồ họa, cookie/login UI và playlist.
Các kiểu phụ đề trực tiếp và track mềm: [16-visible-subtitles.md](16-visible-subtitles.md).
Âm thanh/đọc phụ đề: [17-narration.md](17-narration.md).
Kiểm chứng thực tế và các giới hạn được ghi tại [13-validation.md](13-validation.md).
