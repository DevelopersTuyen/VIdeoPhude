# Mẫu nhân vật chuyển động 2D và 3D

Nguồn local 2026-12-16, chưa build product/push. Thư viện chung có **30 mẫu**:
24 bố cục ảnh và 6 mẫu nhân vật chuyển động.

## Sử dụng

1. Mở **Tạo video → Chọn mẫu video…**.
2. Lọc **Nhân vật chuyển động 2D** hoặc **Nhân vật chuyển động 3D**.
3. Chọn thẻ, bấm **Xem chuyển động** để xem bản dựng thật đã đóng gói. Không cần tải bộ dựng để xem mẫu.
4. Bấm **Sử dụng mẫu này**. Ứng dụng đổi đúng chế độ, bối cảnh và khung dọc 9:16.
5. Bấm **Tải / cài bộ hoạt hình 2D** hoặc **Tải / cài bộ dựng 3D (Blender)** một lần khi có mạng.
   Sau đó chọn giọng offline đã cài, nhập kịch bản và bấm **AI tạo cảnh, động tác và dựng bản xem trước**.
6. Sửa lời thoại, thời lượng, **Chỉnh động tác cảnh chọn**; xem thành phẩm rồi duyệt sử dụng.

Kịch bản đủ mốc thời gian/hành động/lời thoại được đọc trực tiếp; ý tưởng tự do dùng Ollama local
để chọn dữ liệu cảnh và động tác. AI không sinh mã Python/JS để ứng dụng chạy.
Giữ checkpoint WAV/cảnh và revision như luồng Tạo video đang có.

| Nhóm | Mẫu | Bộ dựng |
| --- | --- | --- |
| Nhân vật 2D | Sân vườn; Chuyện vui lớp học; Phiêu lưu ngoài không gian | SVG khớp tay/chân + LumReels riêng |
| Nhân vật 3D | Sân vườn; Sân khấu hoạt hình; Chuyện vui trên mặt trăng | Hình khối/khớp/đạo cụ + Blender EEVEE riêng |

Cả sáu mẫu dùng cùng bộ **Vịt Đỏ Đen – Heo Đen – Chó Vàng**, với động tác riêng từng loài:
chỉ tay/ngã/chạy; rón rén/ăn/phun lửa; ngủ/thức/đi tới/đưa tương ớt/nướng thịt.
Đây là ba bối cảnh mỗi bộ dựng, không phải sáu bộ nhân vật hoặc mô hình sinh chuyển động mới.
Mẫu 3D là các khối dựng trong không gian, không phải ảnh phong cách 3D phóng/thu.

## Bộ dựng 3D

- Blender Windows x64 **4.5.3**, tải riêng từ `download.blender.org`; gói 400.100.678 byte (~382 MiB).
- SHA-256 `6b657c8bdd3a7b65b07b9e1ae17eb4be7dd4aa23121da7f3d3354fc2551330a7`.
- Cần ít nhất 6 GiB ổ trống khi cài; gói/cảnh thử/SHA được kiểm trước khi kích hoạt.
- Chạy ở `runtimes/blender-4.5.3`, không cài bpy vào `.venv`, không đổi lock Whisper/PyAV.
- Không yêu cầu CUDA. Cần driver/API đồ họa tương thích Blender; Intel Iris Xe trên máy phát triển đã dựng được.
  Chưa xác nhận máy khách AMD/Intel/NVIDIA khác. Máy yếu nên thử 480 px; chưa gọi đây là realtime.
- Cảnh JSON có enum, kích thước, thời lượng và số frame giới hạn. Worker cố định, factory startup,
  không tự tải script/profile cá nhân, không nhận đường dẫn mã/model do AI trả về.
- Công việc chạy worker/subprocess có tiến độ, hủy cây tiến trình sở hữu; cache theo bộ dựng/bối cảnh/
  phiên bản script/động tác. Cài lỗi giữ runtime cũ; offline dừng trước khi tải.

Adapter `assets/blender-scene-worker.py` phát hành GPL-3.0-or-later, kèm mã nguồn và
`blender-worker-license.txt` trong bộ ứng dụng. Gói Blender giữ các notice/license gốc.
Không suy ra toàn bộ tổ hợp dự án đã được xác nhận giấy phép chỉ từ việc tách tiến trình;
xem phân tích nguồn ở `66-local-animation-stack-research.md`.

## Kiểm chứng và giới hạn

Sáu PNG/GIF xem mẫu được dựng thật, không dùng mock hoặc video khách hàng; provenance ở
`logs/animated-template-preview-provenance.json`. Gallery hiển thị/đổi Việt–Anh tại chỗ,
lọc/tìm/chọn, xem GIF chuyển động, chuyển chế độ tự động; đã xem native 1000×760 và 800×600.

Pipeline thật 3D: 2 cảnh × 5 giây, VieNeu offline, phụ đề, MP4 480×854/30 fps,
**10,00 giây/300 frame**, có âm thanh và chuyển động. Lần dựng đầu ~296 giây trên Iris Xe,
sau sửa ghép chỉ dùng lại WAV/cảnh, ghép và gắn phụ đề ~8,95 giây; đây không phải tốc độ dựng mới.
Sai lệch một frame do AAC priming đã được phát hiện và sửa ở `join_stills` bằng giữ timestamp gốc;
version timeline làm mới bước ghép, không xóa scene cache hay revision cũ.

Mẫu xem: `output/mau-hoat-hinh-2d-3d-20261216/nhan-vat-3d-10s.mp4` và `6-mau-nhan-vat.png`.
Kết quả kiểm tra chi tiết ở `13-validation.md`.

Hiện dùng **một giọng đọc cho toàn bộ lời**, chưa phân giọng theo vai/khớp khẩu hình.
Chưa tạo nhân vật/hành động tùy ý, chưa tích hợp Wan/FramePack/ToonCrafter/Hunyuan3D/UniRig/Rhubarb/RIFE.
Chất lượng là hoạt hình mẫu đơn giản; chưa nghiệm thu video 3D 30 giây/sáu cảnh hoặc bộ cài trên máy khách.
