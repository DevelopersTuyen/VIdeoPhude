# Tạo ảnh local, mẫu bố cục và giới hạn so với hoạt hình

Nguồn local 2026-12-15, chưa build/push. Đây là lựa chọn **video từ ảnh AI theo cảnh**;
không thay thế yêu cầu hoạt hình 2D/3D có nhân vật diễn xuất.

## Luồng đã có

- Trong Tạo video từ ý tưởng/sản phẩm, thư viện đã mở rộng lên **24 mẫu/7 nhóm** có tìm/lọc,
  gồm 5 mẫu ban đầu và 19 bố cục mới; xem `65-template-library.md`. Mỗi mẫu có bố cục riêng,
  chuyển động máy quay/fade bằng FFmpeg; không cần LumReels cho các mẫu này.
- **AI tạo kịch bản, cảnh và ảnh** dùng Ollama local để chia cảnh/viết mô tả tiếng Anh,
  sau đó tự tạo ảnh bằng model local. Ảnh sản phẩm thật là tùy chọn và được giữ nguyên.
- Có thể dán kịch bản: prompt yêu cầu giữ nguyên lời, thứ tự và thời lượng cảnh đã cung cấp.
  Ảnh và lời đều cần duyệt; không tự xuất bản lên nền tảng.
- Chọn cảnh để xem ảnh, sửa mô tả, tạo lại riêng ảnh; dùng lại ảnh đã xong theo fingerprint/SHA.
  Thay ảnh không ghi đè tệp cũ. Lưu tiến độ từng cảnh trong dự án; lỗi/hủy có thể tiếp tục.
- Cột độ dài cảnh: để theo giọng đọc hoặc đặt 1–60 giây. Khi đặt thời gian,
  lời ngắn được đệm yên lặng, lời dài được tăng tốc không đổi cao độ;
  quá hai lần độ dài sẽ báo lỗi để sửa lời/thời gian, không cắt mất câu.

## Cài một lần

Mở **AI tạo ảnh local** từ màn tạo video hoặc Cài đặt AI.
Tải DreamShaper 8 LCM (~2 GB) và stable-diffusion.cpp riêng; cần ít nhất 6 GB trống khi cài.
CPU mặc định; có bộ Vulkan tùy chọn cho GPU phù hợp. Không đòi CUDA và không cài Python ML SDK.
Đã thử CPU và Vulkan trên Intel Iris Xe ở máy phát triển, không suy ra mọi card đều chạy được.
Mỗi ảnh có thể mất hơn một phút trên CPU; thời gian tùy độ phân giải, số bước và máy.

- Binary ghim `master-1247-bb5af6a`, CPU/Vulkan ZIP có SHA-256; model ghim revision
  `4645d8bc6a8e6b106d21606d63e8460cdad4f1a6`, SHA-256
  `a4f3e1526c5dc4fcbe342f5c410d83ae202c7a415fcefcbb92e0f93fcd0a87c3`.
- Model ở `runtimes/local-images-1247-bb5af6a/model.safetensors`, runtime CPU/Vulkan riêng.
  Cache download được kiểm size/hash. Không sửa PATH hệ thống, Whisper, PyAV hay runtime VieNeu.
- Subprocess nhận argv cố định, prompt qua tệp UTF-8, không chạy DGL/code do AI sinh;
  không truyền key/token môi trường. Tạo ảnh không gọi dịch vụ cloud hay tự tải model.
- [Model card DreamShaper](https://huggingface.co/Lykon/dreamshaper-8-lcm) khai báo CreativeML Open RAIL-M;
  giữ điều kiện sử dụng và nguồn trong runtime. Văn bản license tham chiếu đi kèm
  `assets/image-model-license.txt`, nguồn [CompVis](https://github.com/CompVis/stable-diffusion/blob/main/LICENSE).
  Binary giữ các notice trong ZIP. Giấy phép model khác với giấy phép mã của ứng dụng.

Đã dùng lại bản tải đã xác minh để cài CPU/Vulkan vào workspace cho thử local;
không đổi config/output cũ. Không đóng gói trọng số vào product.

## Bài thử người dùng: Vụ trộm xúc xích thế kỷ

- Ollama nhận kịch bản thành 6 cảnh × 5 giây và giữ nguyên 6 đoạn lời thoại trong phép kiểm riêng.
- Tự sinh 6 ảnh, không có ảnh đầu vào; VieNeu Adam bựa dùng chung cho lời đọc.
- MP4 có chuyển động máy quay, giọng và phụ đề: **30,042643 giây**, timeline 0–5/5–10/…/25–30.
  Video, bảng 6 ảnh và đánh giá ở `output/test-vu-trom-xuc-xich-20261215-192849/`.
- **Không đạt chất lượng hình theo yêu cầu**: Vịt/Heo/Chó bị lẫn loài, màu và ngoại hình qua cảnh;
  chưa thực hiện hành động bằng hoạt hình nhân vật. Không gọi bản này là video hoạt hình hoàn thiện.

Vì vậy phần tiếp theo đúng nhu cầu là **cảnh hoạt hình có nhân vật chuyển động**:
dùng nhân vật/rig và thư viện động tác nhất quán, hoặc một engine sinh video có điều khiển nhân vật.
Không coi zoom/pan trên ảnh là nhân vật đi lại, ăn, ngã hoặc phun lửa.
Đang làm bản thử 2D có actor rig và hành động theo chỉ đạo AI local để kiểm tra hướng này;
chưa có luồng 3D diễn xuất hay một model video tự do đã nghiệm thu.
