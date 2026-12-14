# Hiển thị phiên bản driver NVIDIA và cảnh báo Ollama

Đã có trong product **0.5.5**, build và kiểm tra ngày 2026-12-04.

## Phạm vi

Theo thông tin chủ ứng dụng xác nhận khi cài máy khách, driver NVIDIA quá cũ so với bộ chạy
CUDA/PTX đi kèm Ollama gây lỗi ở bước dịch. Không so trực tiếp hai dãy số driver và Ollama:
chúng là hai sản phẩm có cách đánh số riêng. Chẩn đoán runtime ở `38-ollama-cuda-toolchain.md` giữ nguyên.

Cài đặt AI tự đọc driver cùng CPU/GPU trong worker. Thông tin driver xuất hiện dưới cấu hình máy
và dưới model dịch. Có nút mở trang cập nhật NVIDIA, người dùng tự chọn gói đúng card/Windows và cài.
Đổi VI/EN giữ widget/dữ liệu; read-only vẫn xem và mở trang được; offline khóa mở link cả khi gọi trực tiếp.
Tab Cấu hình xử lý cuộn được để nhãn dài không bị cắt.

Bấm Kiểm tra model đọc thêm phiên bản **dịch vụ Ollama đang chạy** qua `GET /api/version`.
Không suy ra phiên bản từ tên model hoặc bản CLI khác đang trên PATH. Endpoint không có/lỗi/schema sai
không làm hỏng danh sách model; báo chưa đọc được. Không nạp model hoặc gửi phụ đề để lấy phiên bản.

## Đọc driver

- NVAPI đi kèm driver Windows: chỉ nạp `nvapi64.dll` từ System32 bằng `LOAD_LIBRARY_SEARCH_SYSTEM32`.
- Public query IDs cho Initialize/GetDriverAndBranchVersion/Unload. Khóa thread riêng,
  cân bằng initialize/unload; trả version display driver như `582.78`, không lưu nhánh hoặc ID máy.
- Không dùng `cuDriverGetVersion` để giả làm driver `582.xx`: API đó trả mức CUDA mà driver hỗ trợ.
- Không chạy PowerShell/subprocess, tải SDK, thay PATH, cài driver hoặc đọc/gửi dữ liệu video.
  API thiếu/lỗi/không có NVIDIA thì báo chưa biết; kiểm tra hủy trước/sau native call.

## Ngưỡng tham khảo

Đối chiếu [Ollama hardware support](https://docs.ollama.com/gpu) ngày **04/12/2026**:

| Điều kiện đã đọc được | Ngưỡng từ tài liệu |
| --- | --- |
| NVIDIA compute capability 5.0–6.2 (gồm GTX 1080 6.1) | 570.00 |
| NVIDIA khác trong phạm vi hỗ trợ | 550.00 chung |
| Compute capability dưới 5.0 | Báo ngoài phạm vi CUDA tài liệu Ollama |
| Driver/compute chưa đọc đủ | Không xác nhận đạt; driver dưới 550 vẫn thấp hơn cả ngưỡng chung |

Nhiều GPU dùng mức cao nhất có thể xác định, không coi GPU có VRAM lớn nhất là thiết bị đã chọn.
So số nguyên major/minor driver, không so float hoặc so với chuỗi version Ollama.
Đây là **cảnh báo theo tài liệu hiện tại**, không ma trận mọi bản Ollama: bản cũ có thể có yêu cầu khác,
PTX mới có thể cần driver cao hơn mức tối thiểu. Đạt ngưỡng vẫn phải kiểm tra/khởi động model và xem lỗi thực.
Không tự cấm chạy Ollama cũ, đổi thiết bị/model, chuyển CPU, cài driver hoặc báo GPU đã sẵn sàng.
Whisper giữ preflight và phạm vi GPU riêng, AMD/Intel vẫn CPU theo lựa chọn người dùng.

Nguồn NVAPI: [driver API](https://docs.nvidia.com/nvapi/group__driverapi.html),
[public interface IDs](https://github.com/NVIDIA/nvapi/blob/main/nvapi_interface.h).

## Kiểm chứng và giới hạn

465 Python hai app đạt, 39 ca driver/manager/hardware đạt riêng; 66 ca UI/thiết bị chạy lại sau sửa cuộn tab
đạt. Ruff check/format 122 file. Kiểm thử NVAPI dùng callback C có chữ ký thật, kiểm tra nhánh lỗi,
driver thấp/đạt/chưa biết, nhiều GPU, metadata version tùy chọn, readonly/offline/VI-EN và không đổi config.

UI Windows thật kiểm tra bằng cấu hình GTX 1080/560.94 **mô phỏng**; đã xem cảnh báo/link, nhãn đủ chiều cao,
đổi sang 582.78 vẫn nhắc kiểm tra model. Máy phát triển Intel Iris Xe/0 CUDA, chưa đọc version NVIDIA thật
hoặc tái hiện trên máy khách. Không gọi test callback/ảnh mô phỏng là kiểm chứng GPU/driver thực.
SHA config root và portable trước–sau giữ nguyên. Báo cáo `logs/driver-versions-native.json`,
suite `logs/driver-versions-full-tests.txt`, `logs/driver-versions-ui-regression.txt`.
