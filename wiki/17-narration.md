# Âm thanh và giọng đọc — 0.2.0

## Tạo giọng khi đang dịch — 0.5.2, đã build 2026-12-02

Khi bật đọc phụ đề, nhóm dịch vừa commit được tạo giọng trong lúc dịch nhóm tiếp theo.
Bước xuất dùng lại cache WAV, giữ phân vai/cắt đoạn/nhóm chồng thời gian và giới hạn Edge 2, Windows 1.
Chi tiết, giới hạn tăng tốc và kiểm chứng: [32 — Dịch và tạo giọng song song](32-translation-speech.md).

## Bổ sung 0.3.3 — Edge ngắt kết nối 1006

Đã tái hiện `ConnectionClosedBeforeAudio`, mã 1006 và đã nhận `turn.start/response` trước khi lỗi.
Thử với câu mẫu tự soạn: hai giọng Việt thất bại trong khi Jenny tiếng Anh có audio;
câu ngắn/metadata khác có lúc hoạt động. Không xác định chắc nguyên nhân là quá tải giọng hay giới hạn theo IP.
[Upstream ghi nhận cùng loại lỗi](https://github.com/rany2/edge-tts/blob/master/TROUBLESHOOTING.md).

**Cập nhật 2026-11-30 (tối):** người dùng xuất 110 nhóm bị dừng ở nhóm 26 ("Tiểu tinh tinh", văn bản bình thường);
manifest giữ revision cũ không có giọng nên video xuất chỉ có phụ đề — đúng cơ chế rollback, không phải lỗi ghép audio.
Đo bằng câu mẫu tự soạn: Hoài My 3–4/6, Nam Minh 2/6, Aria (Anh) 6/6 thành công mỗi lần gửi; SentenceBoundary
và WordBoundary như nhau. Lỗi 1006 phía dịch vụ với giọng Việt, xảy ra độc lập theo từng lần gửi (~40–70%).
Với 3 lần thử: 8/12 câu mẫu thành công; 110 nhóm gần như chắc chắn dừng giữa chừng.
Đã đổi sang **16 lần thử/nhóm**, chờ 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 30, 30, 30, 30 giây (tối đa ~4,5 phút/nhóm,
bấm Dừng được). Đo lại 12 câu mẫu: **12/12**, câu khó nhất cần 5 lần. Thông báo hiển thị "lần x/16" và số lần thật.
Kiểm tra xuất từ bản sao job với 25 nhóm đã cache (không gọi mạng): MP4 có AAC, RMS 0,07–0,12 tại các nhóm có giọng,
im lặng sau đó khi tắt tiếng gốc. Trang kết quả báo rõ khi video đang xem chưa có giọng dù đã chọn giọng đọc.
Chưa chạy lại toàn bộ 110 nhóm của khách (cần người dùng bấm xuất vì gửi phụ đề lên dịch vụ online).

**Tối ưu lần 2 (cùng ngày):** người dùng vẫn thấy nhóm 28 bị ngắt 9 lần liền. Đo thêm bằng câu mẫu tự soạn:
- Request Việt hoặc có âm thanh sau ~0,5 giây, hoặc bị đóng 1006 ở ~2,8–3 giây (máy chủ chậm/hỏng phía Microsoft).
- Tỉ lệ thành công 23–70%, dao động theo thời gian; chờ 4 giây giữa request không tốt hơn 1 giây.
  Tắt metadata, đổi MP3 96k không giúp; Opus tệ hơn (0/8). Độ dài câu không nhất quán giữa các lượt đo.
- Timeline 60 request: 17/60 thành công, chuỗi lỗi dài nhất 8. 3 luồng song song: tỉ lệ mỗi request thấp hơn
  (23% so với 36%) nhưng số nhóm xong mỗi giây gấp ~2,2 lần.

Thay đổi: `EDGE_RETRY_DELAYS` = 1 giây ×9, 2 giây ×10, 5 giây ×10 (**30 lần thử**, ≤ 79 giây chờ/nhóm);
`EDGE_INTERVAL` 0,5 giây; `media/audio.py::_prefetch` tạo trước các nhóm chưa có cache, **2 nhóm song song**
với Edge (Windows vẫn tuần tự), rồi ghép theo đúng thứ tự thời gian. Lỗi đầu tiên dừng các nhóm còn lại, giữ cache
nhóm đã xong, không để file tạm; Dừng xử lý hủy cả hai luồng. Luồng phụ không gọi Qt: sự kiện qua hàng đợi.
Log không còn ghi từng lần thử lại (chỉ dòng trạng thái); "Đã tạo giọng đọc x/y" cập nhật trên một dòng.
Đo thật 30 nhóm câu mẫu: **30/30 xong trong 259 giây (8,6 giây/nhóm) dù 84 lần bị ngắt** (~26% request thành công);
110 nhóm ước tính ~16 phút ở chất lượng dịch vụ đó. Chưa chạy lại 110 nhóm của khách.

Không thể dùng giọng Việt offline "Microsoft An" của Windows: đó là giọng OneCore, còn app dùng System.Speech
(SAPI 5) chỉ thấy David/Zira trên máy này (registry OneCore có David/Mark/Zira). Hỗ trợ OneCore là việc riêng (F10C).

Trước đó: provider giữ tối đa 3 lần thử, giãn request tối thiểu 1 giây trong cùng tiến trình, backoff 3 rồi 8 giây.
SDK `max_retries=0` để không nhân thêm số lần thử bên trong. Sau lần đóng trước audio, thử metadata WordBoundary;
giữ nguyên nội dung/giọng và chuyển timing từ sang mốc hết câu theo dấu câu để vẫn áp dụng khoảng nghỉ.
Đây là cách phục hồi có giới hạn; kết quả A/B không chứng minh metadata là nguyên nhân duy nhất.
Không tự đổi giọng hoặc gửi sang dịch vụ khác. Không retry lỗi kết thúc bình thường nhưng không có audio,
vì có thể do văn bản/giọng; thông báo yêu cầu kiểm tra đoạn đó hoặc nghe thử giọng khác.

Mỗi lần thử tạo lại audio/metadata từ đầu. Audio không hoàn chỉnh bị loại, không được dùng làm cache/xuất video.
Đợi request/retry vẫn có hủy và chốt mạng/bản quyền. Hộp thoại nghe thử và log pipeline hiển thị lần thử/thời gian chờ.
Nếu vẫn lỗi, thông báo VI/EN cho biết giọng, mã lỗi, nhóm đang dừng và số nhóm trước đã giữ cache;
thử lại cùng text/giọng/options dùng cache như trước, không chạy lại phần giọng đã thành công.
Nếu đổi giọng hoặc sửa câu thì cache chỉ dùng lại khi khớp fingerprint.

Đã chạy provider thật với câu mẫu tự soạn, có consent trong options, không gửi phụ đề khách:

| Giọng | WAV 24 kHz mono PCM16 | Biên độ đỉnh | Phục hồi |
| --- | ---: | ---: | --- |
| Hoài My | 4,839 s | 21655 | Lần 2 |
| Nam Minh | 4,911 s | 22271 | Lần 2 |

Artifact QA ở `cache/edge-diagnostic-033/`; báo cáo `logs/edge-recovery-live-033.json`.
Chưa chạy lại toàn bộ 110 nhóm phụ đề khách hoặc đảm bảo mọi request/giọng/network.
EXE 0.3.3 đã build/cập nhật sau khi gom sửa đổi; giọng đọc đã nằm trong bản đóng gói.

## Cách dùng

1. Ở bước tùy chọn hoặc dưới bảng phụ đề, mở **Âm thanh & giọng đọc**.
2. Chọn **Tắt âm thanh gốc** để bỏ tiếng cũ; hoặc bỏ chọn và giảm thanh âm lượng nếu muốn giữ làm nền.
3. Bật **Tạo giọng đọc phụ đề khi xuất video**, chọn bộ đọc và **Nam / Nữ**.
4. Chỉnh tốc độ, cao độ, khoảng nghỉ giữa câu. Kiểm tra/sửa văn bản nghe thử và bấm **Nghe thử**.
5. Bấm **Áp dụng**, rồi **Bắt đầu tự động** cho video mới hoặc **Lưu / xuất lại video** cho video đã dịch.
6. Video có giọng đọc được lưu ở revision mới. **Mở video** phát bản xuất; **Mở thư mục kết quả**
   cho lấy MP4 và `narration.wav`. Player trong app cũng dùng audio đã xuất khi có chỉnh âm thanh.

Khi vừa bật tạo giọng đọc, hộp thoại chọn tắt tiếng gốc để tránh hai lời thoại chồng nhau;
có thể bỏ chọn nếu muốn trộn. Nút nghe/dừng nằm ngoài vùng cuộn để luôn truy cập được.
Thay lời hoặc thay giọng cần xuất lại để cập nhật audio; video gốc và bản xuất cũ được giữ.

## Giọng và quyền gửi dữ liệu

| Bộ đọc | Giọng | Yêu cầu |
| --- | --- | --- |
| Edge online | Tiếng Việt: Hoài My (nữ), Nam Minh (nam); có cặp giọng cho EN/JA/KO/ZH | Internet, bật **Cho phép tạo giọng online** |
| Windows offline | Giọng SAPI đã cài đúng ngôn ngữ và giới tính | Windows, giọng có sẵn trên máy; không tự chuyển qua online |

Mở hộp thoại không tạo request giọng nói. Online chỉ gửi **văn bản nghe thử** sau thao tác nghe thử,
hoặc **nội dung phụ đề** khi xuất có bật tạo giọng và có consent. Không gửi video tới dịch vụ TTS.
Thiếu consent được chặn cả ở domain lẫn provider, kể cả lời gọi nghe thử trực tiếp.
Danh sách giọng Việt đã kiểm tra bằng API; không giả tên/giới tính khi máy thiếu giọng offline.

Trên máy phát triển hiện có Microsoft David/Zira tiếng Anh; chưa có giọng Việt SAPI tương ứng.
Muốn dùng offline tiếng Việt, cần cài giọng tương thích và mở lại app. Piper/voice model local khác
vẫn chưa được tích hợp trong bản này.

## Nhịp đọc và căn thời gian

- Giọng neural tự đọc theo dấu câu. Tốc độ từ −50% tới +50%, cao độ từ −20% tới +20%.
- Khoảng nghỉ thêm 0–1000 ms: Edge dùng vị trí kết thúc câu từ metadata; Windows thêm nghỉ giữa các cụm dấu câu.
- Edge nhận prosody mặc định; tốc độ/cao độ được xử lý bằng FFmpeg tại máy để tránh lỗi dịch vụ với một số tổ hợp prosody.
- Giọng được tạo theo các nhóm phụ đề. Dòng chồng thời gian được gom để tránh hai giọng đọc cùng lúc.
- Nếu câu dài hơn khoảng cho phép tới nhóm tiếp theo, dùng `atempo` để tăng tốc, không cắt bỏ lời.
  Nhóm cần tăng tốc nhiều có thông báo trong log và hệ số trong `voice-alignment.json`.
- Thời điểm bắt đầu được đặt theo subtitle, có khoảng im lặng giữa các nhóm; narration WAV dài theo video.
  Đây là căn theo timestamp, chưa có lip-sync hoặc kiểm chứng khớp miệng.

Câu quá dài trong khoảng rất ngắn vẫn có thể nghe gấp. Rút gọn câu hoặc chỉnh tốc độ rồi nghe/xuất lại.
Không có preset diễn cảm/diễn xuất hay voice cloning; lựa chọn hiện tại điều khiển giọng, tốc độ, cao độ và nghỉ.

## Lưu trữ và hủy

`options.audio` trong manifest chứa lựa chọn âm thanh; manifest cũ mặc định giữ audio gốc và không TTS.
Revision mới có `narration.wav`, `voice-alignment.json`, SRT/segments và MP4 tương ứng.
Nếu không gắn chữ vào hình nhưng có chỉnh audio, vẫn xuất MP4 có âm thanh đã chọn.

Cache từng nhóm tại `cache/speech/<sha256>.wav`, gồm bộ đọc/giọng/ngôn ngữ/nội dung/tốc độ/cao độ/nghỉ.
Xuất tiếp dùng lại các nhóm đã tạo, đổi giọng hoặc text thì tạo lại phần tương ứng.
Cache chỉ chứa speech đã tạo, không tự gọi online khi mở app/hộp thoại.

Worker Qt xử lý synthesize/export; request online có hủy và retry hữu hạn, FFmpeg/PowerShell có hủy tiến trình.
Đóng hộp thoại khi đang tạo mẫu yêu cầu hủy và chờ thread kết thúc. Export lỗi không đổi manifest đang hoàn thành,
giữ source và revision cũ; cache nhóm hoàn thành vẫn dùng được. Không thay đổi execution policy toàn hệ thống.

## Kiểm chứng

**61 test đạt**: có kiểm tra spectrum/PCM thật cho mute/volume/mix/thay audio, căn thời gian, cache/resume,
rollback, consent, hủy online request, lỗi thiếu giọng trước download/ASR, UI VI/EN và preview phát đúng file xuất.

Trên máy thực đã tạo:

- Hoài My/Nam Minh tiếng Việt online, có chỉnh tốc độ/cao độ/nghỉ và WAV PCM không trống.
- David/Zira tiếng Anh offline; đã thử `SpeechSynthesizer` qua PowerShell không mở cửa sổ.
- Hai video mẫu 14 giây, nam và nữ, lời mẫu tự tạo + phụ đề trực tiếp; mute nguồn, H.264/AAC,
  narration WAV và manifest/audio options đọc lại đúng. Không gửi phụ đề video riêng của người dùng để thử.
- Ảnh UI VI/EN xác nhận các trường, permission và player dùng audio xuất mới; mở hộp thoại không request.

Bằng chứng local: `cache/tts-validation/report.json`, `videos-report.json`, `ui-report.json`,
`cache/source-speech-0.2.0.json`. Các clip/voice mẫu và cache không đóng gói trong bản phân phối.
`--smoke-speech` kiểm tra tạo giọng offline tiếng Anh và import Edge; không gửi văn bản online.
EXE 0.2.0 đã build/cập nhật và chạy smoke từ thư mục tạm thành công, gồm tạo giọng Windows thật,
import Edge 7.4.1, decoder/FFmpeg/Deno. Report `cache/packaged-0.2.0-final.json`;
checksum/version/test trong `dist/VideoAIStudio/BUILD_INFO.json`. Sau chỉnh bố cục cuối,
19 test narration/UI chạy lại đạt. Cấu hình, video và draft của bản portable cũ được giữ nguyên.

Giới hạn: dịch vụ online có thể lỗi mạng/đóng kết nối; retry hữu hạn rồi hiển thị lỗi, không âm thầm xuất thiếu giọng.
Chưa kiểm chứng mọi giọng/ngôn ngữ/máy Windows sạch, chưa có tách riêng nhạc nền khỏi lời gốc, chọn nhiều người nói,
timeline audio đồ họa hoặc chất lượng diễn cảm trên tập dữ liệu chuẩn. Tắt tiếng gốc cũng tắt nhạc/hiệu ứng gốc.

Tài liệu engine: [Edge-TTS](https://github.com/rany2/edge-tts),
[giọng tiếng Việt Microsoft](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support),
[Windows installed voices](https://learn.microsoft.com/en-us/dotnet/api/system.speech.synthesis.speechsynthesizer.getinstalledvoices),
[Windows SSML](https://learn.microsoft.com/en-us/dotnet/api/system.speech.synthesis.speechsynthesizer.speakssml).

## Bổ sung source 2026-12-01

Đã có gán nhân vật thủ công cho từng cue, hồ sơ nam/nữ/rate/pitch/pause và cache theo giọng.
TTS đổi mốc khi cắt đoạn xuất; chưa diarization/voice cloning/lip-sync, chưa build EXE mới.
Hướng dẫn và kiểm chứng tại [29-batch-voices-clips.md](29-batch-voices-clips.md).

Source mới giữ cả WAV narration hoàn chỉnh trong workspace; xuất lại dở được lưu ý định/cấu hình
và có thể tiếp tục sau khi đóng app. Video dài lấy voice/nhạc đúng timeline từng đoạn xuất,
không gọi lại nhóm TTS đã cache. Xem [30-resume-checkpoints.md](30-resume-checkpoints.md).
