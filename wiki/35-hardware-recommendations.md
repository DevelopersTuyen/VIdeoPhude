# Tự đọc cấu hình và đề xuất thiết bị/model

Đã build **product 0.5.3** ngày 2026-12-03. Candidate/canonical và kiểm tra lặp đạt smoke; xem `14-windows-release.md`.

## Cách dùng

Mở Cài đặt AI: tự đọc cấu hình một lần trong worker, kể cả khi đang ở tab Cấu hình xử lý.
Phần dưới các ô thiết bị/kiểu tính toán hiện CPU, số luồng logic, tổng RAM/RAM đang trống,
GPU Windows và tổng VRAM từng GPU NVIDIA nếu đọc được. Nút Đọc lại cấu hình lấy mẫu mới.
Có đề xuất thiết bị và kiểu tính toán, nút Áp dụng thiết bị / kiểu tính toán.

Tab Model và hướng dẫn có đề xuất ngay dưới ô chọn Whisper và model dịch Ollama,
nút Chọn model đề xuất, ghi chú khi model đang chọn nặng hơn đề xuất hoặc là model tự nhập.
Gợi ý Whisper tính lại theo lựa chọn thiết bị hiện tại; gợi ý model dịch độc lập vì Ollama quản lý GPU riêng.

Đọc cấu hình không thay lựa chọn, không tải/nạp model hoặc gửi cấu hình lên mạng.
Bấm Áp dụng/Chọn chỉ đổi widget, bấm Lưu cài đặt mới ghi config cho tác vụ sau.
Có tác vụ thì vẫn xem/đọc lại cấu hình, nút áp dụng bị khóa và có guard khi gọi trực tiếp.
Offline vẫn đọc/áp dụng được khi không có job; tải model vẫn theo khóa mạng hiện có.
VI/EN đổi tại chỗ, giữ widget, lựa chọn và dữ liệu vừa đọc.

## Lấy dữ liệu local

- CPU: registry Windows ProcessorNameString, luồng logic từ `os.cpu_count()`.
- RAM: `GlobalMemoryStatusEx`, physical total/available; không coi pagefile là RAM.
- GPU Windows: `EnumDisplayDevicesW`; khả năng CUDA/compute từ CTranslate2 thực tế.
- VRAM NVIDIA: driver `nvcuda.dll`, `cuInit`, `cuDeviceGetCount/Get/Name/TotalMem_v2`.
  Không tạo CUDA context hoặc nạp cuBLAS/cuDNN/model để đọc thông tin.
- Không thêm dependency hoặc chạy PowerShell/subprocess/mạng để đọc cấu hình.
  Đóng khi đang kiểm tra dùng cancel/đợi worker; timer không mở lại dialog đã đóng.
  Thao tác model bấm ngay lúc mở được ưu tiên trước lần tự kiểm tra còn chờ.
- Đọc cấu hình không phụ thuộc URL Ollama đang nhập có hợp lệ hay không.

VRAM là tổng dung lượng, **không phải VRAM đang trống**. Nếu không đọc được RAM/VRAM,
báo chưa đọc được và gợi ý thận trọng; không điền thông số GPU giả.

## Quy tắc đề xuất

Đây là heuristic ban đầu, **không phải benchmark hoặc cam kết model luôn đủ bộ nhớ**.
RAM/VRAM tính bằng GiB; ngưỡng RAM 7/14/28 chịu chênh lệch usable trên máy 8/16/32 GiB.
RAM trống dưới 3 GiB cảnh báo đóng bớt ứng dụng và đọc lại.

| Điều kiện | Whisper |
| --- | --- |
| RAM đọc được dưới 6 GiB | tiny |
| CPU, RAM dưới 28 GiB hoặc dưới 12 luồng | base |
| CPU, RAM từ 28 GiB và ít nhất 12 luồng | small |
| CUDA, VRAM từ 3 GiB và RAM từ 7 GiB | small |
| CUDA, VRAM từ 6 GiB và RAM từ 14 GiB | medium |
| CUDA, VRAM từ 12 GiB và RAM từ 28 GiB | large-v3 |
| CUDA nhưng VRAM không rõ/nhỏ hơn ngưỡng | base |

Chỉ gợi ý CUDA khi CTranslate2 có device, đọc được compute type và không trả lỗi.
Compute chọn trong kiểu hỗ trợ thực: CUDA ưu tiên int8_float16 rồi float16/int8/float32;
CPU ưu tiên int8 rồi float32, chưa xác định thì auto. Chọn CPU thủ công thì gợi ý Whisper theo CPU.
CUDA vẫn cần nhận dạng thử để xác nhận thư viện; không gắn nhãn GPU đang hoạt động chỉ từ cấu hình.
Nhiều GPU thì dùng VRAM nhỏ nhất để ước tính, không giả định engine dùng GPU lớn nhất.

Model dịch: RAM chưa rõ/dưới 7 GiB → qwen2.5:1.5b; từ 7 GiB → qwen2.5:3b;
từ 14 GiB và (ít nhất 8 luồng CPU hoặc VRAM từ 6 GiB) → qwen3.5:4b.
Context, model đã nạp và phần mềm khác còn ảnh hưởng bộ nhớ/tốc độ.
Chưa tự đánh giá chất lượng bản dịch hoặc đổi model theo nội dung video.

## Kiểm chứng

`.venv/Scripts/python.exe -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short`:
**394 passed in 130.23s**, `logs/hardware-advice-verified-tests.txt`.
Ruff check code và format --check code đạt, 116 file.

`test_hardware_advice.py`: ít/đủ RAM, CPU/CUDA, VRAM chưa rõ, nhiều GPU, thiếu CUDA/type,
worker nền, giữ lựa chọn/config tới khi áp dụng/lưu, readonly/offline, URL Ollama sai,
đổi VI/EN giữ widget; driver API được mô phỏng. Chưa kiểm chứng NVIDIA thật.
Test theme dùng snapshot cấu hình cố định giữa các process host palette để so ảnh,
đợi tự kiểm tra xong rồi kiểm tra màu/background/popup, tránh RAM trống biến động làm khác ảnh.
Dialog thử nghiệm được deleteLater/drain deferred delete khi QApplication còn sống trước khi thoát;
đã sửa lỗi teardown của harness xuất hiện ở các lượt đầu, giữ kiểm tra exit code và faulthandler/phase.

Native Windows: i7-1185G7, 8 luồng, 31,7 GiB RAM, Intel Iris Xe, 0 CUDA.
Tự đọc một lần trong worker ở tab Cấu hình xử lý, đề xuất cpu/int8 + base + qwen3.5:4b.
Config gốc giữ nguyên byte, large-v3 không bị thay khi mở; áp dụng vào dialog không lưu/tải model.
Ảnh General/Whisper VI đã xem; General/Translation/Whisper VI/EN đã chụp.
`logs/hardware-advice-native-20261203.json`, ảnh `build/hardware-advice-native-add925c7/`;
harness local `build/validate_hardware_advice_20261203.py`.

Nguồn: [GlobalMemoryStatusEx](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-globalmemorystatusex),
[CUDA device management](https://docs.nvidia.com/cuda/cuda-driver-api/group__CUDA__DEVICE.html),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[qwen3.5:4b](https://ollama.com/library/qwen3.5:4b),
[qwen2.5:1.5b](https://ollama.com/library/qwen2.5:1.5b).
Dung lượng tải model trong nguồn không được coi là toàn bộ RAM runtime.
