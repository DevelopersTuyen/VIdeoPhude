# Phương án nâng cấp Video.O.T: sản xuất nội dung và dựng video AI

Ngày khảo sát: 15/12/2026. Nguồn local đã có Khám phá tinh gọn, tạo video ảnh/thẻ,
chuyển động máy quay LumReels, Shorts và tạo ảnh local với gallery bố cục; chưa build.
**User đã làm rõ: cần nhân vật cử động trong cảnh hoạt hình 2D/3D. Video từ ảnh zoom/pan
chưa đáp ứng yêu cầu này**, bài xúc xích chưa đạt chất lượng nhân vật.
Đang kiểm bản thử 2D actor rig/động tác theo AI local; hướng dẫn và giới hạn:
[60-creative-video.md](../wiki/60-creative-video.md), [63-local-images-and-templates.md](../wiki/63-local-images-and-templates.md).

## 1. Tài liệu và phạm vi đối chiếu

- [Thiết kế quy trình video chăn nuôi](AI_VIDEO_CHAN_NUOI_PIPELINE_OPTIMIZATION.md): nghiệp vụ, nguồn kiến thức, kịch bản, phân cảnh, tạo media, kiểm tra chất lượng, phê duyệt, ngân sách và phục hồi.
- [Danh mục 40 repository](GITHUB_REPOSITORIES_AI_VIDEO_CHAN_NUOI.md): các lựa chọn tham khảo cho từng công đoạn; không phải danh sách dependency cần cài toàn bộ.
- [LumReels](https://github.com/lumtekvn/lumreels): đã đọc README, package, giấy phép và các phần mã tạo job/render/sandbox, chọn đoạn dài, kế hoạch dựng, B-roll, font và cấu hình LLM. Phiên bản package được đọc: **0.5.0**, nhánh `main` tại thời điểm khảo sát.
- Hiện trạng Video.O.T: [10-status](../wiki/10-status.md), [08-roadmap](../wiki/08-roadmap.md), [nội dung và khám phá](../wiki/41-content-and-discovery.md), [editor](../wiki/47-video-editor.md), [video từ ảnh](../wiki/48-images-to-video.md), [thư viện giọng](../wiki/57-voice-library.md), [VieNeu](../wiki/58-vieneu-voices.md); đối chiếu thêm domain và hợp đồng provider trong source.

Đây là khảo sát mã và tài liệu, chưa phải audit bảo mật toàn bộ upstream, đo hiệu năng hay xác nhận chạy trên máy khách. Các repository khác trong danh mục vẫn là ứng viên cần kiểm tra riêng trước khi dùng.

## 2. Kết luận sản phẩm

Định vị đề xuất: **trợ lý sản xuất và vận hành nội dung cho người bán hàng, chủ kênh và người làm nội dung**. Khách chọn đầu vào, kiểm tra nội dung và nhận bộ kết quả dùng để đăng; phần mềm điều phối những bước còn lại theo lựa chọn đã lưu.

Nên đánh giá tính năng bằng ba lợi ích: giảm công việc thủ công, tăng số đầu ra hữu ích từ nguyên liệu của khách và giảm thời gian sửa/chờ/làm lại. Số lượng model hoặc repository tích hợp không phải thước đo giá trị sản phẩm. Các lợi ích định lượng cần đo trên tác vụ thật trước khi quảng cáo.

### 2.1. Bốn nguồn đóng góp vào cùng sản phẩm

| Nguồn | Vai trò trong sản phẩm kinh doanh | Điều khách nhìn thấy |
|---|---|---|
| Video.O.T hiện có | Khám phá, tải/dịch, giọng, editor, queue, Telegram, đăng bài | Một quy trình liên tục và kết quả dùng lại được |
| Tài liệu pipeline | Tổ chức ý tưởng/kịch bản/cảnh, duyệt, kiểm tra và tiếp tục khi lỗi | Dễ sửa, biết đang làm đến đâu, không mất công đã hoàn thành |
| Tài liệu repository | Chọn thành phần phù hợp cho nghiên cứu, dựng và media | Bổ sung khả năng thực tế sau khi kiểm tra tương thích |
| LumReels | Dựng đồ họa theo nội dung, phong cách, chọn đoạn dài và kế hoạch biên tập | Có thêm video mới, nhiều clip ngắn và cách trình bày đẹp hơn |

### 2.2. Các công việc khách hàng mua phần mềm để hoàn thành

| Nhu cầu | Luồng thuận tiện đề xuất | Bộ kết quả |
|---|---|---|
| Chưa biết đăng gì | Khám phá hiện có → chọn ý tưởng → yêu cầu AI viết nội dung → duyệt → tạo video | Video, tiêu đề, caption, hashtag có nguồn khi có dữ liệu |
| Có sản phẩm cần bán | Chọn ảnh/clip, điền đặc điểm và thông tin đã xác nhận → chọn mẫu giới thiệu/review → duyệt nội dung → dựng | Video sản phẩm có giọng, phụ đề, logo và CTA của khách |
| Có video dài | Chọn nguồn → nhận đề xuất các đoạn → xem/sửa mốc → xuất những đoạn đã chọn | Nhiều clip ngắn độc lập, nội dung đăng riêng cho từng clip |
| Có video cần dịch | Luồng URL hiện có → dịch/lồng tiếng → chỉnh trong editor → nhận bộ nội dung đăng | Video đã xử lý và bài soạn tương ứng |
| Quản lý nhiều kênh | Chọn hồ sơ kênh → xử lý theo lô → duyệt từng kết quả → đưa vào lịch đăng hiện có | Danh sách nội dung, trạng thái, lịch và kết quả theo kênh |

Không tự bịa thông số/giá/công dụng của sản phẩm trong luồng bán hàng. Thông tin thiếu được hỏi hoặc để trống cho khách điền. Điểm đánh giá đoạn hay và đề xuất hashtag không được trình bày như bảo đảm viral/doanh thu.

### 2.3. Những tiện ích phải đi cùng tính năng sáng tạo

- **Hồ sơ kênh dùng lại**: logo, màu, font, giọng, ngôn ngữ, phong cách, CTA và nơi đăng. Hồ sơ nhận diện tách khỏi tài khoản/nơi đăng để một bộ nhận diện có thể dùng cho nhiều nơi.
- **Một dự án xuyên suốt**: nguồn đã chọn, kịch bản, cảnh, tiếng, phụ đề, bài soạn và kết quả xuất nằm cùng dự án; chuyển bước không yêu cầu chọn lại file hoặc sao chép nội dung thủ công.
- **Bộ đầu ra sẵn để duyệt/đăng**: video, tiêu đề, caption, hashtag, lời thoại TXT và ảnh bìa tùy chọn. Có thể mở, sửa hoặc chuyển thẳng sang phần đăng bài hiện có.
- **Thiết lập ít lần**: mẫu phù hợp từng công việc, lưu lựa chọn, hướng dẫn ngay chỗ thiếu thành phần; kiểm tra máy và chỉ cài runtime/model khi khách chọn dùng tính năng cần đến nó.
- **Biết thời gian, lỗi và cách xử lý**: tiến độ theo bước thực, thời gian đã chạy, ước tính có nhãn khi đủ dữ liệu; lỗi kèm hành động phù hợp, không chỉ hiện traceback hoặc đứng ở một phần trăm.
- **Kiểm soát tiền trước khi chạy**: dùng nguyên liệu/model local khi phù hợp; chế độ cloud phải cho biết cần tài khoản/chi phí và được khách chọn. Không âm thầm chuyển dịch vụ.
- **Sửa nhanh, làm tiếp nhanh**: xem trước, hoàn tác, sửa một cảnh hoặc đổi giọng/nhạc; giữ lại các phần tương thích đã hoàn thành.
- **Telegram là điều khiển bổ sung**: tận dụng bot đã có để nhận tác vụ, báo cần duyệt và gửi kết quả; mở rộng thao tác theo dự án mới, vẫn giữ xác nhận nơi đăng trước khi xuất bản.

Khách cần thấy hành động như “Tạo video”, “Tạo clip ngắn”, “Chỉnh”, “Đưa vào lịch”; tên engine, token, node graph và file manifest thuộc phần cài đặt/nâng cao.

### 2.4. Ưu tiên tinh gọn Khám phá hiện có

Phản hồi khách: Khám phá đang có quá nhiều thao tác. Đã đối chiếu `ui/research_dialog.py`: màn hình hiện đặt bộ lọc, trạng thái đăng nhập, bản dịch, sáu nút tác vụ, lịch sử, bảng/chi tiết, ghi chú/trạng thái ý tưởng và các hành động xuất/sao chép trong cùng một luồng cuộn. `_prepare_query` đã tự dịch khi tìm; `CombinedVideoSearch` đã kết hợp nguồn, nên không nên yêu cầu khách hiểu và bấm riêng từng công đoạn này.

**Màn tìm chính đề xuất:**

```text
[Bạn muốn tìm nội dung gì?                         ] [Tìm]
Nền tảng: TikTok, YouTube                  [Bộ lọc]

[Kết quả]    [Đã lưu]    [Lịch sử]

Danh sách video: nền tảng, tiêu đề, thông tin nguồn thực có
Chọn video → [Xem] [Xử lý video] [Lưu ý tưởng]
```

- Giữ nền tảng đang chọn hiển thị rõ; Bộ lọc chứa thị trường, ngôn ngữ từ khóa, ngôn ngữ hiển thị, khoảng thời gian và số kết quả. Nhớ lựa chọn trên máy. Chỉ đổi nền tảng khi người dùng chọn, không âm thầm tìm nền tảng khác.
- Một nút Tìm gọi luồng dịch cần thiết → tìm kết hợp → loại trùng/xếp kết quả bằng logic hiện có. Đưa sửa bản dịch/tìm lại riêng nguồn/cấu hình API vào nâng cao; không thêm nút chỉ vì bên trong có một bước kỹ thuật.
- Hiển thị cạnh Tìm rằng từ khóa/bộ lọc sẽ gửi tới nguồn đã chọn; giữ cơ chế đồng ý rõ ràng. Nếu có lưu lựa chọn cho phép thì phải do người dùng chủ động chọn và có cách thu hồi, không tự tích sẵn hay mở rộng sang nội dung/nhà cung cấp khác.
- Không bắt kiểm tra đăng nhập thủ công trước mọi lần tìm. Chỉ khi phương thức tìm cần phiên đăng nhập và nguồn báo chưa sẵn sàng mới hiện hành động Đăng nhập ngay tại nguồn đó. Giữ kết quả nguồn khác; không tự vượt xác minh hoặc báo đăng nhập thành công từ cấu hình cũ.
- Phân tích AI/tóm tắt có thể bật trong tùy chọn và chạy sau tìm khi model sẵn sàng; không làm mất/chặn kết quả nếu model lỗi. Chế độ tìm cơ bản không bắt buộc tải/nạp model khi người dùng tìm nguyên từ khóa.
- Đưa sao chép link/hashtag, xuất CSV và kiểm tra xu hướng vào menu Thêm. Chỉ hiện ghi chú/trạng thái khi lưu hoặc mở ý tưởng; chỉ hiện Dừng khi có tác vụ đang chạy.
- Đã lưu và Lịch sử mở trực tiếp danh sách tương ứng. Chọn một lần tìm cũ là xem kết quả đã lưu, không yêu cầu thêm nút Mở và không tự tìm qua mạng lại.
- Hành động Xử lý video dùng luồng tạo tác vụ từ link đã có, truyền sẵn nguồn và cấu hình phù hợp; các lựa chọn có ảnh hưởng đến kết quả vẫn xem/sửa được. Hành động tạo kịch bản/video mới từ ý tưởng chỉ được đưa vào khi luồng mới hoạt động thật.

Nghiệm thu tinh gọn trước khi thêm tính năng: dùng cấu hình đã lưu, chỉ cần nhập từ khóa và bấm Tìm; không cần bấm dịch, chọn phương thức tìm hay kiểm tra đăng nhập riêng. Sau khi chọn một kết quả có thể Xem/Xử lý/Lưu ngay. Chuyển Đã lưu/Lịch sử không mất từ khóa/kết quả. Kiểm tra Việt/Anh, cửa sổ nhỏ, offline, hủy, thiếu model, nguồn cần đăng nhập và lỗi một nguồn; không làm mất quyền chủ động gửi dữ liệu của khách.

Đã triển khai lõi tinh gọn này trên nguồn local ngày 15/12/2026, chưa build; xem [hướng dẫn và giới hạn](../wiki/59-discovery-simple.md). Phân tích AI vẫn là hành động trong Thêm, chưa tự chạy sau mỗi lượt tìm. Đã nối tạo nội dung mới từ kết quả ở F89, xem [60-creative-video.md](../wiki/60-creative-video.md). Kiểm chứng và backlog trong `wiki/13-validation.md` và `wiki/08-roadmap.md`.

**Chăn nuôi là một hồ sơ nội dung chuyên biệt**. Trong hồ sơ này giữ ba nhóm Mẹo chuồng trại / Nhận biết bệnh / Xử lý & phòng bệnh và quy tắc nguồn, duyệt chuyên môn của tài liệu. Sản phẩm chung có thể thêm hồ sơ kiến thức, kể chuyện, bán hàng, review mà không buộc mọi khách dùng chủ đề chăn nuôi.

## 3. Nền tảng hiện có cần dùng lại

| Phần hiện có | Dùng lại cho nâng cấp | Phần cần mở rộng |
|---|---|---|
| Khám phá và AI đề xuất bài đăng | Tìm nguồn, dịch từ khóa, lưu ý tưởng, caption/hashtag | Thu thập có lịch, gom chủ đề, bằng chứng xu hướng, tránh lặp ý tưởng đã làm |
| Ollama / `ContentModel` | Tóm tắt, phân loại, phản hồi JSON | Kịch bản dài, scene plan, model sáng tạo tùy chọn |
| Whisper và thư viện giọng | Chép lời, lời đọc Việt/Anh, audio cache | Mốc từng từ khi cần, đối chiếu lời đọc với kịch bản |
| Video từ ảnh | Bố cục, lời đọc theo ảnh, lưu dự án, render từng cảnh | Scene hỗn hợp ảnh/clip/đồ họa, nhân vật và phong cách dùng chung |
| Timeline và editor | Cắt/tách/đảo đoạn, sửa phụ đề, nhạc | Nhiều nguồn media, track cảnh minh họa và đồ họa; domain timeline hiện chủ yếu cắt trên một nguồn |
| Queue/checkpoint/revision | Tiến độ, hủy, lưu và tiếp tục | Trạng thái từng cảnh, job tạo media bên ngoài, đối soát và ngân sách |
| Đăng bài, Telegram, bản quyền | Nhận kết quả mới, gửi video/caption, đưa vào lịch | Nhận loại dự án mới và chuyển yêu cầu duyệt theo lựa chọn người dùng |

FFmpeg, Whisper, VieNeu, OCR, Telegram và đăng bài đã có; không tính lại chúng thành các tính năng hoàn toàn mới. Ghép ảnh tĩnh đang có chưa tương đương với tạo cảnh hoạt họa hoặc tạo clip bằng model sinh video.

## 4. Các tính năng mới nên triển khai

| Mã | Tính năng khách sử dụng | Kết quả cụ thể | Nguồn ý tưởng |
|---|---|---|---|
| N01 | Tạo video từ nội dung | Nhập chủ đề/kịch bản, chọn thời lượng/phong cách/giọng → xem cảnh → xuất video | Hai tài liệu + LumReels |
| N02 | Thư viện phong cách và bộ nhận diện | Chọn mẫu review, kể chuyện, đồ họa, bán hàng; lưu font, màu, logo, intro/outro của kênh | Template engine + LumReels |
| N03 | Storyboard có thể sửa từng cảnh | Mỗi cảnh có lời đọc, thời lượng, ảnh/clip, góc máy và trạng thái; thay hoặc tạo lại một cảnh | Pipeline + scene library |
| N04 | Video dài thành nhiều Shorts | AI đề xuất đoạn có mở đầu/kết ý, điểm và lý do; xem/sửa mốc rồi xuất nhiều video | LumReels long-video |
| N05 | Dựng video bằng AI | Đề xuất bỏ khoảng lặng/nói lại, zoom, phụ đề theo từ, sửa bằng yêu cầu như “bỏ 3 giây đầu” | LumReels edit/planner |
| N06 | Cảnh minh họa theo lời nói | Tìm trong kho clip của khách; tùy chọn tìm Pexels/Pixabay, duyệt cảnh và vị trí chèn | LumReels B-roll |
| N07 | Đề xuất chủ đề có bằng chứng | Gom kết quả theo nội dung, nguồn/thời điểm, phát hiện ý tưởng đã sản xuất; chọn danh sách để tạo dự án | Collector/ranking trong tài liệu |
| N08 | Kho tài liệu và kịch bản có nguồn | Nhập URL/PDF/tài liệu; hiện nhận định quan trọng gắn nguồn và phần cần duyệt | Research/RAG/claim map |
| N09 | Tạo ảnh và clip AI theo cảnh | Chọn nhà cung cấp, xem giới hạn/ước tính, gửi cảnh đã duyệt, theo dõi và tải kết quả | Image provider + Flow/Veo hoặc ComfyUI |
| N10 | Kiểm tra video trước khi xuất | Báo lỗi file, thiếu tiếng, chữ lỗi/tràn, cảnh đen/đứng bất thường; đánh dấu thời điểm cần xem | QC trong tài liệu + LumReels fontcheck |
| N11 | Nhiều phiên bản từ một nội dung | Chọn vài phong cách/giọng/tỉ lệ, xuất thành các bản riêng, giữ nguồn và bản cũ | LumReels batch + revision hiện có |
| N12 | Quản lý chi phí và tiếp tục theo cảnh | Biết cảnh nào tốn token/credit, giới hạn lượt thử, giữ cảnh đã đạt khi restart | Budget/state trong tài liệu |
| N13 | Bàn giao sang CapCut | Gói clip, tiếng, SRT, timeline; tạo draft trực tiếp nếu phiên bản thực tế tương thích | pyCapCut/VectCutAPI trong danh mục |

Đây là danh sách tổng thể. N01/N02/N03 đã có lát cắt ảnh/thẻ tĩnh, hồ sơ kênh và sửa cảnh trên nguồn local;
chưa coi toàn bộ thư viện động hoặc provider tạo media đã hoàn thành. Trạng thái chi tiết ở `wiki/08-roadmap.md`.
Điểm N04 là đánh giá nội dung do model đưa ra, không phải xác suất video sẽ viral. N07 chỉ gắn nhãn xu hướng khi có dữ liệu nguồn phù hợp; không tự bịa số lượt xem hoặc độ hot.

## 5. LumReels tích hợp được gì, bằng cách nào?

### 5.1. Các phần có cơ sở từ mã nguồn

- **Tạo cảnh đồ họa**: AI tạo HTML/SVG/Canvas/WebGL/Three.js; renderer dùng HyperFrames và Chrome để xuất MP4. Đây là hoạt họa/đồ họa, không tự biến một video bất kỳ thành phim 3D chân thực.
- **Phong cách**: catalogue đọc được có 163 mục. Mỗi phong cách chủ yếu là hướng dẫn chữ, không phải một video mẫu có thể thay chữ là luôn chạy đúng. Nên thử một nhóm nhỏ trước khi đưa vào bản thương mại.
- **Video dài**: `edit/long-select.mjs` có chia transcript, chọn theo ID câu, kiểm tra ranh giới, gom kết quả và loại đoạn trùng. Có thể học thiết kế này và dùng transcript/checkpoint của Video.O.T.
- **Tự dựng**: `edit/planner.mjs`, `edit/pipeline.mjs`, `edit/edl.schema.json` có kế hoạch cắt, khung, zoom, phụ đề, nhạc và B-roll. Muốn sửa được trong editor của Video.O.T phải có bước chuyển đổi kế hoạch dựng; không chỉ nhận một MP4 đã render.
- **Cảnh minh họa**: `edit/broll-stock.mjs` có connector Pexels/Pixabay, tải và lưu metadata. Khách cần cấu hình nguồn phù hợp; clip tự có vẫn là một đường sử dụng độc lập.
- **Đổi âm thanh**: CLI có nhánh trộn lại tiếng trên hình đã render. Có thể mở rộng cache hiện tại để đổi giọng/nhạc mà không dựng lại toàn bộ phần hình nếu nội dung và timing tương thích.
- **Model**: có lớp provider cho Anthropic, OpenAI-compatible và Ollama/LM Studio. Việc có giao thức tương thích chưa chứng minh model nhỏ trên máy khách viết được mọi cảnh tốt.
- **Kiểm chữ**: có kiểm tra font, glyph và cảnh xem trước. Cần thêm bộ ca tiếng Việt, nhiều dòng và dấu trước khi đưa vào Video.O.T.

Nguồn trực tiếp: [CLI](https://github.com/lumtekvn/lumreels/blob/main/cli.mjs), [renderer](https://github.com/lumtekvn/lumreels/blob/main/engine/render.mjs), [chọn đoạn dài](https://github.com/lumtekvn/lumreels/blob/main/edit/long-select.mjs), [schema dựng](https://github.com/lumtekvn/lumreels/blob/main/edit/edl.schema.json), [B-roll](https://github.com/lumtekvn/lumreels/blob/main/edit/broll-stock.mjs), [provider](https://github.com/lumtekvn/lumreels/blob/main/generator/llm.mjs).

### 5.2. Cách ghép vào desktop hiện tại

Giữ UI PySide6 và wizard URL 7 bước. Dùng một nơi **Tạo video** có các lựa chọn đầu vào “Từ ý tưởng/nội dung”, “Từ ảnh/clip sản phẩm”, “Từ video dài” và “Xử lý video có sẵn”. Đây là thiết kế điều hướng cần thử trên UI hiện tại, không bắt buộc thêm một loạt nút trên thanh đầu.

Khám phá vẫn là màn tìm và lưu ý tưởng hiện có; bổ sung hành động “Tạo video từ lựa chọn” để chuyển kết quả và nguồn vào dự án. “Studio AI” nếu dùng là tên nơi chỉnh kịch bản/cảnh, không phải một ứng dụng thứ hai hoặc bản sao Khám phá.

Các bước dùng chung gồm Nội dung → Cảnh → Dựng/xem trước → Kết quả/đăng. Kết quả về Lịch sử/editor/Telegram/phần đăng hiện có, giữ tên dự án và hồ sơ kênh. Thêm cấu hình sáng tạo và kiểm tra runtime vào Cài đặt AI, đủ Việt/Anh.

Với renderer LumReels, thử adapter gọi CLI trong worker bằng argv và tệp JSON/artifact. Chọn mode tường minh, runtime riêng, thư mục công việc riêng, đọc tiến độ và quản lý cả cây tiến trình khi hủy. Không cần mang web UI/REST server của LumReels vào bản desktop chỉ để render.

Nếu chỉ học thuật toán chọn đoạn, prompt hoặc thư viện scene, ưu tiên viết adapter Python dùng hợp đồng của Video.O.T; không bắt cả tính năng này phụ thuộc Node khi không cần renderer HTML. Nhánh render đồ họa mới có yêu cầu Node 22+, Chrome, HyperFrames và dependency riêng theo `package.json` được khảo sát.

Không dùng trình duyệt render chung profile đăng Fanpage. Không cho mã HTML/JavaScript do AI sinh quyền đọc cấu hình, cookie, key hay toàn bộ thư mục người dùng. Upstream có sandbox/CSP nhưng vẫn cần kiểm tra cơ chế cô lập thực tế của bản tích hợp.

### 5.3. Các giới hạn cần giữ khi bán sản phẩm

- Repo công bố [MIT](https://github.com/lumtekvn/lumreels/blob/main/LICENSE), đồng thời có [thông báo thành phần bên thứ ba](https://github.com/lumtekvn/lumreels/blob/main/THIRD_PARTY_NOTICES.md). Kiểm tra riêng renderer, font, thư viện, model và asset trước khi đóng gói/phân phối; không coi toàn bộ gói là cùng một giấy phép.
- Render local không có nghĩa mọi bước AI miễn phí. Chế độ Ollama chỉ chạy offline sau khi đã có đủ model/runtime/asset và khả năng thực tế đã được kiểm tra. Cloud cần cấu hình, đồng ý gửi nội dung và hiển thị chi phí.
- Không giữ cơ chế tự chuyển sang cloud hoặc tự cập nhật dependency upstream ngoài lựa chọn của khách. Pin phiên bản đã thử và để bộ cập nhật của Video.O.T quản lý.
- Không chạy `npm install`, setup Python hay model của LumReels chung môi trường Whisper đang đóng gói. Giữ lockfile/PyAV hiện tại; runtime bổ sung cài riêng theo lựa chọn.
- LumReels không thay thế collector có quyền truy cập, kho căn cứ khoa học, approval theo revision hoặc job Flow/Veo. Những phần này vẫn phải xây từ thiết kế trong hai tài liệu.
- Bản LumReels khảo sát có dấu beta cho Edit/Long/B-roll. Cần thử Windows, đường dẫn Unicode, máy thiếu Chrome/runtime, máy RAM thấp, hủy và resume trước khi quảng bá mức hoàn thiện.

## 6. Luồng sản xuất kết hợp

```mermaid
flowchart TD
    A[Ý tưởng nhập tay / Khám phá] --> B[Nguồn và kịch bản]
    B --> C[Duyệt kịch bản đúng phiên bản]
    C --> D[Storyboard có thể sửa]
    D --> E[Ảnh / clip của khách]
    D --> F[Đồ họa LumReels]
    D --> G[Provider tạo ảnh / video AI tùy chọn]
    E --> H[Kiểm tra và dựng từng cảnh]
    F --> H
    G --> H
    H --> I[Giọng / phụ đề / nhạc hiện có]
    I --> J[Preview và duyệt thành phẩm]
    J --> K[Xuất / Lịch sử / Telegram / Đăng bài]
```

Luồng video dài vào bước chọn đoạn rồi chuyển từng đoạn sang storyboard/editor; không phải chạy lại download, nhận dạng hoặc dịch nếu artifact tương thích đã có.

Hai lần duyệt áp dụng cho luồng sản xuất sáng tạo này. Sửa kịch bản tạo revision mới; chỉ vô hiệu hóa/tạo lại phần phụ thuộc đã thay đổi. Media cloud chưa rõ kết quả phải đối soát trước khi gửi lại. Duyệt thành phẩm không đồng nghĩa tự đăng: vẫn dùng lựa chọn nơi đăng và ủy quyền hiện có.

## 7. Thứ tự triển khai phù hợp Video.O.T

### Đợt 1 — Hoàn thành luồng từ đầu vào tới bộ kết quả

Làm lần lượt hai lát cắt có thể dùng thật; không chờ đủ mọi engine mới bàn giao.

1. **Ý tưởng/ảnh sản phẩm → video hoàn chỉnh**: từ Khám phá hoặc nhập tay, có kịch bản duyệt được, cảnh sửa được, một nhóm phong cách đã kiểm, giọng/phụ đề/nhạc và bộ kết quả. Lưu hồ sơ kênh và chuyển sang bài soạn/lịch hiện có. Kết hợp N01/N02/N03, kiểm tra cơ bản và checkpoint.
2. **Video dài → nhiều clip có nội dung đăng**: dùng transcript khi tương thích, đề xuất các đoạn, cho xem và chỉnh mốc, xuất lựa chọn rồi soạn tiêu đề/caption riêng. Đây là N04 trên cùng nền dự án và kết quả.

Nghiệm thu theo thao tác khách: không phải đi chọn lại file giữa các màn; video có tiếng/chữ; kết quả nằm trong Lịch sử và chọn được để đăng; đóng/mở không mất công đã làm; sửa một cảnh chỉ chạy lại phần phụ thuộc. Đo số thao tác, thời gian khách chủ động làm và số bản phải sửa trên bộ mẫu trước/sau.

### Đợt 2 — Tự dựng và sản xuất hàng loạt

N05/N06/N10/N11, mở rộng nhiều nguồn media, hồ sơ kênh và tiện ích theo lô.

- Duyệt đề xuất cắt/zoom/caption, cảnh minh họa có track riêng, sửa bằng câu lệnh với preview/undo.
- Xuất nhiều bản từ một nội dung; trộn lại tiếng khi có thể giữ hình; kiểm chữ, timing, mất tiếng; ảnh bìa tùy chọn, danh sách nội dung theo kênh và lệnh Telegram cho dự án mới.
- Nghiệm thu: đổi yêu cầu không phân tích lại video vô ích; không cắt lẹm lời; crop không làm mất nhân vật chính theo bộ ca thử; giữ bản gốc và nguồn media.

### Đợt 3 — Nghiên cứu có nguồn và sinh media

N07/N08/N09, hoàn chỉnh N12; N13 làm tùy chọn theo nhu cầu CapCut thực tế.

- Mở rộng Khám phá thành danh sách chủ đề có bằng chứng và lịch sử đã sản xuất.
- Kho tài liệu/claim map, preset chăn nuôi và duyệt nội dung chuyên môn.
- Provider ảnh/clip với capability, job ID, ngân sách, retry từng cảnh; manual import vẫn dùng được khi chưa cấu hình cloud.
- Nghiệm thu: nguồn truy xuất được, không bịa dữ liệu thiếu, không tạo media trả phí trước duyệt, không submit lặp khi timeout, không vượt ngân sách, CapCut không ghi đè draft cũ.

Không cần cài n8n, Redis, Celery, dựng web frontend hoặc gom cả 40 repository cho bản một máy. ComfyUI/Wan/LTX là nhánh nghiên cứu phần cứng riêng, chưa nên buộc máy khách phổ thông tải.

## 8. Những con số chưa thể cam kết

- Mức giảm token 60–80% trong tài liệu là mục tiêu thử nghiệm, chưa có baseline của luồng mới trong Video.O.T.
- Chưa đo thời gian render/phút, VRAM, độ đúng của auto-cut/crop, chất lượng Ollama sinh cảnh hay tỉ lệ tạo cảnh đạt lần đầu trên máy khách.
- Mục 2.4, tạo video từ ý tưởng F89, chuyển động LumReels F89B và video dài → Shorts F90
  đã có trên nguồn local. Đã chạy bộ tải/cài runtime LumReels và Qwen/VieNeu/Whisper/FFmpeg thật;
  chưa đo video dài/máy khách, chưa kiểm API sinh media hay đăng bài cho luồng mới.
  Không đổi dependency Python hoặc build sản phẩm; chi tiết `wiki/60-creative-video.md`,
  `wiki/61-lumreels-motion.md`, `wiki/62-long-video-shorts.md` và `wiki/13-validation.md`.

Hướng triển khai ưu tiên: **một sản phẩm giúp khách từ ý tưởng/nguyên liệu đến bộ video và nội dung đăng**, bắt đầu từ luồng tạo video và video dài thành Shorts; mở rộng tự dựng/B-roll và sinh media trên cùng nền dự án. Tiện ích lưu cấu hình, sửa nhanh, tiếp tục, nhận kết quả và đăng bài phải đi cùng từng đợt, không để đến cuối.
