# Khảo sát Local AI Animation Stack

Ngày đối chiếu: **2026-12-16**. Đây là nghiên cứu tài liệu theo ảnh người dùng gửi,
không phải tính năng đã triển khai. Chưa tải/cài/chạy hoặc benchmark các model mới này trên máy.
Các đề xuất dưới đây cần nghiệm thu bằng artifact thật trước khi gắn nhãn sẵn sàng trong sản phẩm.

Cập nhật triển khai sau khảo sát: nhánh **Blender với nhân vật/động tác dựng sẵn** đã có bộ cài riêng,
6 mẫu chung 2D/3D và bản dựng 3D thật 10 giây. Xem `67-animated-template-library.md`.
Các model sinh video/mesh/rig/khẩu hình trong bảng vẫn chưa tích hợp.

## Vai trò và mức ưu tiên đề xuất

| Thành phần | Đầu vào → đầu ra thực tế | Ý nghĩa với Video.O.T |
| --- | --- | --- |
| ComfyUI | Workflow dữ liệu → chạy model/queue/kết quả | Backend local có HTTP/WebSocket, app có thể cung cấp UI đơn giản. [API chính thức](https://docs.comfy.org/development/comfyui-server/comms_routes). |
| Wan 2.2 | Text/ảnh → video | Một lựa chọn sinh cảnh chuyển động. Bản TI2V-5B có workflow ComfyUI phù hợp để thử trước. [Tài liệu ComfyUI](https://docs.comfy.org/tutorials/video/wan/wan2_2). |
| FramePack | Ảnh/prompt → video theo từng đoạn | Nhánh sinh video khác, không phải bước bắt buộc nối sau Wan. [Dự án](https://github.com/lllyasviel/FramePack). |
| ToonCrafter | Hai ảnh đầu–cuối + prompt → đoạn nội suy hoạt hình | Phù hợp khi đã có keyframe. Model card nêu clip khoảng 2 giây, 16 frame, 512×320. [Model card](https://huggingface.co/Doubiiu/ToonCrafter). |
| Hunyuan3D | Ảnh → hình khối/texture 3D | Tạo tài sản nhân vật/đạo cụ; vẫn phải chuẩn bị để diễn hoạt. [Bản 2.1](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1). |
| UniRig | Mesh → dữ liệu bộ xương, gắn da theo thành phần/checkpoint | Bước chuẩn bị nhân vật. Vẫn cần động tác, retarget và dàn cảnh. [Repo](https://github.com/VAST-AI-Research/UniRig). |
| Blender Python | Nhân vật/rig/động tác/camera/ánh sáng → frame/video | Đề xuất làm renderer 3D có kiểm soát bằng mẫu. Có chạy nền bằng dòng lệnh. [Manual](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html). |
| Rhubarb Lip Sync | WAV → timeline tư thế miệng | Có CLI và JSON, cần chuẩn bị hình dạng miệng của từng nhân vật. [README](https://github.com/DanielSWolf/rhubarb-lip-sync). |
| RIFE + FFmpeg | Frame/video → nội suy/ghép/âm thanh/phụ đề | RIFE là tùy chọn làm mượt; FFmpeg dùng lại pipeline hiện có. [RIFE Vulkan](https://github.com/nihui/rife-ncnn-vulkan). |
| Qwen + Ollama | Ý tưởng/kịch bản → kế hoạch dữ liệu | Video.O.T đã có. Đề xuất bổ sung phân vai và kế hoạch camera/đạo cụ, không chạy mã tùy ý do model sinh. |

## Phần cứng: không dùng một mốc VRAM chung

- **Wan 2.2 TI2V-5B:** tài liệu ComfyUI nêu khoảng 8 GB khi dùng offloading.
  Lệnh CLI trong [repo gốc](https://github.com/Wan-Video/Wan2.2) lại nêu tối thiểu 24 GB cho cấu hình 720p đó.
  Mốc 8 GB gắn với workflow cụ thể, không áp cho mọi cấu hình hoặc bản 14B.
- **FramePack:** README yêu cầu NVIDIA RTX 30/40/50 hỗ trợ FP16/BF16, VRAM từ 6 GB;
  GTX đời cũ chưa được kiểm. Gói tải model hơn 30 GB. Mốc VRAM thấp không phải tốc độ nhanh;
  tác giả công bố thời gian theo giây/frame, không phải render realtime. [Nguồn](https://github.com/lllyasviel/FramePack).
- **ToonCrafter:** code gốc nêu khoảng 24–27 GB, có bản cộng đồng giảm xuống khoảng 10–12 GB.
  Cần kiểm đúng bản được đóng gói và khả năng chạy Windows. [Repo](https://github.com/Doubiiu/ToonCrafter).
- **Hunyuan3D 2.1:** README nêu 10 GB cho hình khối, 21 GB cho texture, 29 GB cho cả hai.
  Không lấy thông số này đại diện mọi phiên bản/biến thể Hunyuan3D. [Nguồn](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1).
- **UniRig:** repo nêu GPU CUDA ít nhất 8 GB; model card nêu >8 GB.
  Repo đánh dấu skinning đã có, trong khi [model card](https://huggingface.co/VAST-AI/UniRig) còn ghi một số phần sắp ra.
  Cần ghim cặp code/checkpoint và kiểm xuất rig/weights thật, không chỉ dựa checklist.
- **RIFE ncnn Vulkan:** có binary Windows cho Intel/AMD/NVIDIA và không cần môi trường CUDA/PyTorch.
  Hiệu năng/chất lượng vẫn phải đo trên máy cụ thể. [Nguồn](https://github.com/nihui/rife-ncnn-vulkan).

Cấu hình Iris Xe đã ghi trong `13-validation.md` và máy khách GTX 1650 SUPER 4 GB trước đây
không được tự gắn nhãn đủ điều kiện cho toàn bộ bộ AI video này. GTX 1080 8 GB cũng không thể
chỉ dựa dung lượng mà kết luận hỗ trợ FramePack. Bộ kiểm phải xét driver, thế hệ GPU, kiểu tính toán,
RAM/disk và thử load/inference bằng workflow thực.

## Thiếu gì để thành video theo kịch bản

- Kho nhân vật/đạo cụ có quyền sử dụng rõ, rig và tư thế miệng đã chuẩn bị.
- Kho động tác và cơ chế gắn động tác lên bộ xương khác nhau; tương tác với đĩa/thức ăn/chai/xiên thịt.
- Nhận diện người nói: giữ speaker ID trong kịch bản thay vì chỉ ghép mọi lời thành một chuỗi.
- Giọng TTS theo vai, timing theo WAV thật; Rhubarb có recognizer phonetic cho ngôn ngữ ngoài English,
  cần thử tiếng Việt và gắn timeline miệng vào đúng actor. [Tài liệu recognizer](https://github.com/DanielSWolf/rhubarb-lip-sync#recognizers).
- Chọn cảnh/seed/ảnh tham chiếu, sửa hoặc dựng lại một cảnh, checkpoint và duyệt kết quả.
- Tiêu chí nghiệm thu hành động/nhân vật/đồng bộ, không chỉ kiểm MP4 có video và audio.

Với bài xúc xích, mesh và skeleton mới chỉ là nhân vật chuẩn bị diễn.
Động tác giả ngất, ăn sạch đĩa, chạy vòng và nướng thịt vẫn cần được dàn bằng clip động tác,
đường chuyển động, thời điểm đạo cụ và hiệu ứng. Đây là phần sản phẩm phải xây thêm.

## Giấy phép cần ghim theo bản phân phối

| Phần | Ghi nhận từ nguồn chính thức |
| --- | --- |
| ComfyUI | [GPL-3.0](https://github.com/Comfy-Org/ComfyUI/blob/master/LICENSE). Thiết kế tích hợp và bộ phân phối phải tính nghĩa vụ tương ứng. |
| Wan 2.2 TI2V-5B | [Model card Apache-2.0](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B). |
| FramePack | [Mã Apache-2.0](https://github.com/lllyasviel/FramePack/blob/main/LICENSE); kiểm thêm trọng số/base model và dependency của gói thực tế. |
| ToonCrafter | Model card ghi [Apache-2.0](https://huggingface.co/Doubiiu/ToonCrafter). |
| Hunyuan3D 2.1 | [Tencent Hunyuan 3D 2.1 Community License](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE): có phạm vi lãnh thổ loại EU/UK/Hàn Quốc và điều khoản thương mại theo quy mô; không coi là Apache/MIT. |
| UniRig | [Mã MIT](https://github.com/VAST-AI-Research/UniRig/blob/main/LICENSE), [model card MIT](https://huggingface.co/VAST-AI/UniRig); kiểm thành phần của checkpoint được dùng. |
| Blender | [GPL](https://www.blender.org/about/license/); cần xét riêng phần mềm/bpy/plugin được phân phối. Giấy phép phần mềm không đồng nghĩa mọi video xuất ra phải mang GPL. |
| Rhubarb | [MIT và notice dependency](https://github.com/DanielSWolf/rhubarb-lip-sync/blob/master/LICENSE.md). |
| RIFE Vulkan | [MIT](https://github.com/nihui/rife-ncnn-vulkan/blob/master/LICENSE); giữ notice/bản model trong gói. |
| Ollama / Qwen 3.5 4B | [Ollama MIT](https://github.com/ollama/ollama), [Qwen model card Apache-2.0](https://huggingface.co/Qwen/Qwen3.5-4B). |

Đây là ghi nhận để thiết kế bộ cài, không phải kết luận cấp phép chung cho mọi tổ hợp code/model/plugin.
Tách tiến trình là quyết định kiến trúc, không tự động loại bỏ các nghĩa vụ giấy phép.

## Đề xuất triển khai cho sản phẩm

1. Hoàn thiện phân vai giọng và khẩu hình cho 2D đang có; chuẩn hóa kho actor/mouth/action dữ liệu.
2. Nhánh 3D dễ kiểm soát: thư viện nhân vật đã có rig/động tác, Blender chạy riêng nhận JSON kế hoạch,
   mẫu cảnh có camera/ánh sáng/đạo cụ. Chỉ cần tạo nhân vật mới mới gọi bộ sinh mesh/rig tùy chọn.
3. Nhánh sinh video: cài ComfyUI riêng + một workflow Wan 2.2 5B đã ghim và kiểm thử.
   Video.O.T nhận tiến độ thật và checkpoint theo cảnh; người dùng không cần sửa node.
4. FramePack/ToonCrafter/RIFE/Hunyuan3D/UniRig là gói tùy chọn sau khi đo cấu hình và giấy phép;
   không bắt mọi khách cài tất cả.

Luồng đề xuất: ý tưởng/kịch bản → kế hoạch cảnh và vai → duyệt → chọn renderer → WAV theo vai/
khẩu hình → render từng cảnh → phụ đề/nhạc/ghép → duyệt và đăng qua phần mềm hiện có.

Điểm tích hợp dự kiến: `domain/animation.py`, `domain/creation.py`, provider mới cho scene/renderer,
`CreationService`, `ResourceGate`, bộ cài AI riêng, reuse speech/export/history/publishing hiện tại.
Giữ runtime tách khỏi `.venv` sản phẩm và lock Whisper/PyAV; chỉ hiển thị sẵn sàng sau phép thử thật.
