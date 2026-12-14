# Cài đặt khi có tác vụ và kiểm tra CPU/GPU thực tế

Bản 0.5.3 đã có chức năng tự đọc cấu hình khi mở Cài đặt AI, đề xuất thiết bị/compute ở tab Cấu hình xử lý
và model Whisper/Ollama dưới ô chọn. Xem [35-hardware-recommendations.md](35-hardware-recommendations.md).
Đây là ước tính từ dữ liệu local, không tự thay cấu hình hoặc tải model; đã có trong EXE/ZIP 0.5.3.

## Bổ sung CUDA — 0.5.3 đã build 2026-12-03

Trong Cài đặt AI → Model và hướng dẫn → CPU/GPU có nút **Hướng dẫn cài CUDA / tải thành phần còn thiếu**.
Bấm để hiện/ẩn chỉ dẫn và link tải NVIDIA driver, CUDA Toolkit 12.x, cuDNN 9 dành cho CUDA 12,
cách cấu hình PATH theo tài liệu NVIDIA. Mở được khi job chạy, không tải/cài tự động hoặc thay thiết bị/model.
VI/EN đổi tại chỗ và giữ trạng thái mở; offline vẫn đọc được hướng dẫn, link ra ngoài bị khóa.

Whisper báo lỗi theo thông báo thực của engine lúc load và inference (kể cả iterator lazy):

| Lỗi | Hướng dẫn cho khách |
| --- | --- |
| Không thấy CUDA device | Nếu có NVIDIA thì cập nhật driver đúng GPU, khởi động lại; Intel/AMD dùng CPU/auto |
| Không nạp được cuBLAS/cuDNN/cudart/nvrtc | Cài CUDA 12.x + cuDNN 9 cho CUDA 12, kiểm tra PATH, mở lại app |
| Driver thiếu/không tương thích | Link tải driver chính thức và khởi động lại máy |
| Hết bộ nhớ GPU | Giảm model, đóng ứng dụng dùng GPU, đổi compute được hỗ trợ hoặc CPU; không hướng dẫn cài thêm CUDA |
| Lỗi thiết bị/compute khác | Giữ chẩn đoán gốc; không quy mọi lỗi cuDNN thành thiếu thư viện |

Không tự chuyển qua CPU khi người dùng yêu cầu CUDA, không tự tải lại model do lỗi backend.
Hardware check chạy trong worker và vẫn hiển thị thông tin CPU/GPU nếu truy vấn CUDA trả lỗi.
Phát hiện GPU không đồng nghĩa đã kiểm chứng thư viện/inference; log `asr.runtime` lấy thiết bị thực.

Đã chạy 381 test Python hai app; native UI Windows VI/EN và link offline đạt, ảnh
`build/browser-cuda-native-6750e472/settings-vi.png` đã xem. GPU máy kiểm tra vẫn Intel Iris Xe / 0 CUDA.
Lỗi thư viện/driver/VRAM được mô phỏng, **chưa kiểm chứng inference NVIDIA thật hoặc máy khách**.
Báo cáo `logs/browser-cuda-native-20261203.json`, `logs/browser-cuda-full-tests.txt`.
Các thay đổi mới đã có trong ZIP 0.5.3.

Nguồn: [yêu cầu GPU faster-whisper](https://github.com/SYSTRAN/faster-whisper#requirements),
[cuDNN Windows](https://docs.nvidia.com/deeplearning/cudnn/backend/v9.1.1/installation/windows.html),
[CUDA 12.6.3](https://developer.nvidia.com/cuda-12-6-3-download-archive),
[cuDNN chính thức](https://developer.nvidia.com/cudnn-downloads).

## Lịch sử phát hành chức năng kiểm tra thiết bị — 0.5.1

Đã build vào EXE/ZIP **0.5.1** ngày 2026-12-02.
Bản mới nhất **0.5.1**, build `rebuild-0.5.1-20261202-122242` (2026-12-02, giờ Việt Nam).
Đã cập nhật EXE chính/alias `dist/VideoAIStudio/Video.O.T.exe`, giữ cấu hình, Key, cache/output/draft.
Mở Cài đặt AI khi tác vụ chạy ở chế độ chỉ xem/kiểm tra; có kiểm tra CPU/GPU, log thiết bị Whisper
thực, thông tin VRAM Ollama và lỗi thiết bị rõ ràng. Chọn thiết bị áp dụng riêng cho Whisper.
312 test Python + 25 API đạt; lint/format 108 file; 50 module đóng gói khớp source.
Candidate và canonical đạt smoke, giao diện readonly, theme/background/QR, decoder/FFmpeg/Deno,
Whisper base cache/giọng Windows và native license gate bằng profile trống.
ZIP gửi khách `dist\Video.O.T-0.5.1-Windows-x64-20261202-122242.zip`, 252,342,460 byte/519 file;
không cấu hình/Key/cache/output/draft cá nhân hoặc trọng số model.
Candidate `dist\release-20261202-122408-c439ed\VideoAIStudio`. Báo cáo `logs/latest-product-rebuild.json`, `dist/LATEST_PRODUCT.json`.
Máy hiện tại Intel Iris Xe/0 CUDA; Auto Whisper base thật đã chạy CPU/int8_float32 ở lượt kiểm chứng source.
Chưa kiểm chứng inference NVIDIA thật hoặc kích hoạt Google bằng Key khách. Chi tiết `31-ai-device-runtime.md`.

## Xem cài đặt trong lúc chạy

Nút Cài đặt AI mở được khi có tác vụ đang chạy hoặc chờ. Dialog mở ở chế độ chỉ xem:
khóa Lưu, đường dẫn/config, model selector, khởi động dịch vụ, nạp và tải model.
Vẫn được Kiểm tra CPU/GPU, kiểm tra model Ollama bằng GET, kiểm tra cache Whisper/catalog.
Provider guard cũng chặn thao tác thay đổi khi gọi trực tiếp từ dialog; không chỉ disable nút.
Các kiểm tra chạy trong worker, không nạp model hoặc gửi nội dung video/phụ đề.

Trạng thái chỉ xem được giữ đến khi đóng cửa sổ. Khi tất cả tác vụ/worker dừng, mở lại để sửa.
Cấu hình pipeline được đọc lúc bắt đầu chạy; không thay thiết bị/model của job đang chạy giữa chừng.
Các nhãn mới, tab, nút và trạng thái kiểm tra đổi VI/EN tại chỗ, giữ widget và dữ liệu.

## Thiết bị nào áp dụng cho phần nào

| Thành phần | Cách dùng thiết bị |
| --- | --- |
| Whisper nhận dạng | `device` và `compute_type` trong Cài đặt AI, chuyển tới faster-whisper/CTranslate2 |
| Ollama dịch | Ollama quản lý riêng; nút Kiểm tra model đọc `/api/ps` và hiển thị `size_vram` |
| FFmpeg xuất/gắn chữ | Pipeline hiện dùng CPU/libx264; chọn CUDA của Whisper không đổi encoder |
| Giọng đọc | Theo engine Windows/Edge đã chọn, không theo ô thiết bị Whisper |

`cuda` của backend Whisper Windows cần NVIDIA/CUDA và thư viện tương thích; GPU Intel/AMD không
trở thành CUDA khi chọn ô này. `auto` để engine chọn lúc nạp model, không tự cài driver/CUDA/cuDNN
và không phải lựa chọn GPU có VRAM lớn nhất. App chưa có chọn chỉ số GPU; giữ mặc định SDK (logical index 0).
Máy CUDA có thể vẫn lỗi thiếu thư viện hoặc bộ nhớ: không khẳng định GPU chạy được chỉ từ số GPU phát hiện.

Sau khi nạp model, provider đọc **`model.model.device` / `compute_type`** thật, lưu `runtime_info`
và ghi `asr.runtime` vào log tác vụ. Cài đặt hiển thị model Whisper nạp gần nhất trong phiên,
không đồng nhất với cấu hình yêu cầu hoặc tác vụ đang xem nếu có nhiều job. CUDA lỗi lúc load/inference
được báo đúng lỗi thiết bị; không âm thầm hiển thị đang chạy GPU khi engine dùng CPU.

Tách cache model thiếu khỏi lỗi thiết bị/tính toán: CPU không hỗ trợ float16 hoặc CUDA không có
không còn bị coi là chưa tải model. `cuda` không có thiết bị báo lỗi rõ; compute không hỗ trợ có danh sách
và gợi ý auto. Tham số `auto` vẫn được chuyển nguyên cho SDK, không thêm fallback tùy tiện.

Kiểm tra phần cứng chỉ đọc CTranslate2 và `EnumDisplayDevicesW` của Windows, không dùng PowerShell
hoặc đọc driver qua request mạng. Tên bộ hiển thị không phải bằng chứng CUDA hoạt động.
Ollama `size_vram > 0` chỉ mô tả bộ nhớ model đang ở GPU, có thể chia tải CPU; không suy ra 100% GPU
hay phần trăm mức sử dụng. Không có model nạp thì báo chưa có thông tin CPU/GPU.

## Bằng chứng trên máy hiện tại

- GPU Windows: **Intel(R) Iris(R) Xe Graphics**, CTranslate2 4.9.1 phát hiện **0 CUDA device**.
- Cả cấu hình root và `dist/VideoAIStudio` tại thời điểm kiểm tra đều lưu **cpu / int8**;
  không sửa hai config cá nhân trong đợt này. Ollama đang chạy nhưng `/api/ps` không có model nạp.
- Whisper **base thật**, `device=auto`, `compute_type=auto`, mẫu tiếng Anh tự tạo, offline:
  nhận dạng 2 câu; runtime thực **cpu / int8_float32**. Đây là kết quả đo, không suy ra GPU thật đã chạy.
- UI với tác vụ được giữ trong worker kiểm soát: mở cài đặt, kiểm tra phần cứng thật, đổi VI/EN,
  giữ Lưu/nạp model khóa và tác vụ vẫn active. Screenshot đã xem:
  `build/ai-acceleration-65690851/settings-vi.png`; báo cáo `logs/ai-acceleration-native.json`.
- Regression lúc triển khai: **311 passed in 195.34s**, `logs/ai-runtime-full-tests.txt`.
  Sau hoàn thiện bindings/Win32/VRAM và thêm case: **13 focused passed**, `logs/ai-runtime-focused-tests.txt`.
  Lint/format: 108 file đạt. `test_ai_acceleration.py` kiểm tra readonly, async, chuyển backend,
  lỗi CPU/CUDA, không tải lại model do lỗi thiết bị, giữ widget và VRAM không bị gán 100% GPU.
- Ca tắt cưỡng bức resume có một lượt timeout 45 giây trên máy chậm; chạy riêng lại đạt
  11,91 giây và lượt regression đầy đủ sau đó đạt. Không đổi cơ chế checkpoint hoặc ngưỡng test.
- **Chưa có NVIDIA CUDA trên máy này**: các ca chọn CUDA/lỗi thư viện là kiểm thử engine giả;
  chưa đo inference GPU thật, CUDA/cuDNN/VRAM trên máy khách hoặc tốc độ large-v3 GPU.

Nguồn kỹ thuật: [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[thuộc tính Whisper/CTranslate2](https://opennmt.net/CTranslate2/python/ctranslate2.models.Whisper.html),
[Ollama running models](https://docs.ollama.com/api/ps),
[EnumDisplayDevicesW](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-enumdisplaydevicesw).
