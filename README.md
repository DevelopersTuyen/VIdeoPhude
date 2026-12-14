# Video.O.T — Windows 0.5.12

**0.5.12 đã build (14/12/2026):** thư viện giọng đọc, 25 giọng Việt VieNeu có Adam bựa,
lọc vùng/nam nữ, nghe thử và tải offline; Piper/Edge/Windows và các sửa lỗi đăng Fanpage.
1082 kiểm thử đạt; EXE, ZIP giải nén mới và cổng bản quyền đã kiểm tra trên Windows.

Gói local gửi khách: `dist/Video.O.T-0.5.12-Windows-x64-20261214-210659.zip`. Giải nén toàn bộ, mở `Video.O.T.exe`, giữ `_internal` bên cạnh.
Repo lưu mã nguồn/tài liệu; model, dữ liệu riêng và binary build không commit vào Git.
Hướng dẫn [thư viện giọng](wiki/57-voice-library.md), [25 giọng VieNeu](wiki/58-vieneu-voices.md),
[bản Windows và giới hạn kiểm chứng](wiki/14-windows-release.md).

## Lịch sử 0.5.10

**0.5.10 đã build:** Telegram trả thêm tiêu đề/hashtag sau video, có nút Sao chép và gửi lại riêng phần chữ.
AI local dựa trên phụ đề/bài đã lưu, có cache và fallback metadata; giữ Key và dữ liệu portable.
665 Python + 37 API đạt, EXE/ZIP đã kiểm tra. Gửi khách [ZIP Windows 0.5.10](dist/Video.O.T-0.5.10-Windows-x64-20261205-090726.zip);
giải nén toàn bộ rồi mở `Video.O.T.exe`. Xem [hướng dẫn và giới hạn](wiki/46-telegram-post-text.md).

## Lịch sử 0.5.9

**0.5.9 đã build:** tên tác vụ theo ngày giờ/thời lượng/tiêu đề; Khám phá có Kiểm tra đăng nhập và
Mở trình duyệt đăng nhập Douyin/Rednote, lưu phiên để dùng khi tìm. 648 Python + 37 API đạt;
EXE/ZIP đã kiểm tra, Key và dữ liệu portable giữ nguyên.
Gửi khách [ZIP Windows 0.5.9](dist/Video.O.T-0.5.9-Windows-x64-20261205-000327.zip); giải nén toàn bộ rồi mở `Video.O.T.exe`.
Xem [hướng dẫn và giới hạn kiểm chứng](wiki/45-task-names-and-platform-login.md).

## Lịch sử 0.5.8

**0.5.8 đã build:** mỗi khách kết nối bot Telegram riêng, gửi link/chọn cài đặt từ chat,
nhận thông báo và video khi hoàn tất. Video lớn tạo bản nhẹ gửi Telegram, giữ nguyên bản gốc trên PC.
Máy/ứng dụng phải đang chạy; có thể thu xuống khay. Xem [thiết lập Telegram](wiki/44-telegram.md).
633 Python hồi quy và các lượt kiểm tra liên quan đạt; EXE/ZIP đã kiểm tra, Key/dữ liệu portable giữ nguyên.
Chưa có Token để kiểm chứng bot thật; Telegram trong phép tích hợp dùng fixture.
Gửi khách [ZIP Windows 0.5.8](dist/Video.O.T-0.5.8-Windows-x64-20261204-221937.zip); giải nén toàn bộ rồi mở `Video.O.T.exe`.

## Lịch sử 0.5.7

**0.5.7 đã build:** sửa Khám phá ít/sai video, kết hợp nguồn và tìm bổ sung, xếp khớp tiêu đề,
hiển thị số video từng nền tảng. Ba từ khóa khách đã thử đều có 10 YouTube trên source/UI.
606 Python hồi quy và 120 ca liên quan đạt; EXE/ZIP đã kiểm tra, Key và dữ liệu portable giữ nguyên.
Gửi khách [ZIP Windows 0.5.7](dist/Video.O.T-0.5.7-Windows-x64-20261204-184436.zip); giải nén toàn bộ rồi mở `Video.O.T.exe`.
TikTok/Douyin/Rednote vẫn có thể bị chặn/xác minh; xem [bằng chứng và giới hạn](wiki/43-discovery-quality.md).

## Lịch sử 0.5.6

**0.5.6 đã build:** AI đề xuất nội dung đăng từ phụ đề, Khám phá theo từ khóa Việt/Anh/Trung,
tìm ngầm trong trình duyệt và lưu ý tưởng. 571 Python + 37 API đạt; EXE và ZIP giải nén đã kiểm tra.
Gửi khách [ZIP Windows 0.5.6](dist/Video.O.T-0.5.6-Windows-x64-20261204-180046.zip); giải nén toàn bộ rồi mở `Video.O.T.exe`.
Xem [hướng dẫn nguồn tìm và giới hạn](wiki/42-platform-background.md) và [bản Windows](wiki/14-windows-release.md).

**0.5.5 đã build:** kéo vị trí phụ đề, trạng thái chờ ASR/checkpoint đổi thiết bị, cảnh báo driver/Ollama. 486 Python + 37 API đạt. ZIP gửi khách: [`dist\Video.O.T-0.5.5-Windows-x64-20261204-120455.zip`](dist/Video.O.T-0.5.5-Windows-x64-20261204-120455.zip). Xem [bản Windows](wiki/14-windows-release.md).

**0.5.4 đã build:** bộ cài thư viện NVIDIA theo nhu cầu, nhận ba hãng GPU và driver đúng hãng. AMD/Intel Whisper tạm CPU. Xem [bộ cài GPU](wiki/36-gpu-components.md).

**0.5.3 đã build:** Edge/Chrome/Cốc Cốc, hướng dẫn CUDA và tự đề xuất cấu hình/model trong Cài đặt AI.
Xem [bản Windows và ZIP gửi khách](wiki/14-windows-release.md).

Dán link hoặc chọn video trên máy → chọn nhu cầu → ứng dụng tự tải/nạp, nhận dạng,
dịch và tạo phụ đề → xem video, chỉnh phụ đề rồi lưu/xuất lại.
Sidebar thể hiện tiến độ 7 bước. Giao diện **Tiếng Việt / English** đổi ngay và nhớ lựa chọn.

Repository chứa mã nguồn, kiểm thử, wiki và tài nguyên giao diện. Thư mục `dist/` được tạo khi build;
video/model/cache, `.venv` và cấu hình/khóa riêng trong `.private/` không được đưa lên GitHub.
Sau khi clone, dùng các script setup/run/build bên dưới và cấu hình bản quyền theo [hướng dẫn](license-server/README.md).

## Mở ứng dụng

**Bản portable đã tạo:** [`dist/VideoAIStudio/Video.O.T.exe`](dist/VideoAIStudio/Video.O.T.exe).
Giữ thư mục `_internal` bên cạnh EXE. Không cần Python để mở bản này.
Logo dùng `logo.png` của dự án, có ở giao diện, cửa sổ/thanh tác vụ và biểu tượng EXE.

Từ 0.3.1, mỗi lần mở đều kiểm tra Key trước khi vào màn hình xử lý.
Chưa kích hoạt, hết hạn, khóa hoặc thu hồi sẽ được báo ngay trong cửa sổ Bản quyền.
Key đã lưu phải kiểm tra online xong; nếu hợp lệ tự mở ứng dụng. Mất mạng chỉ cho tiếp tục
bằng giấy phép offline có chữ ký còn hạn và hiển thị hạn đó để xác nhận.

**0.3.3:** Bản quyền có **Lưu Key**, **Xóa Key** và nạp lại Key đã lưu.
Chỉ nhập một lần rồi Lưu → Kiểm tra / cập nhật hạn; bật Hiện Key để xem. Thay Key bằng Xóa → nhập mới → Lưu → kiểm tra.
Nút **Tác vụ** quản lý nhiều video chạy nền; đóng hẳn dừng cả xử lý và xuất lại. Chạy tiếp đợi luồng cũ
kết thúc trước khi khởi động lại, giữ checkpoint đã có. Có chấm mạng, nền ảnh, catalog tải model và chuẩn bị bài đăng.

Mã nguồn 0.3.3 cũng cải thiện lỗi giọng Edge 1006: thử lại có khoảng nghỉ và metadata dự phòng,
hiển thị nhóm lỗi, giữ cache giọng đã tạo. Đã tạo WAV thật bằng cả Hoài My/Nam Minh với câu mẫu;
dịch vụ online vẫn có thể tạm lỗi. Chi tiết tại [âm thanh và giọng đọc](wiki/17-narration.md).

Từ 0.3.2, mất Internet sẽ hiện thông báo và khóa nhập/tải link, tải model, giọng đọc online.
Video trên máy, model đã tải đầy đủ, Ollama local và giọng Windows vẫn dùng được khi giấy phép
offline còn hạn. Khi có mạng lại, ứng dụng kiểm tra bản quyền trước khi mở lại chức năng online.
Bấm chấm mạng để kiểm tra lại; xem [chế độ offline](wiki/21-offline-network.md).

Chạy từ mã nguồn trên Windows 10/11, Python 3.12 x64:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

Setup dùng dependency đã chốt tại `code/requirements-windows.lock.txt`, giữ config cá nhân,
không tải model khi mở app. FFmpeg và Deno được cài cùng dependency xử lý và có trong bản portable.

## Cách dùng

1. Dán link; sau khoảng 700 ms không nhập thêm, app tự nhận diện. Hoặc bấm **Chọn tệp**.
2. Chọn **Dịch và tạo phụ đề**, **Phụ đề theo tiếng gốc**, hoặc **Chỉ tải video**.
3. Nếu dịch, chọn ngôn ngữ đích VI/EN/JA/KO/ZH và mô hình Ollama. **Tìm mô hình** đọc model có sẵn trên máy.
4. Chọn chất lượng tải và có gắn phụ đề vào MP4 hay không, bấm **Bắt đầu tự động** một lần.
5. Khi xong, bấm **Phát** để xem; bấm đúp thời gian để tìm đoạn, sửa/thêm/xóa dòng rồi **Lưu / xuất lại video**.
6. **Xuất SRT** để lưu phụ đề ra nơi khác. **Lịch sử** mở lại tác vụ/bản nháp hoặc tiếp tục từ checkpoint sau lỗi.

Nguồn tải có định dạng nào quyết định chất lượng lấy được; nguồn chỉ có một định dạng có thể
giữ định dạng đó. Video/audio riêng được ghép bằng FFmpeg. MP4 dùng H.264/AAC.
Chọn **Cách gắn phụ đề** trước khi chạy hoặc ngay dưới editor rồi **Lưu / xuất lại video**:

- **Chữ luôn hiển thị ở dưới video** (mặc định): thêm dải nền bên dưới hình, chữ được gắn trực tiếp.
- **Đè lên video**: chữ trắng đậm, viền tối trên nền đen bán trong suốt ở phía dưới hình;
  nền xuất hiện theo thời gian phụ đề. Giữ nguyên kích thước video nếu kích thước nguồn là số chẵn.
- **Phụ đề bật/tắt**: dùng track `mov_text`, cần bật phụ đề trong trình phát hỗ trợ.

Hai kiểu đầu mở video là thấy chữ, không cần bật track. Có thể xuất lại video cũ bằng phụ đề đã có,
không chạy lại AI. **Không gắn chữ vào video** lưu SRT riêng; nếu đã chọn chỉnh audio,
vẫn xuất MP4 có âm thanh đã chọn.
Trong **Âm thanh & giọng đọc**, có thể tắt tiếng gốc, giảm âm lượng làm nền hoặc thay bằng giọng đọc phụ đề.

## Giọng đọc phụ đề

**0.4.0:** Có **Tùy chỉnh nền & chữ phụ đề** ở bước tùy chọn và dưới editor: rộng/cao tối thiểu,
màu/độ đậm nền, màu/cỡ chữ, kèm bố cục xem thử. Cửa sổ âm thanh có **Nhạc nền** để chọn file local,
nghe thử, chỉnh âm lượng và lặp; trộn cùng tiếng gốc/giọng đọc hoặc chỉ giữ nhạc.
Áp dụng rồi **Lưu / xuất lại video**. Xem [nền phụ đề và nhạc nền](wiki/23-caption-and-music.md).

**0.4.1:** Nhận link Douyin Jingxuan/modal_id và menu chọn file cookie Netscape local,
chỉ dùng cho Douyin trong phiên ứng dụng. Link thử thật hiện yêu cầu cookie mới;
chưa nghiệm thu tải MP4 Douyin với phiên người dùng. Xem [hướng dẫn tải Douyin](wiki/24-douyin-download.md).

**0.4.2:** Mỗi bước có %, thời gian đã chạy và còn lại ước tính; giữ thời gian khi xong,
không cộng thời gian chờ tài nguyên/tạm dừng. FFmpeg báo tiến độ thật; không tự tăng % khi engine
chưa có số đo. Xem [tiến độ từng bước](wiki/25-step-progress.md).

**0.4.3:** Bảng Tác vụ mặc định **Mới nhất trước** theo ngày tạo, có hiển thị ngày giờ.
Chọn **Ưu tiên xử lý** để kéo thả thứ tự chạy; xem [tiến độ và bảng Tác vụ](wiki/25-step-progress.md).

**0.4.4:** Dán nguyên link chia sẻ RedNote, tự chuẩn hóa hostname và giữ nguyên đuôi/xsec_token.
Ưu tiên luồng video dọc đúng chất lượng trước bản gốc không rõ kích thước; xem [tải RedNote](wiki/26-rednote-share.md).

**0.4.5:** Theme cố định cho toàn ứng dụng, giữ ảnh nền trên màn hình chính và các cửa sổ;
thêm phiên bản/Hỗ trợ và Đăng ký sử dụng trước nhập Key, mở đúng QR Zalo đã đóng gói.
Xem [giao diện cố định](wiki/28-fixed-theme.md) và [hỗ trợ/đăng ký](wiki/27-support-registration.md).

**0.5.2:** dịch và tạo giọng song song; câu trùng dùng chung ghi âm, giảm xử lý âm thanh thừa.
EXE/ZIP đã build và kiểm tra; bật giọng đọc trước khi xử lý. Xem [bản Windows](wiki/14-windows-release.md).

**0.5.1:** xem Cài đặt AI khi tác vụ chạy, kiểm tra CPU/GPU và thiết bị Whisper thực tế.
EXE/ZIP đã build và kiểm tra; xem [bản phát hành Windows](wiki/14-windows-release.md).

**0.5.0:** tải Douyin bằng phiên khách Edge/Chrome, không cần nhập cookie/token; đã bỏ menu Cookie Douyin.
Deno và tệp hỗ trợ có trong bundle, khách không cần cài Node.js. Có xử lý hàng loạt, phân vai giọng
thủ công, cắt/đổi khung, nút Tác vụ mới và giữ %/checkpoint sau khi đóng ứng dụng.
Xem [tải Douyin](wiki/24-douyin-download.md), [hướng dẫn 2–4–6](wiki/29-batch-voices-clips.md),
[tiếp tục tác vụ](wiki/30-resume-checkpoints.md). Bản portable và ZIP 0.5.0 đã build/kiểm tra.

1. Mở **Âm thanh & giọng đọc** ở bước tùy chọn hoặc dưới bảng chỉnh phụ đề.
2. Bật **Tạo giọng đọc phụ đề khi xuất video**, chọn nam/nữ và bộ đọc.
3. **Edge online** có Hoài My (nữ) / Nam Minh (nam) cho tiếng Việt. Bật **Cho phép tạo giọng online**
   nếu đồng ý gửi văn bản nghe thử/phụ đề tới dịch vụ Microsoft. Video không được gửi.
4. **Giọng Windows offline** dùng giọng hệ thống đã cài, theo đúng ngôn ngữ và giới tính;
   máy thiếu giọng sẽ báo lỗi, không tự chuyển sang online.
5. Chỉnh tốc độ, cao độ và nghỉ giữa câu; sửa văn bản nghe thử rồi bấm **Nghe thử**.
6. Chọn **Tắt âm thanh gốc** hoặc bỏ chọn và giảm âm lượng tiếng gốc để làm nền.
7. **Áp dụng**, rồi **Bắt đầu tự động** hoặc **Lưu / xuất lại video**. MP4 có giọng đọc nằm trong
   revision mới, kèm `narration.wav`. Nút Phát trong app dùng bản xuất mới khi đã chỉnh âm thanh.

Giọng tự ngắt nhịp theo dấu câu. Câu dài có thể được tăng tốc để khớp thời gian phụ đề;
chỉnh câu/tốc độ rồi xuất lại nếu nghe quá nhanh. Các câu đã tạo được cache để dùng lại khi xuất tiếp.
Chi tiết và giới hạn: [17 — Âm thanh và giọng đọc](wiki/17-narration.md).

Bản nháp tự lưu. Chỉnh sửa tạo revision mới; lỗi xuất không ghi đè bản đã lưu hoặc video gốc.
Kết quả nằm trong `output/<job_id>/`, caption/video xuất trong `revisions/<revision>/`.
Cài đặt AI và thư mục kết quả đổi trong app, không cần sửa JSON thủ công.
Các nhóm phụ đề đã dịch được lưu dần; tiếp tục sau lỗi sẽ dịch các dòng còn thiếu.

## Mô hình AI

Cần cài [Ollama](https://ollama.com/download) và có model dịch trên máy, mặc định `qwen3.5:4b`.
Mở **Cài đặt AI → Model và hướng dẫn** để xem hướng dẫn cài Ollama,
**Khởi động Ollama**, **Kiểm tra model**, **Tải model** và **Khởi động model**.
Danh sách phân biệt model đã cài với model đang nạp trong bộ nhớ. Bấm **Lưu cài đặt**
để dùng model đã chọn cho tác vụ sau. Nếu muốn cài bằng PowerShell:

```powershell
ollama pull qwen3.5:4b
```

Hy-MT3 1.8B, NLLB 600M và M2M100 418M được liệt kê trong **Model dịch dự kiến**,
kèm ghi chú **Chưa cho phép chọn để dịch**. Có nút thông tin, kiểm tra cache và tải file model;
chưa có provider nhận dạng/dịch cho ba model này. NLLB ghi rõ giấy phép không thương mại trong phần thông tin.

Trong cùng cửa sổ, phần **Whisper** cho phép kiểm tra cache hoặc tải model trước.
Whisper tự nạp khi nhận dạng, không cần dịch vụ riêng. Model chỉ tải khi bấm tải
hoặc khi bắt đầu nhận dạng mà chưa có cache. Trên máy phát triển đã có
Whisper base và Qwen3.5 4B, đã chạy nhận dạng/dịch thật. Dữ liệu dịch đi tới Ollama trên máy;
luồng hiện tại không có fallback dịch trực tuyến.

## Bản quyền Google Sheets

Đã có màn hình **Bản quyền** VI/EN, kích hoạt một thiết bị, xác thực chữ ký RSA và cache offline.
Ngày bắt đầu, ngày kết thúc và trạng thái do chủ sở hữu nhập trên Sheet; API không sửa các cột này.
Gia hạn bằng cách sửa ngày kết thúc, khóa/thu hồi bằng cột trạng thái. Offline mặc định 72 giờ,
luôn bị giới hạn bởi ngày kết thúc; khóa trên Sheet có hiệu lực ở lần xác thực online tiếp theo.

Mã server và hướng dẫn: [license-server/README.md](license-server/README.md).
Ứng dụng quản lý riêng cho chủ sở hữu: [ungdungquanlykey/README.md](ungdungquanlykey/README.md),
cho phép xem/sửa khách hàng, ngày, trạng thái, tạo Key và đặt lại thiết bị trên cùng bảng.
Mở [QuanLyKey.exe](ungdungquanlykey/dist/QuanLyKey/QuanLyKey.exe) trên máy chủ sở hữu.
Source và build thông thường đều bắt buộc bản quyền. Build mặc định đọc
`.private/licensing/public-client.json`; có thể chỉ định file bằng `-LicenseConfig`.
URL đã được lấy từ cấu hình quản lý trên máy; kết nối Google thực vẫn cần deployment đúng quyền.
Không gửi thư mục `.private` cho khách hàng; EXE chỉ chứa URL và khóa công khai.

## Kiểm chứng

**101 test Python + 25 test JavaScript đạt** cho Video.O.T và ứng dụng quản lý Key, gồm kiểm tra bản quyền khi mở,
decoder thật, workflow/UI, checkpoint, bản nháp, revision, hủy request dịch,
download HTTP/DASH, ghép luồng, MP4 và API adapter. Đã chạy cả UI với Whisper/Ollama thật trên clip
tự tạo có giọng đọc hệ thống dài 18,56 giây; xem video, sửa, xuất lại và mở lịch sử đều đạt.
Đã nhận diện và tải video YouTube công khai 480p, kiểm tra có đủ hình/tiếng.
Bản EXE đã qua smoke test từ thư mục khác, bao gồm FFmpeg, Deno và load Whisper đã cache.
Đã khắc phục Ollama HTTP 500 do lặp token, chạy lại thành công video 110 dòng bằng checkpoint,
kiểm tra đủ 110 cue SRT và 110 cue trong track phụ đề MP4. Các nút quản lý AI đã kiểm tra
với Ollama thật và Whisper base có sẵn; chưa suy ra mọi model hoặc máy khác đều tương thích.
Đã kiểm tra pixel video thật cho cả chữ dưới hình và chữ đè nền bán trong suốt, thời gian có/không có
phụ đề, tái xuất sau sửa và rollback khi xuất lỗi. Job cũ giữ chế độ track mềm cho đến khi đổi kiểu xuất.

Chi tiết, số đo và giới hạn: [bản ghi kiểm chứng](wiki/13-validation.md).
Hướng dẫn AI và bản sửa lỗi: [quản lý model và khôi phục dịch](wiki/15-ai-models-and-recovery.md).
Đã thử giọng Việt online nam/nữ, giọng Windows tiếng Anh nam/nữ và video mẫu có giọng đọc thật.
TTS Piper, dịch trực tiếp, timeline đồ họa và hàng đợi nhiều job còn trong backlog.

## Tài liệu và build

- [Wiki](wiki/README.md) · [Workflow](wiki/12-url-workflow.md) · [Trạng thái](wiki/10-status.md)
- [Môi trường/kiểm thử](wiki/04-development.md) · [Bản Windows](wiki/14-windows-release.md)
- [Backlog](wiki/08-roadmap.md) · [Quy ước coding agent](AGENTS.md)

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Build mới dùng thư mục khác nếu bản portable cũ đã tồn tại, giữ dữ liệu đang có của bản cũ.
README gốc vẫn được lưu tại [tài liệu lịch sử](wiki/reference-original-readme.md).
