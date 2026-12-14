# Bộ cài thành phần GPU và driver theo hãng

Đã build **0.5.4**, `rebuild-0.5.4-20261203-213308`; 428 Python + 37 API đạt, 57 module khớp source.

Triển khai 2026-12-03. Phạm vi theo lựa chọn người dùng: hoàn thiện nhận diện/bộ cài trước;
Whisper trên AMD/Intel tạm dùng CPU, chưa thêm backend DirectML/OpenVINO/Vulkan.

## Cách dùng

Cài đặt AI → Kiểm tra / cài thành phần GPU. Tab Cấu hình xử lý cũng có nút dẫn thẳng tới khung này.
Ứng dụng nhận tên/hãng từng GPU và trạng thái Windows; máy nhiều card có danh sách hãng để mở
trang driver chính thức NVIDIA/AMD/Intel. Có thể nhận hãng qua PCI ngay khi tên chỉ là Microsoft Basic Display Adapter.
Không tự bật thiết bị đang bị tắt, thay driver hoặc chạy bộ cài driver của hãng.

NVIDIA có driver/CUDA device khả dụng: hiện từng thư viện đã nạp được/còn thiếu/chưa phù hợp.
Đọc điều khoản CUDA/cuDNN, tick đồng ý rồi bấm **Cài phần còn thiếu**.
Chỉ tải từ NVIDIA, kiểm tra SHA-256, giải nén DLL và giữ LICENSE, cài riêng trong hồ sơ Windows.
Có tiến độ thật theo byte và nút Dừng ngay trong khung cài; tải dở có thể tiếp tục bằng HTTP Range.
Nếu thư viện cũ đã nạp trong tiến trình thì phải mở lại ứng dụng trước khi kiểm tra/cài tiếp.
CPU vẫn dùng được trong lúc chờ; không đổi cấu hình hoặc model chỉ vì cài thư viện.

AMD/Intel: hiện Whisper dùng CPU với backend hiện tại. Không tải CUDA cho hai hãng này.
Nút driver mở đúng trang hãng; cài driver không được coi là đã bật tăng tốc Whisper.
Ollama quản lý GPU riêng, giữ thông tin thực từ API /ps, không suy ra nó dùng GPU từ ô Whisper.

## Dữ liệu và tương thích

- SetupAPI PnP display class + CM_Get_DevNode_Status: tên/hãng, thiếu driver (28), bị tắt (22), lỗi khác.
  Chỉ dùng PCI VEN để phân hãng, không lưu/gửi hardware ID thô.
- NVIDIA driver API đọc VRAM và compute capability; CUDA/type tính do CTranslate2 kiểm tra.
- Nạp thử DLL bằng WinDLL trong worker, không chạy model. Có GPU hoặc có file DLL chưa phải inference thành công.
- GPU Blackwell (compute major từ 10) cần CUDA 12.8+ và cuDNN 9.7+;
  kiểm tra API phiên bản thư viện, không chỉ tên DLL. Thư viện cũ tải được vẫn báo cần nâng cấp.
- Thiếu runtime làm đề xuất chuyển về CPU; nếu người dùng vẫn yêu cầu CUDA, pipeline báo lỗi ngay
  ở bước tùy chọn trước tải video/nạp model. Chỉ tải video và tác vụ đã có transcript không bị chặn vì CUDA.

## Gói tải được ghim

| Thành phần | Phiên bản |
| --- | --- |
| CUDA Runtime | 12.8.90 |
| nvJitLink | 12.8.93 |
| NVRTC và builtins | 12.8.93 |
| cuBLAS / cuBLASLt | 12.8.4.1 |
| cuDNN cho CUDA 12 | 9.7.1.26 |

Nguồn SHA-256: `redistrib_12.8.1.json` của CUDA và `redistrib_9.7.1.json` của cuDNN.
Thiếu cả năm gói tải 1.835.874.703 byte (~1751 MiB); ứng dụng hiện số cần tải và ước tính chỗ trống
(khoảng 7,1 GiB để tải + staging theo dự phòng). Không cài toàn CUDA Toolkit hoặc nâng dependency Python.
Các gói này được NVIDIA công bố cho CUDA 12; yêu cầu GPU/driver vẫn phải thỏa support matrix,
không khẳng định mọi card đều chạy được từ kiểm tra file/version.

Tệp riêng tại `%LOCALAPPDATA%/VideoOT/gpu-runtime`, tách SDK khỏi ZIP app và dữ liệu khách.
Từng gói có generation hoàn chỉnh và active.json đổi nguyên tử; hủy/lỗi không kích hoạt staging dở.
Không ghi PATH hệ thống, registry hoặc driver; chỉ thêm thư mục DLL cho tiến trình và preload đúng thư viện.
Tệp tải được kiểm tra hash cố định, không theo redirect sang nguồn khác; chặn ZIP path traversal,
symlink, DLL lạ/trùng tên, thiếu file và gói quá lớn. Giữ LICENSE trong thư mục của từng gói.
Khóa cài giữa các tiến trình, mất mạng/bản quyền online không hợp lệ chặn tải; readonly khi job chạy.
Không trộn DLL mới/cũ khi tiến trình cần restart, kể cả khi mở lại cửa sổ Cài đặt AI.

## Kiểm chứng và giới hạn

`test_cuda_runtime.py` kiểm tra tải/cache/hash/Range/hủy, package marker và DLL bị sửa,
đường dẫn ZIP/link/tên trùng, consent/driver/online guards, commit nguyên tử, yêu cầu restart,
preflight trước tải video, worker/progress/Dừng/readonly/offline, đa hãng và link driver.

Đã tải gói thật, đối chiếu manifest, giải nén, kiểm tra đủ DLL/notice, nạp DLL và đọc phiên bản
CUDA 12.8/cuDNN 9.7 trong thư mục QA riêng trên máy Intel. Không cài driver hoặc SDK vào hồ sơ dùng thật.
`logs/gpu-runtime-archives-native.json`; các thư mục `build/gpu-runtime-qa-*` không đưa vào ZIP/Git.
Native UI: nhận Iris Xe thật, mô phỏng rõ ba hãng và NVIDIA thiếu runtime; VI/EN, điều khoản,
khóa offline, không ghi config. `logs/gpu-components-ui-native.json`.

**Chưa có NVIDIA trên máy phát triển, chưa xác minh inference GPU thật trên máy khách.**
Nạp thư viện hoặc biên dịch PTX không được đồng nhất với chạy Whisper trên GPU.

Nguồn chính thức: [CUDA redistrib](https://developer.download.nvidia.com/compute/cuda/redist/redistrib_12.8.1.json),
[cuDNN redistrib](https://developer.download.nvidia.com/compute/cudnn/redist/redistrib_9.7.1.json),
[cuDNN support matrix](https://docs.nvidia.com/deeplearning/cudnn/backend/v9.7.1/reference/support-matrix.html),
[SetupAPI](https://learn.microsoft.com/en-us/windows/win32/api/setupapi/nf-setupapi-setupdigetclassdevsw),
[NVIDIA driver](https://www.nvidia.com/Download/index.aspx),
[AMD driver](https://www.amd.com/en/support/download/drivers.html),
[Intel DSA](https://www.intel.com/content/www/us/en/support/detect.html).
