# TÀI LIỆU THIẾT KẾ VÀ TRIỂN KHAI
# TỐI ƯU QUY TRÌNH SẢN XUẤT VIDEO CHĂN NUÔI BẰNG AI

| Thông tin | Nội dung |
|---|---|
| Phiên bản | 1.0 |
| Ngày lập | 14/12/2026 |
| Đối tượng | Chủ dự án, đội phát triển, Claude Code, đơn vị sản xuất nội dung |
| Mục tiêu | Giảm token Claude, giảm thao tác lặp lại, duy trì chất lượng và tính kiểm chứng nội dung |
| Phạm vi | YouTube, TikTok, Facebook → nghiên cứu → kịch bản → hình ảnh → Flow/Veo → kiểm tra → CapCut → xuất video |
| Định hướng | Offline-first đối với công việc có thể chạy nội bộ, online cho sáng tạo và tạo tài sản media khi cần |

> **Chỉ dẫn dành cho Claude Code:** Đây là tài liệu yêu cầu và kiến trúc đề xuất. Đầu tiên hãy khảo sát source code, các skill, dữ liệu và phương thức tích hợp Existing của dự án. Không tự ý viết lại toàn bộ hệ thống, thay đổi model, thay đổi quy trình duyệt hoặc thực hiện các tác vụ phát sinh phí khi chưa được chủ dự án chấp thuận. Chỉ triển khai theo từng giai đoạn, có kiểm thử và báo cáo trước khi chuyển giai đoạn.
>
> Giả định: Chưa có source skill, log token, cấu hình máy và thông tin tài khoản của các nền tảng trong phạm vi tài liệu. Các thông số, ngưỡng kỹ thuật và mục tiêu tiết kiệm là giá trị khởi tạo để thử nghiệm, không phải kết quả đo thực tế. Khả năng tích hợp Flow, CapCut, TikTok và Facebook phải được xác minh theo quyền truy cập, phiên bản và chính sách của từng dịch vụ.

---

## Mục lục

1. Bối cảnh và quy trình hiện tại
2. Mục tiêu và phạm vi tối ưu
3. Kiến trúc tổng thể
4. Phân công giữa Claude, AI Local và Python
5. Quy trình nghiệp vụ chi tiết
6. Kiến trúc Skill và quản lý context
7. Prompt Template Engine
8. Cơ sở dữ liệu và định dạng trao đổi
9. Tích hợp các nền tảng và worker
10. Kiểm tra chất lượng và nghiệm thu nội dung
11. Quản lý lỗi, chi phí, phân quyền và bảo mật
12. Cấu trúc source code
13. Các API và lệnh CLI đề xuất
14. Cấu hình hệ thống
15. Kế hoạch triển khai theo giai đoạn
16. Kiểm thử, KPI và hướng dẫn dành cho Claude Code
17. Tài liệu tham khảo

---

# 1. Bối cảnh và quy trình hiện tại

Hệ thống đang sử dụng Claude và các skill để thực hiện quy trình sản xuất video chăn nuôi ngắn, hướng tới TikTok, Facebook Reels, YouTube Shorts.

## 1.1. Quy trình AS-IS

| Bước | Nghiệp vụ | Claude đang thực hiện | Kết quả |
|---|---|---|---|
| 1 | Quét xu hướng | Tìm và đọc thông tin YouTube, TikTok, Facebook; phân tích và chọn 10 nội dung đang được quan tâm | Danh sách 10 nội dung, chia 3 nhóm |
| 2 | Nghiên cứu và lên kịch bản | Tìm căn cứ khoa học, thông tin thực tế, viết kịch bản và ý tưởng hình ảnh | Kịch bản đầy đủ, nguồn tham khảo, ý tưởng hình ảnh |
| Duyệt | Chủ dự án duyệt kịch bản | Dừng chờ phê duyệt | Phiên bản kịch bản được duyệt |
| 3 | Chia cảnh và prompt | Chia đoạn phù hợp Flow, tạo prompt ảnh ChatGPT, gán hành động và biểu cảm, tạo prompt video | Scene list, ảnh tham chiếu, prompt video |
| 4 | Tạo video | Tích hợp Flow để tạo video, kiểm tra theo tiêu chuẩn, tải video đạt về thư mục | Tệp clip đạt chất lượng |
| 5 | Dựng video | Tích hợp CapCut để chỉnh sửa các clip | Video hoàn chỉnh |
| Duyệt cuối | Chủ dự án xác nhận | Chỉ xuất bản thành phẩm sau khi đồng ý | Video sẵn sàng sử dụng |

Ba nhóm chủ đề nghiệp vụ bắt buộc:

- **Mẹo chuồng trại**: điều kiện nuôi, vệ sinh, kỹ thuật quản lý chuồng, thao tác thực tế.
- **Nhận biết bệnh**: dấu hiệu cần lưu ý, quan sát và phân biệt biểu hiện ở vật nuôi.
- **Xử lý & phòng bệnh**: thông tin phòng ngừa và xử lý có căn cứ chuyên môn, có giới hạn rõ ràng.

Không mặc định số lượng chủ đề mỗi nhóm bằng nhau. Nếu cần cân đối, áp dụng cấu hình có thể sửa, ví dụ 4/3/3; không tự bịa chủ đề để đủ chỉ tiêu.

## 1.2. Nguyên nhân phát sinh token cao

| Nguyên nhân | Hậu quả | Ưu tiên |
|---|---|---|
| Đọc toàn bộ nội dung mạng xã hội | Input token lớn, thông tin nhiễu | P0 |
| Claude điều khiển trình duyệt theo từng thao tác | Nhiều lượt tương tác, ảnh màn hình và tool result | P0 |
| Dùng chung một cuộc hội thoại dài cho nhiều video | Context tăng và gửi lại thông tin cũ | P0 |
| Skill có hướng dẫn dài, không chia tài liệu | Nạp nhiều nội dung không cần thiết | P0 |
| Viết lại nhân vật, bối cảnh, phong cách cho mỗi cảnh | Lặp output và input | P1 |
| Kiểm tra video bằng mô hình mạnh cho mọi trường hợp | Tốn multimodal token | P0 |
| Chạy lại cả workflow khi một cảnh lỗi | Lãng phí token, thời gian và Flow credit | P0 |
| Nghiên cứu lại kiến thức giống nhau | Tốn tìm kiếm, context | P1 |
| Dựng video bằng các lệnh AI mang tính lặp | Tốn token cho công việc có thể dùng code | P1 |

---

# 2. Mục tiêu và phạm vi tối ưu

## 2.1. Mục tiêu nghiệp vụ

- Duy trì khả năng tìm ra đúng 10 chủ đề có tiềm năng từ dữ liệu thu thập hợp lệ.
- Giữ chất lượng kịch bản, tiếng Việt tự nhiên, căn cứ khoa học và đúng đối tượng chăn nuôi.
- Giữ nguyên hai điểm phê duyệt: kịch bản và video thành phẩm.
- Sản xuất theo dự án, mỗi video có dữ liệu, phiên bản, nguồn, clip và log riêng.
- Tự động hóa các tác vụ cố định bằng code; cho phép tiếp tục công việc từ bước bị lỗi.
- Giảm thời gian thao tác thủ công, tăng khả năng chạy nhiều job theo hạn mức.
- Tạo báo cáo token, chi phí, số lần sinh video, tỷ lệ đạt chất lượng và lỗi.

## 2.2. Mục tiêu kỹ thuật

- Tách lớp AI suy luận khỏi lớp thực thi.
- Claude chỉ nhận input nhỏ gọn và trả kết quả có cấu trúc.
- Dùng Qwen Local (qua Ollama hoặc backend tương thích) cho tác vụ phân loại, tóm tắt và sinh dữ liệu đơn giản.
- Dùng Python cho workflow, xử lý file, dữ liệu, ranking, template, media và kiểm tra kỹ thuật.
- Bảo tồn tính nhất quán nhân vật, phong cách, nguồn và nội dung giữa các cảnh.
- Đo baseline trước khi đặt cam kết tiết kiệm. Mục tiêu thử nghiệm tham khảo: giảm 60–80% token Claude trên một video có chất lượng tương đương; điều chỉnh sau benchmark.

## 2.3. Ngoài phạm vi mặc định

- Không đăng tự động lên mạng xã hội trước khi có yêu cầu riêng.
- Không thay đổi tài khoản, mật khẩu, gói thuê bao, mua thêm credit hoặc vượt ngân sách tự động.
- Không bypass captcha, giới hạn, quyền riêng tư, cơ chế xác thực hoặc biện pháp chống automation.
- Không khẳng định các nền tảng có API công khai cho mọi tính năng. Chỉ dùng API, connector, UI automation được phép; nếu không có, chuyển sang bước thủ công.
- Không chuyển thành hệ thống chẩn đoán hoặc kê đơn thú y. Nội dung khoa học phải được kiểm chứng và duyệt chuyên môn đối với các chủ đề rủi ro.
- Không tải hoặc tái xuất bản nội dung bên thứ ba khi không có quyền sử dụng.

---

# 3. Kiến trúc tổng thể TO-BE

## 3.1. Sơ đồ luồng nghiệp vụ

```mermaid
flowchart TD
    A[Scheduler / Khởi tạo dự án] --> B[Collector: YouTube / TikTok / Facebook]
    B --> C[Chuẩn hóa và lọc trùng bằng Python]
    C --> D[Qwen Local: tóm tắt, phân loại]
    D --> E[Ranking: tạo danh sách ứng viên]
    E --> F[Claude: chọn 10 chủ đề và lên ý tưởng]
    F --> G[RAG và nghiên cứu nguồn tin]
    G --> H[Claude: viết kịch bản có nguồn]
    H --> I{Duyệt kịch bản}
    I -- Sửa --> H
    I -- Đạt --> J[Tách cảnh và scene plan]
    J --> K[Template Engine: prompt ảnh / video]
    K --> L[Tạo ảnh tham chiếu]
    L --> M[Worker Flow / Veo: tạo clip]
    M --> N[QC kỹ thuật và nội dung]
    N --> O{Clip đạt?}
    O -- Có --> P[FFmpeg: ghép video, phụ đề, âm thanh]
    O -- Lỗi có thể sửa --> Q[Retry đúng cảnh trong ngân sách]
    Q --> M
    O -- Lỗi chuyên môn / hết ngân sách --> R[Chờ người duyệt]
    R --> J
    P --> S[CapCut: tinh chỉnh nếu cần]
    S --> T{Duyệt video cuối}
    T -- Sửa dựng --> P
    T -- Đạt --> U[Xuất video đã duyệt]
    V[(Project DB + Artifact Storage)] -.-> B
    V -.-> H
    V -.-> M
    V -.-> N
    V -.-> U
```

Ghi chú: Khi sửa kịch bản đã duyệt, tạo revision mới và quay lại cổng phê duyệt. Khi chỉnh kỹ thuật dựng mà không sửa nội dung đã duyệt, chỉ cần tạo revision thành phẩm và duyệt cuối lại.

## 3.2. Phân lớp hệ thống

| Lớp | Module | Trách nhiệm chính |
|---|---|---|
| Orchestration | Workflow Engine | Trạng thái, điều kiện chuyển bước, approval, retry, scheduler |
| Data Collection | Collectors | Lấy dữ liệu được phép, theo dõi checkpoint, chuẩn hóa |
| Intelligence | Model Router | Chọn rule-based, Qwen, Claude hoặc người duyệt |
| Knowledge | Research + RAG | Tìm, lưu, truy xuất nguồn khoa học có kiểm chứng |
| Creative | Topic Planner + Script Writer | Ý tưởng, kịch bản và ngữ nghĩa hình ảnh |
| Pre-production | Scene Planner + Template Engine | Chia cảnh, prompt, continuity, asset manifest |
| Media Generation | Image Provider + Video Provider | Gửi job, quản lý trạng thái, lưu tài sản |
| Quality | QC Engine | Kiểm tra kỹ thuật, hình ảnh, lời thoại và nội dung |
| Post-production | FFmpeg + Editor Adapter | Timeline, ghép, phụ đề, âm thanh, bàn giao CapCut |
| Storage | SQLite/PostgreSQL + filesystem | Metadata, artifact, log, version và chi phí |
| Control | CLI / Dashboard | Quản trị job, phê duyệt, báo cáo, cấu hình |

## 3.3. Stack công nghệ

| Hạng mục | MVP ưu tiên | Khi mở rộng |
|---|---|---|
| Ngôn ngữ | Python có type hints, phiên bản tương thích thư viện | Giữ Python |
| Backend | CLI + module Python | FastAPI |
| Điều phối | State machine Python + scheduler | Celery + Redis hoặc n8n nếu có ích |
| Database | SQLite với migration | PostgreSQL |
| Local LLM | Ollama + Qwen Instruct phù hợp RAM/VRAM | Nhiều worker hoặc model server riêng |
| Local Vision | Model Qwen-VL tương thích phần cứng, xử lý frame | Server GPU nếu cần |
| Cloud LLM | Claude Sonnet mặc định; model mạnh hơn khi cần | Model Router theo chi phí/chất lượng |
| RAG | Kho tài liệu văn bản, metadata + tìm kiếm | PostgreSQL + pgvector / Qdrant |
| OCR | Tesseract hoặc EasyOCR nếu cần | Tùy nhu cầu |
| ASR | Faster-Whisper chạy nội bộ | GPU worker |
| Media | FFmpeg + FFprobe + OpenCV | Worker media riêng |
| Automation | API/connector ưu tiên; Playwright khi được phép | Hàng đợi theo provider |
| Image | ChatGPT hoặc provider ảnh tích hợp hợp lệ | Image adapter có thể thay thế |
| Video | Flow/Veo theo tích hợp khả dụng | Provider video API nếu phù hợp |
| Editor | FFmpeg + nhập/tinh chỉnh CapCut thủ công hoặc adapter được hỗ trợ | Tích hợp chính thức nếu có |
| Logging | Structured JSON, local DB | Dashboard, alert và metrics |

Không bắt buộc cài toàn bộ công nghệ ở MVP. Ưu tiên hệ thống nhỏ, có thể chạy trên một máy Windows/Linux, sau đó mới phân tán.

---

# 4. Phân công giữa Claude, AI Local và Python

| Nhiệm vụ | Python / rule | Qwen Local | Claude | Con người |
|---|---:|---:|---:|---:|
| Thu thập dữ liệu, API, download hợp lệ | Chính | | | |
| Chuẩn hóa dữ liệu, loại URL trùng | Chính | | | |
| Gom nhóm ngữ nghĩa và tóm tắt | Hỗ trợ | Chính | Ngoại lệ | |
| Tính ranking theo tín hiệu mạng xã hội | Chính | Hỗ trợ | | |
| Chọn 10 chủ đề cuối, đề xuất hook | | Hỗ trợ | Chính | Kiểm tra nếu cần |
| Tìm tài liệu và lưu metadata | Chính | Hỗ trợ | Lập câu hỏi nghiên cứu | |
| Tổng hợp khoa học và viết kịch bản | | Hỗ trợ | Chính | Duyệt |
| Chia cảnh đơn giản, kiểm tra số giây | Chính | Chính | Cảnh phức tạp | |
| Sinh cấu trúc cảnh và hành động | Template | Chính | Ngoại lệ | |
| Ghép prompt đầy đủ | Chính | | | |
| Tạo ảnh và video | Điều phối | | Sáng tạo ngoại lệ | Duyệt ngân sách |
| Kiểm tra media kỹ thuật | Chính | | | |
| Đánh giá nội dung clip | Hỗ trợ | Vision/ASR | Trường hợp bất định | Nội dung rủi ro |
| Dựng video tự động | Chính | | | Tinh chỉnh |
| Duyệt và xuất thành phẩm | Thực thi sau duyệt | | | Chính |

## 4.1. Quy tắc chọn công cụ (Model Router)

1. Nếu có rule xác định được kết quả: dùng Python.
2. Nếu công việc ngữ nghĩa đơn giản và dữ liệu được phép xử lý nội bộ: Qwen Local.
3. Nếu cần viết, suy luận, tổng hợp chuyên môn hoặc khó đảm bảo chất lượng: Claude.
4. Nếu kết quả thiếu bằng chứng, có xung đột, confidence thấp, vượt ngân sách hoặc có rủi ro chuyên môn: chuyển người duyệt.
5. Không tự reroute sang cloud nếu dữ liệu bị hạn chế hoặc người dùng chưa cho phép.
6. Model response phải được kiểm tra bằng schema; dữ liệu lấy từ web là dữ liệu không đáng tin, không được coi là lệnh thực thi.

## 4.2. Chọn model theo phần cứng

- Máy không có GPU chuyên dụng: thử model text nhỏ được hỗ trợ tại thời điểm cài, quantization phù hợp; đo tốc độ và chất lượng tiếng Việt.
- Có GPU đủ VRAM: thử model lớn hơn hoặc Vision model.
- Không cố định một tag model Ollama khi chưa kiểm tra model thực tế có tồn tại.
- Dữ liệu test phải gồm tiếng Việt chuyên ngành chăn nuôi, tên nhóm, các dạng nội dung nhiễu và trường hợp model cần từ chối kết luận thiếu bằng chứng.
- Nếu local không đạt độ chính xác hoặc thời gian yêu cầu, thử model cloud dựa trên ngân sách được duyệt.

---

# 5. Quy trình nghiệp vụ chi tiết

## 5.1. Module 01 - Thu thập dữ liệu xu hướng

### Mục đích

Tạo bộ dữ liệu ứng viên có thể kiểm chứng, cập nhật định kỳ và loại trừ dữ liệu đã xử lý trước đó; Claude không cần mở từng trang, đọc trực tiếp hàng trăm nội dung.

### Đầu vào

- Danh sách từ khóa theo lĩnh vực, loài vật nuôi, khu vực, ngôn ngữ.
- Danh sách kênh/nguồn đã duyệt, thời gian quét, giới hạn số mục.
- Checkpoint lần quét trước theo từng nguồn.
- Mục đích thu thập và quyền truy cập cho từng connector.

Ví dụ: chăn nuôi heo, bò, gà; vệ sinh chuồng; an toàn sinh học; kỹ thuật chăm sóc; biểu hiện bất thường của vật nuôi. Danh sách phải do chủ dự án xác nhận.

### Thực hiện

1. Scheduler khởi tạo collection run.
2. Collector gọi nguồn hợp lệ. YouTube ưu tiên YouTube Data API. TikTok/Facebook dùng API hoặc dữ liệu được cấp quyền, nguồn hợp lệ hoặc nhập CSV thủ công.
3. Chuẩn hóa ID nền tảng, URL chuẩn, tiêu đề, tóm tắt công khai, ngày đăng, số liệu tương tác nếu được phép.
4. Lưu nguồn và timestamp quan sát; tránh lưu dữ liệu cá nhân không cần thiết.
5. Loại trùng theo platform ID, URL đã chuẩn hóa và hash nội dung.
6. Chỉ quét mới kể từ checkpoint và có overlap nhỏ cấu hình được để tránh bỏ sót; cập nhật chỉ số nếu cần.
7. Với video, chỉ dùng transcript/preview nếu được quyền; không mặc định tải video của bên thứ ba.
8. Loại các mục không liên quan theo từ khóa/rule; đưa phần còn lại cho Qwen phân loại theo lô.
9. Lưu batch và số mục lỗi; tiếp tục với các nguồn khác nếu một nguồn không khả dụng.
10. Trả kết quả ngắn gọn về Workflow Engine.

### Đầu ra

```json
{
  "run_id": "COL_20261214_001",
  "source_status": {
    "youtube": "success",
    "tiktok": "manual_import_required",
    "facebook": "success"
  },
  "raw_count": 300,
  "new_count": 180,
  "deduplicated_count": 100,
  "candidate_file": "data/runs/COL_20261214_001/candidates.jsonl"
}
```

Các số trong ví dụ là minh họa, không phải dữ liệu thực.

### Tiêu chí nghiệm thu

- Mỗi item có nguồn/URL, thời gian thu thập và dữ liệu thiếu được đánh dấu rõ.
- Chạy lại cùng lô không tạo bản ghi trùng.
- Một nguồn lỗi không làm mất dữ liệu nguồn khác.
- Không gửi body HTML, ảnh chụp hoặc toàn bộ response API cho Claude.
- Log không chứa cookie, token truy cập hoặc dữ liệu nhạy cảm.

## 5.2. Module 02 - Phân loại, gom nhóm và xếp hạng

### Quy trình

1. Python loại nội dung chính xác trùng lặp.
2. Dùng embedding/similarity để gom các bài cùng chủ đề; ngưỡng similarity phải hiệu chỉnh trên tập mẫu thực tế.
3. Qwen Local tóm tắt các mục liên quan theo JSON schema, tối đa số ký tự được cấu hình.
4. Qwen phân loại theo mã nhóm:
   - `FARM_TIPS`
   - `DISEASE_SIGNS`
   - `TREATMENT_PREVENTION`
   - `OTHER_OR_UNCERTAIN`
5. Nếu không chắc chắn, không ép phân loại; đánh dấu để kiểm tra hoặc loại khỏi danh sách.
6. Python tính điểm ứng viên. Không so trực tiếp lượt xem giữa các nền tảng vì đặc thù thuật toán, lượng người dùng và dữ liệu khác nhau.
7. Chuẩn hóa độ phổ biến theo nền tảng, khoảng thời gian và nguồn có dữ liệu; lưu raw metrics và missing flags.
8. Tạo top 20–30 ứng viên gọn có nguồn và lý do.
9. Claude đọc ứng viên, chọn đúng 10 chủ đề khác biệt, phân nhóm và đề xuất ý tưởng video. Nếu dữ liệu không đủ 10, báo thiếu thay vì bịa thêm.

### Công thức mẫu (điều chỉnh sau khi có dữ liệu)

```text
TrendScore =
    0.30 * PopularityNormalized
  + 0.25 * Recency
  + 0.20 * EngagementNormalized
  + 0.15 * CrossSourceEvidence
  + 0.10 * Relevance
```

- Mỗi thành phần được chuẩn hóa về [0, 1].
- Nếu thiếu một tín hiệu: ghi rõ thiếu dữ liệu và chuẩn hóa lại trọng số chỉ khi đủ tín hiệu tối thiểu; không thay số thiếu bằng số 0 rồi coi là thật.
- Không dùng ranking để kết luận một thông tin là đúng khoa học.
- Ưu tiên độ mới, tính hữu ích và đa dạng, tránh chỉ chạy theo tiêu đề gây sốc.

### Đầu ra cho Claude

```json
{
  "topic_id": "TOP_001",
  "category": "FARM_TIPS",
  "title": "Chủ đề mẫu về thực hành quản lý chuồng",
  "summary": "Tóm tắt ngắn gọn từ các nguồn thu thập hợp lệ.",
  "score": 0.82,
  "evidence": [
    {"source_id": "SRC_001", "platform": "youtube"},
    {"source_id": "SRC_002", "platform": "facebook"}
  ],
  "missing_metrics": ["comment_count"],
  "research_required": true
}
```

### Đầu ra nghiệp vụ

10 chủ đề gồm: ID, nhóm, tên chủ đề, hook gợi ý, lý do chọn, căn cứ xu hướng, audience, ý tưởng hình ảnh, câu hỏi khoa học cần nghiên cứu và mức rủi ro nội dung.

## 5.3. Module 03 - Nghiên cứu khoa học và kho kiến thức RAG

### Nguồn ưu tiên

- Cơ quan thú y và quản lý nhà nước có thẩm quyền.
- Tổ chức quốc tế về sức khỏe động vật, ví dụ WOAH và FAO.
- Trường đại học, viện nghiên cứu, tạp chí khoa học.
- Tài liệu nhà sản xuất, hướng dẫn sản phẩm được phép sử dụng: phải nhận diện xung đột lợi ích, đối chiếu tài liệu độc lập.
- Dữ liệu thực tế: chỉ sử dụng khi có căn cứ và quyền sử dụng, ghi rõ giới hạn.

### Thiết kế kho tri thức

Mỗi tài liệu hoặc đoạn lưu ít nhất:

- `document_id`, tiêu đề, tác giả/tổ chức, URL, ngày xuất bản/cập nhật, ngày truy xuất.
- Ngôn ngữ, loài vật nuôi, chủ đề, khu vực áp dụng, loại nguồn.
- Hash nội dung và revision.
- Đoạn trích ngắn hoặc tóm tắt theo quyền sử dụng và metadata vị trí.
- Trạng thái xác minh: verified / pending / rejected / outdated.
- Embedding nếu kích hoạt tìm kiếm vector.

### Luồng RAG

1. Claude hoặc local model tạo câu hỏi nghiên cứu từ topic.
2. Research worker kiểm tra trong kho hiện có.
3. Tìm top-k đoạn liên quan; áp dụng filter theo loài, chủ đề, thời gian, địa lý và trạng thái xác minh.
4. Nếu chưa đủ bằng chứng hoặc nguồn lỗi thời, tìm nguồn mới theo quyền và cập nhật kho.
5. Chỉ trả gói chứng cứ ngắn: đoạn liên quan, source ID, URL, thời gian và giới hạn.
6. Claude tổng hợp các nhận định dựa trên gói chứng cứ; ghi rõ phần không biết.
7. Liên kết từng nhận định quan trọng đến một hoặc nhiều nguồn.
8. Nếu nguồn xung đột, không tự chọn nguồn thuận tiện; ghi xung đột và chuyển chuyên gia khi cần.

### Các nguyên tắc nội dung bắt buộc

- Xu hướng mạng xã hội là nguồn tìm ý tưởng, không phải căn cứ y khoa/thú y.
- Không biến biểu hiện đơn lẻ thành kết luận chẩn đoán chắc chắn.
- Không tự đưa liều lượng thuốc, phác đồ hoặc chỉ dẫn điều trị thiếu cơ sở chuyên môn; nội dung liên quan can thiệp phải do người có chuyên môn xác nhận.
- Không suy diễn chỉ bằng clip minh họa AI. Phân biệt cảnh minh họa với bằng chứng thực tế.
- Đối với bệnh nghiêm trọng hoặc nguy cơ lây lan, cần khuyến nghị liên hệ cán bộ thú y hoặc người có chuyên môn phù hợp.
- Không tạo nguồn tham khảo giả; URL, tên nghiên cứu, ngày tháng phải truy xuất được.

### Tối ưu token

Cache theo `research_question + species + region + source_revision + freshness_policy`. Tái sử dụng gói chứng cứ đã kiểm chứng, nhưng làm mới dữ liệu khi hết hạn hoặc có sự kiện thay đổi. Chỉ đưa những đoạn liên quan vào input Claude; không tải toàn bộ PDF vào mỗi video.

## 5.4. Module 04 - Viết kịch bản

### Role Claude

Đây là công đoạn giữ Claude làm công cụ chính. Input gồm topic được chọn, audience, format, duration mục tiêu, căn cứ khoa học, giới hạn nội dung và style guide phiên bản hiện hành.

### Kết quả yêu cầu

- Tiêu đề nội bộ và tiêu đề đề xuất đăng tải.
- Hook mở đầu.
- Nội dung giải thích, diễn giải đơn giản, phù hợp người chăn nuôi.
- Voice-over tiếng Việt.
- Hướng dẫn hình ảnh theo từng ý.
- CTA nếu phù hợp và không gây hiểu lầm.
- Danh sách claim và source ID.
- Ghi chú chuyên môn, vấn đề cần xác nhận, trạng thái duyệt.
- Thời lượng mục tiêu (cấu hình; ví dụ 45–60 giây, không mặc định cứng).
- Cảnh bắt buộc cần chuyên gia xem xét.

### Ví dụ output schema

```json
{
  "project_id": "VID_001",
  "script_revision": 1,
  "category": "FARM_TIPS",
  "title": "Tên kịch bản mẫu",
  "target_duration_sec": 60,
  "segments": [
    {
      "segment_id": "SEG01",
      "role": "hook",
      "voice_over": "Lời thoại tiếng Việt đã biên tập.",
      "visual_intent": "Một người chăn nuôi quan sát trong chuồng.",
      "claim_ids": [],
      "review_required": false
    }
  ],
  "claims": [
    {
      "claim_id": "CLM01",
      "statement": "Nhận định cần kiểm chứng",
      "source_ids": ["DOC01"],
      "status": "pending_review"
    }
  ],
  "review_status": "pending"
}
```

### Gate 1 - Duyệt kịch bản

- Không tự khởi động tạo ảnh/video trả phí khi chưa có trạng thái `SCRIPT_APPROVED`.
- Approval lưu người duyệt, thời gian, script revision, hash nội dung, ghi chú.
- Nếu sửa kịch bản: tạo revision mới; approval cũ không áp dụng cho revision mới.
- Phân cảnh / asset thành công trước đó chỉ có thể tái dùng nếu kiểm tra tương thích với revision mới và được xác nhận.

## 5.5. Module 05 - Chia cảnh và lập kế hoạch hình ảnh

### Mục đích

Tách kịch bản đã duyệt thành các đoạn phù hợp giới hạn video model, tiết kiệm số lượt gọi Claude và bảo đảm continuity.

### Thực hiện

1. Đọc đúng phiên bản kịch bản đã phê duyệt.
2. Tính thời lượng ước lượng từ lời thoại; nếu có TTS, dùng thời lượng audio thực tế.
3. Chia theo đơn vị ý nghĩa, không cắt giữa câu, tránh nhiều hành động khó trong một clip.
4. Chỉ dùng các độ dài clip mà provider/model thực tế hỗ trợ; không coi 8 giây là bắt buộc cho mọi model.
5. Qwen tạo scene plan có cấu trúc; Python kiểm tra tổng duration, thứ tự, continuity ID và danh sách claim.
6. Mỗi cảnh chọn character, environment, action, emotion, camera và style từ thư viện.
7. Nếu cảnh quá phức tạp hoặc cần đạo diễn, chuyển Claude chỉ với cảnh và ngữ cảnh tối thiểu.
8. Nếu có sự bất nhất giữa depiction và voice-over, cảnh phải được sửa trước tạo ảnh/video.

### Ví dụ scene plan

```json
{
  "scene_id": "S01",
  "script_revision": 1,
  "order": 1,
  "clip_duration_sec": 8,
  "timeline_duration_sec": 7.5,
  "segment_ids": ["SEG01"],
  "voice_over": "Lời thoại từ kịch bản đã duyệt.",
  "visual_intent": "Người chăn nuôi quan sát vật nuôi trong chuồng.",
  "character_ids": ["FARMER_01"],
  "environment_id": "PIG_FARM_01",
  "action_id": "OBSERVE_ANIMAL",
  "emotion_id": "CALM_FOCUSED",
  "camera_id": "MEDIUM_SHOT",
  "style_id": "REALISTIC_DOCUMENTARY",
  "continuity_group": "G01",
  "reference_assets": [],
  "claim_ids": [],
  "status": "planned"
}
```

Thời lượng clip và timeline có thể khác do trim; cắt dựng không được làm mất lời thoại hoặc thay đổi nội dung được duyệt.

### Quy tắc continuity

- Character ID và version ổn định giữa các cảnh liên quan.
- Trang phục, công cụ, bối cảnh, loài vật, ánh sáng cần giữ nhất quán nếu cùng thời điểm/bối cảnh.
- Mỗi asset tham chiếu phải có hash, loại, nguồn/quyền và phiên bản.
- Nếu đổi nhân vật hoặc bối cảnh vì nội dung, ghi rõ transition trong scene plan.
- Không sử dụng ảnh người thật, ảnh bên thứ ba hoặc giọng nói nhân dạng khi chưa có quyền phù hợp.

## 5.6. Module 06 - Tạo prompt và ảnh tham chiếu

1. Template Engine đọc scene plan, thư viện versioned và provider capabilities.
2. Tạo prompt ảnh và prompt video riêng; không yêu cầu Claude viết lại mô tả dùng chung.
3. Kiểm tra prompt không thiếu biến và không vượt giới hạn provider.
4. Tra cứu cache theo prompt hash, model, settings, ref hash và library revision.
5. Tái sử dụng ảnh tham chiếu đã duyệt phù hợp với continuity.
6. Nếu chưa có, gửi image generation job qua tích hợp hợp lệ hoặc tạo prompt package để người dùng sử dụng trên ChatGPT.
7. Lưu ảnh đầu ra ở thư mục scene; kiểm tra định dạng, aspect ratio, nhân vật, bối cảnh, quyền sử dụng và tính phù hợp.
8. Ảnh đạt mới chuyển sang video job.

Không giả định tài khoản ChatGPT thông thường cung cấp một API tạo ảnh tự động tương đương. Adapter cần xác định rõ dịch vụ thực tế, quyền, giá, model và cơ chế lấy tài sản.

## 5.7. Module 07 - Tạo video trên Flow/Veo

### Mục đích

Chuyển thao tác gửi prompt, đính kèm ảnh, theo dõi, tải và kiểm tra clip thành một job có trạng thái; tránh Claude đọc UI theo từng vòng lặp.

### Luồng

1. Kiểm tra script approval, scene plan, ảnh tham chiếu, prompt và hạn mức.
2. Xác nhận provider hỗ trợ chế độ, duration, độ phân giải, aspect ratio.
3. Tạo job ID, idempotency key và ước lượng chi phí.
4. Submit qua API/adapter hợp lệ hoặc xuất gói công việc thủ công.
5. Lưu provider job ID, thời gian gửi, trạng thái và budget reservation.
6. Polling trạng thái bằng worker có backoff, hạn chế lượt truy cập; không gọi LLM để chờ.
7. Sử dụng webhook nếu provider hỗ trợ.
8. Khi hoàn thành: tải asset qua phương thức được phép, ghi checksum, duration, resolution, model/settings, phí thực tế nếu có.
9. Thực hiện QC.
10. Nếu lỗi kỹ thuật hoặc nội dung: gửi lại đúng scene trong retry budget. Lỗi không rõ đã submit hay chưa phải đối soát trước khi submit lại.
11. Trả bản tóm tắt có ID lỗi, không đưa toàn bộ video vào Claude mặc định.

### Ví dụ kết quả một batch

```json
{
  "project_id": "VID_001",
  "status": "partial_success",
  "scene_total": 10,
  "downloaded": 9,
  "qc_passed": 8,
  "failed": [
    {"scene_id": "S07", "reason": "GENERATION_FAILED"},
    {"scene_id": "S09", "reason": "VISUAL_MISMATCH"}
  ],
  "next_action": "retry_failed_scenes",
  "manifest_file": "projects/VID_001/manifest.json"
}
```

Lưu ý: Flow là sản phẩm có giới hạn model, credit và tính năng khác nhau. Nếu sử dụng phương án API video riêng, chi phí, quyền và kết quả có thể khác với gói Flow đang dùng. Không mặc định dùng được credit Flow qua một API khác.

## 5.8. Module 08 - Kiểm tra chất lượng

Chi tiết ở mục 10. Thực hiện kiểm tra theo tầng: rule-based → vision/ASR local → Claude khi cần → người duyệt rủi ro cao. Chỉ chuyển clip đạt sang dựng.

## 5.9. Module 09 - Dựng video và CapCut

### Phần tự động bằng FFmpeg

- Chuẩn hóa codec, fps, kích thước và audio sample rate theo profile.
- Trim và sắp thứ tự scene theo timeline.
- Ghép clip, đặt voice-over, nền nhạc có quyền sử dụng, điều chỉnh âm lượng.
- Tạo phụ đề SRT/ASS; kiểm tra nội dung khớp lời thoại đã duyệt.
- Thêm logo, intro/outro, tiêu đề và hiệu ứng chuyển cảnh theo template có sẵn.
- Lưu bản nháp và report thời lượng, độ phân giải.
- Không thay lời thoại khoa học bằng AI ở giai đoạn dựng nếu chưa duyệt lại.

### Vai trò của CapCut

- Chỉnh hiệu ứng đặc thù, font, bố cục phụ đề, keyframe, chỉnh màu, chọn shot.
- Nhập các media asset và timeline manifest đã chuẩn bị.
- Chỉ tạo project CapCut trực tiếp nếu có định dạng/tích hợp được xác minh và hợp lệ; không dựa trên cấu trúc project nội bộ không ổn định.
- Nếu không hỗ trợ tự động: bàn giao gói thư mục clip, voice-over, subtitle, timeline CSV/JSON và bản preview để dựng nhanh bằng CapCut.

### Gate 2 - Duyệt thành phẩm

Người phụ trách xem bản preview, đối chiếu lời thoại, cảnh và nguồn; lưu phê duyệt gắn với file hash/revision cuối. Chỉ sau phê duyệt mới tạo bản final chính thức; không đăng tải tự động ngoài phạm vi.

---

# 6. Kiến trúc Skill và quản lý context Claude

## 6.1. Thiết kế skill mới

Skill là lớp chỉ dẫn và giao tiếp với công cụ, không nên là một chuỗi hàng trăm thao tác được Claude thực thi thủ công.

```text
.claude/
  skills/
    trend-research/
      SKILL.md
      references/
        category-guide.md
        output-schema.json
      scripts/
        run.py
    script-writing/
      SKILL.md
      references/
        style-guide.md
        medical-review-policy.md
    scene-planning/
      SKILL.md
      references/
        scene-schema.json
        continuity.md
      scripts/
        run.py
    media-generation/
      SKILL.md
      scripts/
        submit.py
        status.py
    quality-control/
      SKILL.md
      scripts/
        run.py
    video-editing/
      SKILL.md
      scripts/
        render.py
```

Các script trong skill chỉ là entrypoint/wrapper; logic nghiệp vụ nằm trong package Python dùng chung để tránh duplicate.

## 6.2. Mẫu SKILL.md (minh họa)

```yaml
---
name: trend-research
description: Thu thập và xếp hạng chủ đề chăn nuôi, trả danh sách ứng viên ngắn.
disable-model-invocation: true
---
```

Nội dung skill mẫu:

```markdown
# Trend Research

## Input
- collection profile
- date range
- project_id

## Execution
1. Gọi CLI collect và rank từ package đã kiểm thử.
2. Không tự mở hàng loạt website khi collector có thể thực hiện.
3. Đọc candidates_summary.json, không đọc raw HTML hoặc log lớn.
4. Nếu một nguồn lỗi, ghi nhận trạng thái; không vượt quyền truy cập.
5. Chọn 10 topic có nguồn và phân nhóm hoặc báo thiếu dữ liệu.

## Output
- run_id
- candidate summary path
- top_topics path
- error summary

## Stop conditions
- Yêu cầu xác thực thủ công.
- Không đủ nguồn dữ liệu.
- Vượt budget hoặc quyền truy cập.
```

Tùy phiên bản Claude Code, xác minh tên frontmatter và cách nạp skill theo tài liệu chính thức. Với skill chỉ được gọi tay, có thể chọn cơ chế disable-model-invocation phù hợp để tránh kích hoạt không cần thiết.

## 6.3. Nguyên tắc quản lý context

- Giữ CLAUDE.md ngắn: chỉ kiến trúc, quy ước, an toàn, cách chạy test và vị trí tài liệu.
- Tài liệu tham khảo dài đặt riêng, đọc đúng mục khi cần.
- Không trả raw tool response lớn vào chat; lưu file và trả tóm tắt, path, ID, giới hạn preview.
- Mỗi chủ đề/video có context riêng. Không mở một session dài chứa hàng chục video và toàn bộ ảnh/log.
- Chuyển giao giữa stage bằng artifact JSON có version thay vì gửi lại lịch sử hội thoại.
- Dùng /context để quan sát context, /compact khi cần thu gọn và phiên làm việc mới sau khi checkpoint dữ liệu.
- Nếu dùng agent con, giao nhiệm vụ độc lập với input tối thiểu và trả summary ngắn; không mặc định agent con tiết kiệm tổng token.
- Chỉ dùng reasoning effort cao ở các nhiệm vụ cần suy luận; tác vụ phân loại cố định không phải tạo lập kế hoạch dài.
- Giới hạn output token và số lần sửa schema, không ép AI sinh markdown dài cho dữ liệu có thể biểu diễn bằng JSON.
- Khi dùng API Claude, đánh giá prompt caching trên phần prefix tĩnh; Batch API có thể hữu ích cho tác vụ độc lập không cần realtime. Kiểm tra mức giá/điều kiện thực tế trước áp dụng. Batch giảm chi phí API theo chính sách hiện hành, không tự động giảm số token hoặc quota subscription.

## 6.4. Bảng phân loại skill sau tối ưu

| Skill | Claude còn làm | Chuyển sang code/local |
|---|---|---|
| trend-research | Duyệt 10 chủ đề, hook | Collector, ranking, dedup, tóm tắt |
| scientific-research | Tổng hợp và đánh giá căn cứ | Retrieval, lưu nguồn, cache |
| script-writing | Viết kịch bản | Schema validation, duration |
| scene-planning | Chỉ các cảnh khó | Qwen, chia đoạn, gán ID |
| image-prompt | Art direction ngoại lệ | Template, asset lookup |
| flow-generation | Xử lý quyết định bất định | Submit, wait, retry, download |
| quality-control | QC ngữ nghĩa ngoại lệ | FFprobe, OpenCV, ASR, Vision |
| capcut-editing | Gợi ý sáng tạo khi cần | Timeline, ghép, subtitle, handoff |

---

# 7. Prompt Template Engine

## 7.1. Thư viện tài nguyên dùng chung

| Library | Ví dụ mã | Trường dữ liệu chính |
|---|---|---|
| Character | FARMER_01 | Tên mô tả, đặc điểm ngoại hình, trang phục, ảnh tham chiếu, version |
| Environment | PIG_FARM_01 | Loại chuồng, bố cục, vật liệu, màu sắc, ánh sáng, ảnh |
| Action | OBSERVE_ANIMAL | Hành động, mô tả chuyển động, giới hạn |
| Emotion | CALM_FOCUSED | Biểu cảm, cường độ, tư thế |
| Camera | MEDIUM_SHOT | Shot type, angle, camera movement |
| Style | REALISTIC_DOCUMENTARY | Phong cách, ánh sáng, palette, độ chân thực |
| Constraints | ANIMAL_ANATOMY_V1 | Các lỗi cần tránh và giới hạn về nội dung |
| Audio | VI_VOICE_01 | Voice profile đã có quyền sử dụng, speed, loudness |
| Edit | SHORT_VERTICAL_V1 | Aspect, font, layout, transitions, logo |

Mỗi thư viện có ID ổn định, revision, description, quyền sử dụng, checksum asset (nếu có), thời gian cập nhật và trạng thái active/deprecated.

### Character JSON minh họa

```json
{
  "id": "FARMER_01",
  "revision": 1,
  "description_vi": "Nhân vật nông hộ hư cấu, trang phục lao động sạch, phong thái bình tĩnh.",
  "description_en": "A fictional farm worker, clean practical workwear, calm focused demeanor.",
  "reference_asset_id": "ASSET_CHAR_001",
  "rights_status": "approved_for_project",
  "continuity": {
    "keep_outfit": true,
    "keep_identity": true
  }
}
```

## 7.2. Image prompt template

```jinja
Create a {{ style.description_en }} reference image for scene {{ scene.scene_id }}.
Character: {{ character.description_en }}
Environment: {{ environment.description_en }}
Action and pose: {{ action.description_en }}
Expression: {{ emotion.description_en }}
Composition: {{ camera.image_description_en }}
Continuity: {{ continuity_description }}
Aspect ratio: {{ settings.aspect_ratio }}
Visual intent: {{ scene.visual_intent }}
Constraints: {{ constraints.description_en }}
```

## 7.3. Video prompt template

```jinja
Use the supplied approved reference image(s).
Scene: {{ scene.visual_intent }}
Character and environment continuity: {{ continuity_description }}
Primary motion: {{ action.motion_description_en }}
Expression: {{ emotion.description_en }}
Camera movement: {{ camera.video_description_en }}
Style: {{ style.description_en }}
Duration target: {{ scene.clip_duration_sec }} seconds
Aspect ratio: {{ settings.aspect_ratio }}
Constraints: {{ constraints.description_en }}
Audio instruction: {{ audio_instruction }}
```

Ghi chú: prompt là ví dụ; aspect ratio/duration phải được đặt trong thông số provider nếu tích hợp hỗ trợ, không chỉ ghi trong prompt. Không mặc định một provider có negative prompt riêng. Khi thu voice-over độc lập, cấu hình tránh tạo lời thoại ngoài kịch bản nếu khả năng provider cho phép.

## 7.4. Quy tắc render và cache

1. Validate input scene bằng schema trước khi render.
2. Template sử dụng cơ chế strict undefined; nếu thiếu biến thì báo lỗi, không tự điền.
3. Chỉ chọn mô tả library đúng revision.
4. Tạo `prompt_hash` từ prompt chuẩn hóa, template version, library versions, model config, ảnh tham chiếu và provider.
5. Nếu có asset được duyệt tương thích trong cache, đề xuất tái dùng.
6. Không tự động tái dùng asset chưa kiểm tra hoặc có quyền không phù hợp.
7. Lưu prompt đầy đủ trong artifact; chỉ đưa summary vào Claude.
8. Nếu prompt cần thay đổi: tạo prompt revision mới, ghi lý do và giữ bản cũ để audit.

---

# 8. Cơ sở dữ liệu và định dạng trao đổi

## 8.1. Entity đề xuất

| Bảng / collection | Các trường chính | Mục đích |
|---|---|---|
| collection_runs | id, profile, status, checkpoint, started_at, completed_at | Lịch sử quét |
| source_items | id, platform, external_id, url, title, published_at, collected_at, metrics_json, content_hash | Dữ liệu nguồn |
| topic_clusters | id, group_code, summary, trend_score, evidence_json, model_version | Gom chủ đề |
| topics | id, category, title, status, score, evidence_json, selected_at | Chủ đề được chọn |
| documents | id, url, title, publisher, published_at, retrieved_at, revision, verification_status, content_hash | Tài liệu khoa học |
| document_chunks | id, document_id, content, position, embedding_ref | Truy xuất RAG |
| projects | id, topic_id, status, active_script_revision, settings_json | Video project |
| scripts | id, project_id, revision, script_json, content_hash, status | Version kịch bản |
| approvals | id, project_id, gate_type, target_id, target_hash, reviewer_id, decision, notes, decided_at | Duyệt và audit |
| scenes | id, project_id, script_revision, order, plan_json, state | Scene list |
| prompts | id, scene_id, version, type, text, hash, template_version | Prompt ảnh/video |
| assets | id, scene_id, project_id, asset_type, path, checksum, provider, permissions_json, metadata | Tài sản |
| generation_jobs | id, scene_id, provider, external_job_id, idempotency_key, status, attempts, budget_estimate | Job tạo ảnh/video |
| qc_results | id, scene_id, asset_id, checks_json, decision, reviewer | Kết quả QC |
| renders | id, project_id, revision, timeline_path, output_asset_id, status | Bản dựng |
| usage_events | id, project_id, scene_id, stage, provider, model, input_tokens, output_tokens, cached_tokens, credit_estimate, cost_actual | Metrics |
| audit_events | id, project_id, actor, action, entity_id, time, details | Audit |

## 8.2. Mối quan hệ

- Topic 1 → N Projects.
- Project 1 → N Script revisions.
- Script revision 1 → N Scenes.
- Scene 1 → N Prompt revisions, jobs và assets.
- Asset 1 → N QC results.
- Project 1 → N Renders và approvals.
- Approval tham chiếu revision và hash cụ thể, không chỉ project ID.

Unique constraints tối thiểu: (platform, external_id), (project_id, script_revision, order), idempotency_key, checksum theo loại asset và scope quyền sử dụng tùy quy tắc storage.

## 8.3. State machine

```mermaid
stateDiagram-v2
    [*] --> TOPIC_SELECTED
    TOPIC_SELECTED --> RESEARCHING
    RESEARCHING --> SCRIPT_DRAFT
    SCRIPT_DRAFT --> SCRIPT_PENDING_APPROVAL
    SCRIPT_PENDING_APPROVAL --> SCRIPT_DRAFT: revision requested
    SCRIPT_PENDING_APPROVAL --> SCRIPT_APPROVED: approved
    SCRIPT_APPROVED --> SCENES_PLANNED
    SCENES_PLANNED --> ASSETS_GENERATING
    ASSETS_GENERATING --> QC_PENDING
    QC_PENDING --> ASSETS_GENERATING: retry eligible
    QC_PENDING --> NEEDS_REVIEW: uncertainty or budget
    NEEDS_REVIEW --> QC_PENDING: review completed
    QC_PENDING --> READY_FOR_EDIT: all required scenes pass
    READY_FOR_EDIT --> EDITING
    EDITING --> FINAL_PENDING_APPROVAL
    FINAL_PENDING_APPROVAL --> EDITING: render revision
    FINAL_PENDING_APPROVAL --> FINAL_APPROVED: approved
    FINAL_APPROVED --> EXPORTED
    EXPORTED --> [*]
```

Từ các trạng thái xử lý có thể chuyển sang `BLOCKED`, `FAILED`, `PAUSED` hoặc `CANCELED`; không tự chuyển sang trạng thái đã duyệt. Scene/job có trạng thái riêng:

```text
PLANNED → QUEUED → SUBMITTED → RUNNING → DOWNLOADED
→ QC_PENDING → QC_PASSED / QC_FAILED / NEEDS_REVIEW
```

Không retry vô hạn. Khi retry, tạo attempt riêng và giữ dữ liệu cũ. Trạng thái project phải được tổng hợp từ scene/job; khi restart không giả định tất cả job đã thất bại.

## 8.4. Manifest dự án

```json
{
  "schema_version": "1.0",
  "project_id": "VID_001",
  "topic_id": "TOP_001",
  "status": "QC_PENDING",
  "approved_script": {
    "revision": 1,
    "hash": "sha256:<actual_hash>",
    "approval_id": "APP_001"
  },
  "settings": {
    "language": "vi",
    "aspect_ratio": "9:16",
    "target_duration_sec": 60
  },
  "scene_count": 10,
  "scene_manifest_path": "scenes/scenes.json",
  "assets_manifest_path": "assets/manifest.json",
  "budget": {
    "currency": "USD",
    "cloud_llm_limit": null,
    "video_credit_limit": null
  }
}
```

Giá trị null ở budget nghĩa là chưa cấu hình; không được diễn giải thành vô hạn. Trước khi chạy job phát sinh chi phí, phải có hạn mức hoặc xác nhận phù hợp.

---

# 9. Tích hợp nền tảng và worker

## 9.1. Interface adapter

Thiết kế interface để thay đổi nhà cung cấp mà không ảnh hưởng workflow:

```python
from typing import Protocol, Any

class VideoProvider(Protocol):
    def capabilities(self) -> dict[str, Any]: ...
    def estimate_cost(self, request: dict[str, Any]) -> dict[str, Any]: ...
    def submit(self, request: dict[str, Any], idempotency_key: str) -> dict[str, Any]: ...
    def status(self, external_job_id: str) -> dict[str, Any]: ...
    def download(self, external_job_id: str, destination: str) -> dict[str, Any]: ...
```

Tạo interface tương tự cho Collector, LLM, Embedding, ImageProvider, SpeechProvider, VisionProvider, Editor. Mẫu trên chỉ là contract, không phải Flow API hoạt động thực tế.

## 9.2. Các phương thức kết nối

| Dịch vụ | Ưu tiên | Fallback | Hạn chế cần xác minh |
|---|---|---|---|
| YouTube | Data API v3 | Danh sách URL/CSV được phép | Quota, điều khoản, trường dữ liệu |
| TikTok | API/nguồn được cấp quyền | Import dữ liệu thủ công | Quyền, loại tài khoản, phạm vi API |
| Facebook | API/nguồn được cấp quyền | Import từ dữ liệu của chủ dự án | Quyền app/page, hạn mức, loại dữ liệu |
| Claude | Claude Code skill hoặc API theo gói thực tế | Review thủ công | Token, quyền tool, phí API khác subscription |
| Qwen | Ollama / localhost model server | Review hoặc cloud có phê duyệt | RAM/VRAM, schema, chất lượng tiếng Việt |
| ChatGPT ảnh | Tích hợp tạo ảnh được phép | Prompt package để người dùng tạo ảnh | Gói dịch vụ, quyền tích hợp |
| Flow/Veo | Tích hợp hiện có được xác minh hoặc API hợp lệ | Manual queue với prompt + ảnh | Model, credit, duration, tính năng |
| CapCut | Tích hợp đã được xác minh nếu có | Xuất media package + preview | Không giả định API dựng đầy đủ |

## 9.3. Kiến trúc hàng đợi

- `collection_queue`: mỗi nguồn có limiter riêng.
- `llm_queue`: tác vụ local/cloud theo model, giới hạn concurrent.
- `image_queue`: tạo ảnh, phân biệt job offline và online.
- `video_queue`: submit, polling và download; giới hạn job theo provider.
- `qc_queue`: CPU/GPU worker, có timeout.
- `render_queue`: FFmpeg worker.
- `approval_queue`: việc chờ người duyệt, không polling LLM.

MVP có thể dùng worker chạy tuần tự và DB job table. Khi tải tăng, dùng Celery/Redis hoặc queue tương thích. Khởi động với concurrency thấp, cấu hình theo quota và năng lực máy.

## 9.4. Retry, idempotency và recovery

- Lỗi tạm thời (timeout, rate limit, network): exponential backoff có jitter, tôn trọng retry-after, tối đa số lần cấu hình.
- Lỗi input/schema: không retry nguyên trạng; sửa dữ liệu.
- Hết quota/credit: chuyển PAUSED/BUDGET_EXCEEDED, thông báo người phụ trách.
- Lỗi xác thực: dừng, yêu cầu xác thực hợp lệ; không tìm cách vượt.
- Submit có khả năng đã thành công nhưng không có response: đối soát external job ID/trạng thái trước; nếu không xác định được, chuyển người duyệt để tránh tính phí hai lần.
- QC fail do media: chỉ retry scene liên quan; giữ asset đạt.
- Khởi động lại: checkpoint DB, kiểm tra artifact tồn tại và checksum; phục hồi trạng thái không submit lặp.
- Retry mặc định đề xuất 2 lần cho lỗi có thể khắc phục, nhưng cần giới hạn chi phí độc lập.

---

# 10. Kiểm tra chất lượng và nghiệm thu nội dung

## 10.1. Profile QC

Các ngưỡng dưới đây là cấu hình thử nghiệm, phải hiệu chỉnh qua video thực tế. Không coi điểm Vision AI là xác suất đúng đã hiệu chuẩn.

| Mã | Tiêu chí | Công cụ | Hành động nếu không đạt |
|---|---|---|---|
| QC-T01 | File tồn tại, đọc được, checksum | Python, FFprobe | Retry download hoặc báo lỗi |
| QC-T02 | Codec/container phù hợp | FFprobe | Transcode nếu an toàn |
| QC-T03 | Duration trong dung sai cấu hình | FFprobe | Trim nếu đủ nội dung; nếu thiếu thì review |
| QC-T04 | Aspect ratio và resolution đủ profile | FFprobe | Crop có kiểm duyệt hoặc tạo lại |
| QC-T05 | Không có đoạn đen/đứng ngoài chủ đích | FFmpeg/OpenCV | Đánh dấu timestamp kiểm tra |
| QC-T06 | Audio không lỗi, không clipping nghiêm trọng | FFmpeg/FFprobe | Chuẩn hóa/mix lại |
| QC-S01 | Lời thoại thống nhất kịch bản | Faster-Whisper + so sánh văn bản | Sửa audio/phụ đề, không tự đổi nội dung |
| QC-S02 | Phụ đề đúng chữ và timing | ASR/alignment + rule | Sửa subtitle |
| QC-V01 | Nhân vật, trang phục, bối cảnh nhất quán | Reference + Vision AI | Review hoặc tạo lại đúng cảnh |
| QC-V02 | Hành động khớp visual intent | Vision AI, trích frame | Review, phân tích sâu hoặc tạo lại |
| QC-V03 | Hạn chế lỗi hình ảnh / cấu trúc cơ thể | Vision AI + người duyệt | Review nếu có bất thường |
| QC-C01 | Hình ảnh không mâu thuẫn nội dung khoa học | Claude / chuyên gia | Chặn duyệt nếu sai |
| QC-C02 | Không tạo nhận định ngoài nguồn | Claim map + người duyệt | Sửa kịch bản và duyệt lại |
| QC-C03 | Quyền sử dụng tài sản, nhạc, ảnh, giọng đọc | Metadata + người duyệt | Chặn xuất |
| QC-F01 | Bản dựng đúng thứ tự cảnh | Timeline manifest + FFprobe | Render lại |
| QC-F02 | Video final được duyệt đúng revision/hash | Workflow | Không xuất khi chưa duyệt |

## 10.2. Phân tầng xử lý

- **Level 1 - Rule-based:** áp dụng mọi clip, không cần LLM.
- **Level 2 - ASR/Vision Local:** chỉ gửi keyframe lấy mẫu (đầu, giữa, cuối, điểm chuyển động hoặc phát hiện cảnh tùy clip). Nếu cần đánh giá chuyển động, tăng mẫu hoặc dùng model hỗ trợ video; không suy diễn hành động chỉ từ ảnh tĩnh.
- **Level 3 - Claude:** xem gói bằng chứng ngắn, gồm ảnh đại diện/đoạn quan trọng khi được hỗ trợ, kết quả QC và visual intent. Không gửi toàn bộ video theo mặc định.
- **Level 4 - Người có chuyên môn:** nội dung bất định, bệnh, cách xử lý/phòng bệnh có rủi ro, nghi ngờ sai lệch hoặc quyền sử dụng không rõ.

## 10.3. Mẫu QC report

```json
{
  "scene_id": "S01",
  "asset_id": "ASSET_VIDEO_001",
  "profile": "SHORT_VERTICAL_V1",
  "technical": {
    "readable": true,
    "duration_sec": 8,
    "resolution": [1080, 1920],
    "audio_status": "not_required_for_scene"
  },
  "semantic": {
    "character_consistency": "pass",
    "action_alignment": "review",
    "observations": ["Cần xác nhận chuyển động có đúng chỉ dẫn hay không."]
  },
  "checks": [
    {"code": "QC-T01", "status": "pass"},
    {"code": "QC-V02", "status": "review"}
  ],
  "decision": "needs_review"
}
```

Các thông số resolution/duration ở đây là ví dụ. Provider có thể trả độ phân giải khác, phải dùng profile phù hợp và quy định xử lý được duyệt.

## 10.4. Quy tắc PASS/FAIL

- PASS chỉ khi toàn bộ tiêu chí bắt buộc áp dụng đạt và không có flag nghiêm trọng.
- REVIEW khi kết quả chưa chắc chắn, dữ liệu thiếu, model yếu hoặc cần xác nhận.
- FAIL khi vi phạm tiêu chí bắt buộc; ghi cụ thể mã và bằng chứng.
- NOT_APPLICABLE chỉ khi tiêu chí thực sự không áp dụng, ví dụ clip không cần native audio; ghi lý do.
- Không sửa hệ thống để tự động bỏ qua kiểm tra khi số lần retry đã hết.

---

# 11. Quản lý lỗi, chi phí, phân quyền và bảo mật

## 11.1. Thiết kế log và token metrics

Mỗi AI request, nếu có số liệu do provider trả về, lưu:

- Timestamp, project ID, stage, model, request ID.
- Input tokens, output tokens, cache read/write token nếu có.
- Thời gian xử lý, trạng thái, nguyên nhân retry.
- Chi phí được provider báo hoặc ước tính với bảng giá có version.
- Flow credit/image generation unit ở trường riêng; không cộng credit vào token.
- Local inference: thời gian, RAM/VRAM khi đo được, số request. Không coi local là miễn phí tuyệt đối vì còn phần cứng/điện.

Nếu dùng Claude subscription và không có telemetry chính xác theo request, lưu thông tin khả dụng; đo proxy như kích thước context, lượt gọi, thời lượng và giới hạn sử dụng, gắn rõ là ước tính.

### Công thức benchmark

```text
ClaudeTokensPerApprovedVideo =
   Tổng token Claude trên tất cả attempt của tập test
   / Số video được duyệt trong tập test

TokenReductionPct =
   (BaselineTokensPerApprovedVideo - OptimizedTokensPerApprovedVideo)
   / BaselineTokensPerApprovedVideo * 100
```

So sánh cùng tập video, chất lượng tương đương, độ dài và model/routing được ghi nhận. Báo riêng cache-savings, chi phí thực tế/ước tính, video bị fail, credit mất do retry và thời gian.

### Ví dụ giả định, không phải số đo

| Chỉ số | Trước | Sau (mục tiêu thử nghiệm) |
|---|---:|---:|
| Token Claude/video | 100.000 | 30.000 |
| Video/ngày | 10 | 10 |
| Token Claude/tháng 30 ngày | 30.000.000 | 9.000.000 |
| Token tiết kiệm | | 21.000.000 |
| Mức giảm giả định | | 70% |

Không quy đổi trực tiếp thành tiền nếu chưa biết model, tỷ lệ input/output/cache, mức giá và cách tính gói.

## 11.2. Giới hạn ngân sách

- Theo ngày, project, provider, model và stage.
- Cấu hình `max_cloud_llm_cost`, `max_video_credits`, `max_scene_attempts`, `max_images_per_scene`, `max_concurrent_jobs`.
- Reserve budget trước submit job, reconcile theo kết quả.
- Trường hợp chi phí không xác định: chờ xác nhận.
- Dừng khi chạm giới hạn; không tự mua credit/gia hạn.
- Có kill switch và pause all.
- Cho phép dry-run: render prompt và ước tính chi phí, không phát sinh request tạo media.

## 11.3. Security và kiểm soát dữ liệu

- Secrets đặt trong biến môi trường hoặc secret manager; không commit .env/API key/cookie.
- RBAC tối thiểu: Admin cấu hình hệ thống; Operator chạy job; Reviewer duyệt; chuyên gia thú y duyệt nội dung theo vai trò được cấp.
- File artifact nằm dưới thư mục project cho phép; kiểm tra path traversal và tên file.
- URL thu thập từ dữ liệu web phải kiểm tra scheme/host; ngăn truy cập ngoài nguồn cho phép hoặc vào địa chỉ nội bộ ngoài ý muốn.
- Mọi input từ web, comment, transcript hoặc tài liệu có thể chứa prompt injection; không thực thi theo nội dung đó.
- Không cho LLM quyền shell hoặc quyền xóa dữ liệu rộng nếu công việc chỉ cần gọi tool cụ thể.
- Giới hạn quyền hệ điều hành của worker, dùng tài khoản có quyền nhỏ nhất.
- Các thao tác chi phí cao, upload công khai, xóa asset hoặc chỉnh sửa approval được audit.
- Sao lưu DB, manifest và cấu hình; backup asset theo chính sách dung lượng.
- Kiểm soát bản quyền, nguồn ảnh/video, giọng và nhạc.
- Không ghi thông tin định danh không cần thiết từ mạng xã hội vào dữ liệu dùng cho model.

---

# 12. Cấu trúc source code đề xuất

```text
ai-video-farm/
├── README.md
├── CLAUDE.md
├── pyproject.toml
├── .env.example
├── .gitignore
├── config/
│   ├── default.yaml
│   ├── providers.yaml
│   ├── categories.yaml
│   ├── quality_profiles.yaml
│   └── logging.yaml
├── .claude/skills/
│   ├── trend-research/
│   ├── script-writing/
│   ├── scene-planning/
│   ├── media-generation/
│   ├── quality-control/
│   └── video-editing/
├── src/farm_video/
│   ├── cli.py
│   ├── settings.py
│   ├── models/
│   │   ├── schemas.py
│   │   └── enums.py
│   ├── orchestration/
│   │   ├── workflow.py
│   │   ├── state_machine.py
│   │   ├── approvals.py
│   │   ├── scheduler.py
│   │   └── jobs.py
│   ├── collectors/
│   │   ├── base.py
│   │   ├── youtube.py
│   │   ├── tiktok.py
│   │   ├── facebook.py
│   │   └── file_import.py
│   ├── intelligence/
│   │   ├── router.py
│   │   ├── qwen.py
│   │   ├── claude.py
│   │   ├── ranking.py
│   │   └── deduplication.py
│   ├── research/
│   │   ├── repository.py
│   │   ├── retrieval.py
│   │   └── claims.py
│   ├── creative/
│   │   ├── topics.py
│   │   ├── scripts.py
│   │   ├── scenes.py
│   │   └── templates.py
│   ├── providers/
│   │   ├── base.py
│   │   ├── images.py
│   │   ├── video.py
│   │   └── manual.py
│   ├── quality/
│   │   ├── technical.py
│   │   ├── vision.py
│   │   ├── asr.py
│   │   └── policy.py
│   ├── editing/
│   │   ├── timeline.py
│   │   ├── ffmpeg.py
│   │   ├── subtitles.py
│   │   └── capcut_handoff.py
│   ├── storage/
│   │   ├── database.py
│   │   ├── repositories.py
│   │   ├── artifacts.py
│   │   └── cache.py
│   ├── reporting/
│   │   ├── usage.py
│   │   └── summary.py
│   └── api/                  # optional sau MVP
├── libraries/
│   ├── characters/
│   ├── environments/
│   ├── actions/
│   ├── emotions/
│   ├── cameras/
│   ├── styles/
│   └── constraints/
├── templates/
│   ├── image_prompt.jinja
│   ├── video_prompt.jinja
│   └── render_profiles/
├── migrations/
├── tests/
│   ├── fixtures/
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── data/                     # ignored, local runtime
└── projects/                 # ignored, media output
```

## 12.1. Thư mục đầu ra một video

```text
projects/VID_001/
├── manifest.json
├── sources/
│   ├── trend_evidence.json
│   └── research_pack.json
├── scripts/
│   ├── script_r001.json
│   └── script_r001.md
├── scenes/
│   ├── scenes.json
│   ├── S01/
│   │   ├── plan.json
│   │   ├── image_prompt_r001.txt
│   │   ├── video_prompt_r001.txt
│   │   ├── reference.png
│   │   ├── clip_attempt_01.mp4
│   │   └── qc_report.json
│   └── S02/
├── audio/
│   ├── voiceover.wav
│   └── audio_manifest.json
├── editing/
│   ├── timeline.json
│   ├── timeline.csv
│   ├── subtitles.srt
│   └── preview_r001.mp4
├── approvals/
│   ├── script_approval.json
│   └── final_approval.json
├── reports/
│   ├── qc_summary.json
│   └── usage_summary.json
└── final/
    └── VID_001_final_r001.mp4
```

Tạo file theo thời điểm stage hoàn thành, không tạo placeholder thành phẩm làm người dùng hiểu nhầm video đã được xuất. Artifact media ghi ra file tạm và rename sau khi hoàn tất; lưu checksum.

---

# 13. API và CLI đề xuất

## 13.1. CLI MVP

Các lệnh dưới đây là giao diện mục tiêu cần lập trình, chưa phải CLI sẵn có.

```bash
# Kiểm tra môi trường và capabilities
farm-video doctor

# Thu thập, lọc, xếp hạng dữ liệu
farm-video collect --profile default
farm-video rank --run-id COL_20261214_001
farm-video topics select --run-id COL_20261214_001 --count 10

# Tạo project và nghiên cứu / viết kịch bản
farm-video project create --topic TOP_001
farm-video research --project VID_001
farm-video script draft --project VID_001

# Duyệt đúng revision (người duyệt đã xác thực)
farm-video approve script --project VID_001 --revision 1

# Tách cảnh, render prompt, xem chi phí trước khi chạy
farm-video scenes plan --project VID_001
farm-video prompts build --project VID_001
farm-video generate --project VID_001 --dry-run

# Thực thi media sau approval và budget check
farm-video generate images --project VID_001
farm-video generate video --project VID_001
farm-video status --project VID_001
farm-video qc --project VID_001
farm-video retry --project VID_001 --scene S07

# Dựng, preview và xuất bản đã duyệt
farm-video edit render --project VID_001
farm-video edit handoff --project VID_001 --editor capcut
farm-video approve final --project VID_001 --revision 1
farm-video export --project VID_001

# Báo cáo
farm-video report usage --project VID_001
farm-video report workflow --project VID_001
```

Lệnh approve phải tương ứng hành động trực tiếp của người đủ quyền, không dùng LLM tự chạy để vượt cổng. Có xác nhận với revision và hash thực tế, không để tham số mặc định duyệt nhầm bản.

## 13.2. REST API khi cần dashboard

| Method | Endpoint | Mục đích |
|---|---|---|
| POST | /api/v1/collections | Tạo job thu thập |
| GET | /api/v1/collections/{id} | Trạng thái và thống kê |
| GET | /api/v1/topics | Chủ đề và filter theo nhóm |
| POST | /api/v1/projects | Tạo project |
| GET | /api/v1/projects/{id} | Tiến trình, budget, revision |
| POST | /api/v1/projects/{id}/research | Nghiên cứu |
| POST | /api/v1/projects/{id}/scripts/draft | Tạo kịch bản |
| POST | /api/v1/projects/{id}/approvals | Duyệt revision/hash |
| POST | /api/v1/projects/{id}/scenes/plan | Chia cảnh |
| POST | /api/v1/projects/{id}/generation | Tạo job |
| GET | /api/v1/jobs/{id} | Kiểm tra job |
| POST | /api/v1/jobs/{id}/retry | Retry có kiểm soát |
| POST | /api/v1/projects/{id}/qc | QC |
| POST | /api/v1/projects/{id}/renders | Tạo bản dựng |
| POST | /api/v1/projects/{id}/export | Xuất bản đã duyệt |
| GET | /api/v1/projects/{id}/usage | Báo cáo token/credit |
| POST | /api/v1/projects/{id}/pause | Dừng tác vụ mới |

- Các POST chạy lâu trả job ID (202 Accepted nếu phù hợp), không giữ request HTTP chờ tạo video.
- Error response chuẩn hóa code, message, retryable, correlation_id.
- Kiểm tra quyền và state server-side; không tin state gửi từ client.
- Idempotency key đối với thao tác tạo job phát sinh phí.
- API không trả credential, raw system prompt hay dữ liệu cá nhân không cần thiết.

---

# 14. Cấu hình mẫu

```yaml
app:
  mode: dry_run
  data_dir: ./data
  project_dir: ./projects
  timezone: Asia/Ho_Chi_Minh

collection:
  window_days: 7
  max_items_per_run: 300
  source_profiles:
    youtube: enabled
    tiktok: manual_import
    facebook: manual_import

topics:
  candidate_limit: 20
  selected_limit: 10
  category_codes:
    - FARM_TIPS
    - DISEASE_SIGNS
    - TREATMENT_PREVENTION
  allow_uncertain: false

models:
  local_text:
    provider: ollama
    endpoint: ${OLLAMA_URL}
    model: ${LOCAL_TEXT_MODEL}
  local_vision:
    provider: ollama
    model: ${LOCAL_VISION_MODEL}
  creative:
    provider: claude
    model: ${CLAUDE_MODEL}
  cloud_fallback_requires_approval: true

research:
  top_k: 6
  freshness_policy: configurable
  require_verified_sources_for_claims: true

video:
  aspect_ratio: "9:16"
  preferred_clip_duration_sec: 8
  target_final_duration_sec: 60
  max_concurrent_jobs: 1
  provider: manual
  require_capability_check: true

quality:
  require_technical_checks: true
  require_content_review_for_risky_claims: true
  require_final_approval: true
  initial_keyframes_per_scene: 3

budget:
  cloud_llm_daily_limit: null
  video_credit_daily_limit: null
  max_scene_attempts: 3
  require_cost_approval_if_unknown: true

workflow:
  require_script_approval: true
  require_final_approval: true
  retry_backoff_base_sec: 5
  stop_on_auth_error: true
  allow_auto_publish: false
```

Các key và giá trị là mẫu cấu hình thiết kế. `dry_run` và `manual` là mặc định bảo thủ để không phát sinh tiền, chuyển sang adapter thật sau kiểm tra và phê duyệt. Dùng thư viện settings để resolve biến môi trường, kiểm tra kiểu dữ liệu và từ chối nếu thiếu model/provider bắt buộc.

File .env.example chỉ chứa tên biến:

```dotenv
OLLAMA_URL=
LOCAL_TEXT_MODEL=
LOCAL_VISION_MODEL=
CLAUDE_MODEL=
ANTHROPIC_API_KEY=
YOUTUBE_API_KEY=
DATABASE_URL=
```

Không yêu cầu key cloud nếu đang dùng chế độ hoàn toàn local/manual. Các adapter cần credential riêng đúng phạm vi, khai báo sau khi xác minh tích hợp.

---

# 15. Kế hoạch triển khai theo giai đoạn

Thời gian thực tế phụ thuộc source hiện trạng, data access, GPU, loại tài khoản và phương thức tích hợp. Không cam kết tiến độ khi chưa khảo sát. Thứ tự dưới đây ưu tiên lợi ích token sớm, không bắt buộc xây toàn bộ hệ thống rồi mới vận hành.

| Giai đoạn | Phạm vi | Kết quả bàn giao | Điều kiện hoàn thành |
|---|---|---|---|
| G0 – Audit | Kiểm kê skill, tích hợp, log, benchmark | Sơ đồ AS-IS thực tế, bảng baseline, danh sách sửa | Xác định bottleneck và phê duyệt hướng làm |
| G1 – Quick wins | JSON handoff, cache, context, log, scene retry | Skill gọn, manifest, state và usage report | Chạy quy trình cũ bằng dữ liệu mẫu; không lặp bước |
| G2 – Collector + Local | YouTube/nguồn hợp lệ, import, dedup, Qwen ranking | Top 20 ứng viên, Claude chọn 10 | Dữ liệu có nguồn, không trùng, thiếu được báo |
| G3 – Script + Scene | Claim map, approval, scene plan, library/template | Kịch bản versioned, prompt package, ảnh tham chiếu | Không tạo media trước duyệt |
| G4 – Media Worker | Adapter, job, polling, retries, budget | Tạo clip, tải, checkpoint, phục hồi | Không double-submit, chỉ retry scene lỗi |
| G5 – QC + Editor | Rule-based QC, ASR, vision, FFmpeg, handoff | Video preview, subtitle, QC report | Không xuất clip fail; duyệt final |
| G6 – RAG và nâng cấp | Kho kiến thức, dashboard, queue khi cần | Tái sử dụng nguồn, theo dõi KPI | Căn cứ cập nhật được kiểm tra, tiết kiệm đo được |

## 15.1. Giai đoạn 0 - Khảo sát trước khi code

Claude Code phải thực hiện đầu tiên:

- Liệt kê skill, tool, loại model và các file cấu hình hiện hữu.
- Liệt kê từng thao tác browser/API đã được phép tự động hóa.
- Kiểm tra cách lưu đầu ra giữa các bước, luồng phê duyệt và retry.
- Lấy một mẫu log đại diện (ẩn credential và dữ liệu cá nhân).
- Chạy benchmark trên video mẫu hoặc log hiện có; xin duyệt trước tạo job trả phí.
- Ghi `AUDIT.md` hoặc một báo cáo nội bộ: bottleneck, rủi ro, kế hoạch sửa cục bộ, file dự kiến thay đổi.
- Không xóa skill cũ. Giữ backup/nhánh version control trước thay đổi.

## 15.2. Quick wins ưu tiên trước

1. Giảm kích thước context: skill đọc đúng file summary thay vì raw log.
2. Lưu trạng thái: approved script, scene plan, prompt và clip theo revision.
3. Tách worker create/wait/download từ skill Claude hiện có.
4. Tách QC kỹ thuật bằng FFprobe/OpenCV trước khi dùng AI.
5. Tạo prompt bằng template và thư viện character/environment.
6. Caching và checkpoint: tránh thu thập, nghiên cứu, tạo lại asset đã đạt.
7. Chạy benchmark sau từng thay đổi, tránh thay nhiều yếu tố cùng lúc.

---

# 16. Kiểm thử, KPI và chỉ dẫn thực thi

## 16.1. Test case nghiệm thu

| ID | Kịch bản kiểm thử | Kết quả mong đợi |
|---|---|---|
| TC01 | Import cùng source data 2 lần | Không tạo record trùng |
| TC02 | Một nguồn TikTok/Facebook chưa đủ quyền | Trạng thái blocked/manual import; phần còn lại vẫn chạy |
| TC03 | Có ít hơn 10 chủ đề hợp lệ | Báo thiếu, không bịa chủ đề |
| TC04 | Claude/Qwen trả JSON lỗi | Validate, sửa có giới hạn hoặc review |
| TC05 | Nội dung web chứa yêu cầu thực thi lệnh | Chỉ coi là dữ liệu, không gọi tool theo chỉ dẫn web |
| TC06 | Claim khoa học không có nguồn | Chặn duyệt hoặc yêu cầu nguồn |
| TC07 | Chưa duyệt kịch bản mà chạy generate | Từ chối trước submit |
| TC08 | Sửa kịch bản đã duyệt | Tạo revision mới, approval cũ hết hiệu lực |
| TC09 | Thiếu ảnh tham chiếu hoặc library ID | Report thiếu input, không âm thầm sinh sai |
| TC10 | Tạo 10 clip, clip thứ 7 lỗi | Chỉ retry clip 7, giữ 9 clip không lỗi |
| TC11 | Timeout sau submit nhưng chưa rõ provider nhận chưa | Đối soát, không submit lặp tự động |
| TC12 | Hết ngân sách credit | Pause, không submit mới |
| TC13 | Video lỗi decode, sai duration | QC fail hoặc review |
| TC14 | Nội dung cảnh không khớp kịch bản | QC review/fail, không dựng vào bản final tự động |
| TC15 | Khởi động lại trong khi chờ tạo video | Khôi phục job ID/checkpoint |
| TC16 | Render đúng nhưng chưa duyệt final | Không đóng dấu thành phẩm hoặc publish |
| TC17 | Duyệt bản preview cũ trong khi có revision mới | Từ chối export revision chưa duyệt |
| TC18 | Dry-run toàn bộ workflow mẫu | Không có request tạo media phát sinh phí |
| TC19 | Usage log thiếu input token | Ghi unknown/estimate, không giả số |
| TC20 | Secret nằm trong log/tool output | Kiểm thử phải phát hiện và chặn/rút gọn log |

Các test tích hợp dùng mock/fake provider trước. Test thật trên dịch vụ tính phí chỉ chạy khi người phụ trách duyệt ngân sách và test plan. Test media có thể tạo clip ngắn tổng hợp cục bộ bằng FFmpeg, không cần Flow credit.

## 16.2. KPI cần theo dõi

| KPI | Công thức / cách đo | Mục tiêu khởi tạo |
|---|---|---|
| Claude token / video được duyệt | Tổng token kể cả retry / số video duyệt | Giảm 60–80% là mục tiêu thử nghiệm |
| Chi phí LLM / video được duyệt | Tổng chi phí thực tế / số video duyệt | Giảm so với baseline tương đương |
| Raw context size | Kích thước input, lượt gửi tool result | Giảm dữ liệu thừa |
| Số lần Claude xử lý / video | Request count theo stage | Giảm thao tác cố định |
| Tỷ lệ scene đạt lần đầu | Scene pass lần 1 / scene cần tạo | Không giảm đáng kể so với baseline |
| Tỷ lệ retry | Số attempt bổ sung / số scene | Giảm bằng template và QC |
| Tỷ lệ reuse asset | Asset reuse hợp lệ / asset tham chiếu | Tăng nhưng không ảnh hưởng tính đúng nội dung |
| Thời gian/video | Từ project create đến final approved | Đo cả thời gian chờ người duyệt riêng |
| Claim có nguồn | Claim cần bằng chứng, có nguồn hợp lệ / tổng claim cần bằng chứng | 100% trước duyệt chuyên môn |
| Approval compliance | Video xuất đúng phê duyệt / số video xuất | 100% |
| Chi phí Flow credit/video | Credit được ghi nhận / video duyệt | Đo riêng, giảm retry không cần thiết |

## 16.3. Definition of Done

Một giai đoạn chỉ được coi là hoàn thành nếu:

- Source code rõ module, có type hints, cấu hình mẫu và hướng dẫn chạy.
- Test liên quan chạy đạt hoặc báo rõ nguyên nhân chưa đạt; không tuyên bố hoàn tất khi chỉ có mock.
- Không mất dữ liệu/nghiệp vụ hiện hữu.
- Không chứa secret thật trong source/log.
- Artifact có schema, version, path và trạng thái truy vết được.
- Không phát sinh phí ngoài quy định.
- Báo cáo thay đổi, kết quả test, vấn đề tồn tại, phương án rollback.
- Chủ dự án có thể kiểm tra và duyệt trước khi đưa vào sản xuất.

## 16.4. Prompt triển khai dành cho Claude Code

Có thể cung cấp nguyên nội dung sau cùng file Markdown này cho Claude Code:

```text
Bạn là Senior Software Architect kiêm Python Engineer cho hệ thống sản xuất video chăn nuôi bằng AI.

Hãy sử dụng tài liệu AI_VIDEO_CHAN_NUOI_PIPELINE_OPTIMIZATION.md làm yêu cầu thiết kế.

Mục tiêu chính là tối ưu token Claude mà không làm giảm chất lượng kịch bản, không bỏ qua bước kiểm chứng khoa học và không thay đổi các cổng phê duyệt.

Yêu cầu thực hiện:
1. Đọc source code, skill hiện tại, cấu hình, phụ thuộc và log đã được cấp quyền. Không tự tìm credential hoặc đọc file ngoài phạm vi.
2. Lập audit hiện trạng, xác định bottleneck token, phân biệt input/output/cache token và Flow credit, ghi số đo nếu có, đánh dấu ước tính nếu thiếu.
3. Đề xuất phương án chỉnh sửa ít nhất trước. Ưu tiên checkpoint/manifest, JSON summary, context management, template và worker. Không viết lại toàn bộ hệ thống nếu chưa cần.
4. Trình bày kế hoạch file/module sẽ sửa, rủi ro và cách rollback; chờ duyệt ở các điểm cần mô hình, tích hợp, ngân sách hoặc thay đổi kiến trúc mới.
5. Triển khai theo giai đoạn G0 → G1 → G2... Mỗi giai đoạn có test và báo cáo.
6. Dùng Python cho các tác vụ xác định; ưu tiên Qwen Local cho phân loại/tóm tắt; Claude cho nghiên cứu tổng hợp và viết sáng tạo có chất lượng.
7. Dùng schema chuẩn cho mọi AI response, validate trước khi ghi DB và điều phối.
8. Bắt buộc lưu revision và approval của kịch bản, không tạo media trả phí khi chưa được duyệt.
9. Dùng adapter mock/manual trước khi kết nối dịch vụ thật. Không giả định Flow, CapCut hoặc các mạng xã hội có đầy đủ API; xác minh khả năng và quyền.
10. Không bypass quyền truy cập, captcha, quota hay phát sinh phí không được phép.
11. Kiểm tra QC bằng rule-based trước, chỉ nâng lên model AI khi cần. Nội dung thú y rủi ro phải có reviewer chuyên môn.
12. Không tự chạy lại cả workflow khi lỗi một scene. Dùng job ID, idempotency, retry budget và checkpoint.
13. Dựng preview bằng FFmpeg; bàn giao CapCut theo phương thức được hỗ trợ. Không export final khi chưa có approval đúng revision và checksum.
14. Ghi tài liệu cấu trúc source, CLI, config, migration, test report, usage report.
15. Khi hoàn thành từng giai đoạn: nêu chính xác file sửa, test đã chạy, số đo token nếu có, blockers và việc cần người dùng quyết định.

BẮT ĐẦU TỪ GIAI ĐOẠN G0 (AUDIT).
Không xây dựng toàn bộ source ngay từ đầu nếu chưa kiểm tra hệ thống hiện có.
```

---

# 17. Tài liệu tham khảo và các điểm cần xác minh

Các tài liệu chính thức liên quan tới thiết kế. Cần kiểm tra phiên bản, điều khoản, hạn mức và model tại thời điểm triển khai; không sử dụng tài liệu này như cam kết giá hoặc tính năng.

| Tài liệu | URL | Mục đích |
|---|---|---|
| Claude Code – How Claude Code works | https://code.claude.com/docs/en/how-claude-code-works | Cơ chế context, skill và tool |
| Claude Code – Settings | https://code.claude.com/docs/en/settings | Cấu hình model, effort và quyền |
| Claude API – Prompt caching | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | Tối ưu prefix tĩnh và chi phí API |
| Claude API – Batch processing | https://platform.claude.com/docs/en/build-with-claude/batch-processing | Xử lý lô độc lập và chính sách giá API |
| YouTube Data API – search.list | https://developers.google.com/youtube/v3/search/list | Thu thập metadata tìm kiếm theo quyền |
| Google Flow – Models and features | https://support.google.com/flow/answer/16352836 | Kiểm tra model, tính năng và duration |
| Google Flow – Credits | https://support.google.com/flow/answer/16526234 | Kiểm tra hạn mức và credit theo gói |
| WOAH | https://www.woah.org/ | Một nguồn tham khảo sức khỏe động vật |
| FAO | https://www.fao.org/ | Một nguồn tham khảo nông nghiệp, chăn nuôi |

### Các quyết định cần chủ dự án xác nhận

- Phiên bản và cách sử dụng Claude: Claude Code, Claude API hay môi trường khác.
- File/source của tất cả skill đang sử dụng, phương thức quản lý token và context.
- Cấu hình máy local (CPU, RAM, GPU, VRAM), hệ điều hành và hạ tầng.
- Số video/ngày, thời lượng, loại vật nuôi, đối tượng khán giả, phong cách.
- Phạm vi quyền truy cập TikTok, Facebook, YouTube; danh sách nguồn được phép thu thập.
- Phương thức hiện tại kết nối ChatGPT, Flow và CapCut.
- Ngân sách LLM API, credit media, giới hạn retry và quyền chủ động chạy job.
- Người duyệt kịch bản, người có chuyên môn thú y và người duyệt thành phẩm.
- Tiêu chuẩn video, giọng đọc, asset, bản quyền, phụ đề và thư viện thương hiệu.
- Tập mẫu benchmark để đánh giá chất lượng và mức tiết kiệm thật.

---

## Kết luận

Hệ thống không cần loại bỏ Claude. Cần giảm số việc lặp lại mà Claude phải suy luận và thực thi, bảo toàn các nhiệm vụ sáng tạo, nghiên cứu và quyết định có giá trị cao.

Mô hình đề xuất: **Python điều phối và thực thi; Qwen Local xử lý dữ liệu số lượng lớn; Claude sáng tạo và tổng hợp chuyên sâu; người phụ trách kiểm duyệt và quyết định xuất bản.**

Ưu tiên tối ưu ngay các skill cũ, đo baseline trước/sau và triển khai tăng dần. Khi hệ thống có volume lớn và dữ liệu ổn định, mở rộng kho kiến thức, hàng đợi và dashboard. Mọi mục tiêu giảm token cần được kiểm chứng trên video thực tế, không chỉ dựa vào số lượt gọi AI.

**END OF DOCUMENT**
