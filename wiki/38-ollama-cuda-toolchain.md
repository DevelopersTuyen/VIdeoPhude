# Ollama lỗi CUDA/PTX unsupported toolchain

Đã có trong product **0.5.5**, build và kiểm tra ngày 2026-12-04.

## Bằng chứng máy khách

Ảnh mới cho thấy nhận dạng hoàn tất 100% trong 2:34, bước dịch lỗi sau khoảng 16 giây:
HTTP 500, runner `0xc0000409`, `CUDA error: the provided PTX was compiled with an unsupported toolchain`.
Log lượt đó ghi Whisper large-v3 CPU/int8_float32, yêu cầu CPU; ảnh cấu hình trước đó ghi một model
đã nạp CUDA/float32. Không coi hai ảnh là cùng cấu hình/lượt chạy, không suy ra GPU đang chạy từ ảnh cũ.

Thông báo mới thuộc bộ chạy CUDA/PTX **Ollama dịch**, độc lập faster-whisper nhận dạng.
Có bằng chứng bất tương thích toolchain/driver; chưa biết phiên bản driver, Windows/Ollama thực của khách,
không kết luận chính xác phiên bản cần cài chỉ từ ảnh. Không quy lỗi này thành thiếu cuBLAS/cuDNN của Whisper,
không yêu cầu tải lại video/model hoặc chạy nhận dạng lại khi transcript đã lưu hợp lệ.

## Hướng dẫn khách

1. Đọc phiên bản bằng `nvidia-smi` và `ollama --version` nếu cần xác minh tiếp.
2. Tải driver chính thức **còn hỗ trợ GTX 1080 và đúng Windows** từ NVIDIA. Không cài bản chỉ dành card mới.
3. Khởi động lại Windows/Ollama; Cài đặt AI → Kiểm tra model → Khởi động model dịch để kiểm tra.
4. Tác vụ → Tiếp tục từ bước đã lưu. Transcript đã ghi trước bước dịch được dùng lại; nhóm dịch hoàn tất
   cũng được dùng lại khi checkpoint cùng nguồn/model/ngôn ngữ còn hợp lệ.

Đổi ô CPU/CUDA trong Cấu hình xử lý chỉ đổi Whisper; không ép Ollama chạy CPU. Không tự đổi biến môi trường
toàn máy, cài driver, dừng Ollama của người dùng hoặc fallback CPU trong lượt sửa này.

## Đối chiếu nguồn chính thức

- [Ollama issue #19485](https://github.com/ollama/ollama/issues/19485): GTX 1080 8 GB, Ollama 0.40.13,
  Windows, cùng runner/PTX error. Tác giả cập nhật driver lên **582.78** rồi đóng issue là đã khắc phục.
  Đây là một báo cáo thực tế tương đồng, **không phải cam kết 582.78 luôn là bản đúng/mới nhất cho khách**.
- [Ollama hardware support](https://docs.ollama.com/gpu): GTX 1080 ở compute capability 6.1;
  tài liệu hiện tại yêu cầu driver 570+ cho GPU 5.0–6.2. Ngưỡng tối thiểu không đảm bảo tương thích mọi PTX.
- [Ollama troubleshooting](https://docs.ollama.com/troubleshooting): kiểm tra log ở `%LOCALAPPDATA%/Ollama`,
  cập nhật driver khi GPU discovery/runtime lỗi. Ollama có bộ chạy riêng.
- [NVIDIA driver chính thức](https://www.nvidia.com/en-us/drivers/): tìm đúng sản phẩm/Windows.

Các trang đã đối chiếu 2026-12-03. Không tải/cài driver lên máy phát triển hoặc máy khách.

## Sửa và kiểm chứng source

Nhận diện chuỗi PTX unsupported toolchain/unsupported PTX version/CUDA_ERROR_UNSUPPORTED_PTX_VERSION
trước khi cắt diagnostic, giữ lỗi gốc tối đa 1200 ký tự. Thông báo riêng VI/EN hướng dẫn driver,
khởi động lại, kiểm tra Ollama, tiếp tục checkpoint và giải thích phạm vi Whisper/Ollama.
Áp dụng ở HTTP dịch và Khởi động model; không tự retry lỗi này. Các HTTP/lỗi OOM/repetition khác giữ xử lý cũ.

444 Python hai app đạt (103,69 giây): `logs/ollama-toolchain-full-tests.txt`.
24 ca test dịch/manager/dịch-giọng đạt riêng: `logs/ollama-toolchain-tests.txt`; ruff check/format 121 file đạt.
Có local HTTP server trả đúng lỗi runner để kiểm tra một request rồi dừng, không đổi device/num_gpu/config,
và thông báo nạp model cùng chẩn đoán. Không gọi đây là tái hiện NVIDIA thật.
UI Windows báo lỗi, giữ widget khi đổi VI/EN; `logs/ollama-toolchain-ui.json`, ảnh trong thư mục QA được báo cáo.
Chưa kiểm chứng GPU/driver thật trên máy khách, đã build EXE/ZIP 0.5.5 chứa sửa đổi.
