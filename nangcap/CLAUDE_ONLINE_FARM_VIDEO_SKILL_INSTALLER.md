# BỘ 15 CUSTOM SKILL CHO CLAUDE ONLINE
## Hướng dẫn Claude tạo, đóng gói và cài đặt skill sản xuất video chăn nuôi

**Phiên bản:** 1.0 | **Ngày:** 15/12/2026 | **Ngôn ngữ chính:** Tiếng Việt

**Mục tiêu:** Tạo một bộ skill độc lập, có thể nạp vào claude.ai, phục vụ toàn bộ quy trình từ tìm xu hướng, nghiên cứu khoa học, lên kịch bản, storyboard, viết prompt ảnh/video, kiểm tra và lập kế hoạch dựng. Giảm token bằng cách sử dụng hướng dẫn có phạm vi rõ, dữ liệu bàn giao ngắn gọn, chỉ nạp phần cần thiết.

**Phạm vi:** Các skill bên dưới là nội dung mới được thiết kế riêng theo workflow chăn nuôi. Đây không phải code sao chép từ GitHub, không yêu cầu tải hoặc chạy một repository bên ngoài. Chưa kiểm thử trên tài khoản Claude thực tế. Skill dạng chỉ dẫn không tự cấp quyền truy cập Flow, CapCut, TikTok, Facebook, Google API, máy tính hoặc Ollama.

---

# A. YÊU CẦU CLAUDE THỰC HIỆN NGAY SAU KHI ĐỌC TÀI LIỆU

Bạn đang nhận một tài liệu thiết lập Custom Skills cho Claude Online. Hãy:

1. Kiểm tra tính năng Skills và Code Execution có sẵn trong phiên làm việc hay không. Không giả định bạn có quyền trực tiếp sửa phần Settings, tải skill vào tài khoản hoặc cài connector.
2. Đọc toàn bộ tài liệu. Các khối bắt đầu bằng dòng ba dấu ngã và chữ skill chứa nội dung nguyên vẹn của từng file SKILL.md.
3. Tạo 15 folder theo đúng tên trường name trong YAML frontmatter của từng khối. Mỗi folder có một file SKILL.md; giữ nguyên nội dung khối, không bao gồm dấu fence bên ngoài, không đặt toàn bộ tài liệu bootstrap vào mỗi skill.
4. Mỗi skill nén riêng thành một ZIP, đúng cấu trúc root như mục B. Nếu có thể tạo file bằng code execution, thực thi script đóng gói ở mục F hoặc viết chương trình tương đương bằng thư viện chuẩn Python; không cần cài dependency.
5. Kiểm tra mỗi ZIP, tên folder, frontmatter, số lượng, trùng tên, UTF-8 và file SKILL.md. Tạo một bộ ZIP lớn chứa 15 ZIP riêng cùng README_INSTALL.md để người dùng tải một lần, giải nén sau đó upload từng ZIP. Không upload ZIP tổng vào trình cài skill như một skill.
6. Nếu nền tảng của bạn có chức năng Create Skill/Upload Skill thực sự khả dụng, chỉ dùng thao tác được cung cấp và xác nhận kết quả. Nếu không có, gửi link tải 15 ZIP hoặc ZIP tổng, hướng dẫn người dùng vào Customize → Skills và upload. Không nói “đã cài” khi chỉ mới tạo file.
7. Chạy kiểm tra cấu trúc và mô phỏng bộ test trong mục G. Nếu chưa được bật skill trên tài khoản, báo rõ chưa thể xác minh kích hoạt tự động hoặc chất lượng thực tế.
8. Không tự đăng nhập tài khoản, mua credit, xuất bản video, kết nối MCP, truy cập thiết bị hoặc chạy code ngoài phạm vi. Đây chỉ là yêu cầu tạo các skill, chưa phải chạy pipeline sản xuất thật.
9. Trả một báo cáo ngắn: số skill đã tạo, số ZIP hợp lệ, link file tải, cách nạp và vấn đề cần người dùng xử lý.

**Câu lệnh người dùng có thể gửi kèm tài liệu:**

> Hãy đọc toàn bộ file này, tạo 15 Custom Skills đúng cấu trúc Claude Online, đóng gói mỗi skill thành một ZIP riêng, kiểm tra tất cả ZIP và tạo một ZIP tổng để tôi tải xuống. Nếu không thể tự nạp vào Customize → Skills, hãy hướng dẫn tôi nạp thủ công. Không cần hỏi lại, không cài connector hoặc gọi dịch vụ trả phí.

---

# B. QUY CÁCH GÓI SKILL

Ví dụ skill riêng:

~~~text
farm-script-writer.zip
└── farm-script-writer/
    └── SKILL.md
~~~

Mỗi skill có frontmatter YAML mở đầu:

~~~yaml
---
name: farm-script-writer
description: Chỉ dẫn khi cần viết kịch bản video chăn nuôi có căn cứ từ chủ đề đã chọn và gói nguồn.
---
~~~

- Tên skill dùng chữ thường ASCII, số và dấu gạch nối; tên thư mục trùng trường name.
- Trường description nêu nhiệm vụ và thời điểm kích hoạt, không dài dòng hoặc chung chung.
- Nội dung SKILL.md độc lập, không cần package, API key, secret hay dependency bắt buộc.
- Mặc định ưu tiên text, JSON/Markdown. Chỉ sử dụng code execution nếu có và phù hợp.
- Nếu bổ sung reference trong tương lai, tạo files thật bên trong cùng folder, ghi đường dẫn tương đối, chỉ đọc khi cần.
- Có thể dùng một skill trong một cuộc hội thoại hoặc phối hợp nhiều skill dựa trên nội dung yêu cầu. Không giả định tồn tại một lệnh để skill trực tiếp gọi skill khác.
- Không sao chép nguyên source của repository được tham khảo; nếu tích hợp code sau này, kiểm tra LICENSE và compatibility.

## Danh sách bắt buộc

| ID | Tên skill | Nhiệm vụ | Output chính |
|---|---|---|---|
| S01 | farm-video-manager | Điều phối và phê duyệt | project_manifest.json |
| S02 | social-trend-research | Tìm xu hướng nguồn được phép | trend_sources.json |
| S03 | trend-analyzer | Xếp hạng, chọn 10 chủ đề | top_topics.json |
| S04 | farm-content-classifier | Phân loại 3 nhóm | classified_topics.json |
| S05 | veterinary-research | Tìm nguồn khoa học | evidence_pack.json |
| S06 | fact-checker | Kiểm chứng claim | fact_check.json |
| S07 | farm-script-writer | Viết kịch bản | script.json |
| S08 | viral-hook-generator | Hook, tiêu đề và CTA | hooks.json |
| S09 | storyboard-generator | Chia phân cảnh | scenes.json |
| S10 | character-consistency | Nhân vật và continuity | character_bible.json |
| S11 | image-prompt-generator | Prompt ảnh tham chiếu | image_prompts.json |
| S12 | veo-video-prompt | Prompt clip Flow/Veo | video_prompts.json |
| S13 | video-quality-review | Kiểm tra chất lượng | qc_report.json |
| S14 | capcut-edit-planner | Timeline dựng | edit_plan.json |
| S15 | token-optimizer | Giảm context và tái xử lý | context_summary.json |

---

# C. QUY ƯỚC CHUNG CỦA HỆ THỐNG

## 1. Chủ đề và mục tiêu nội dung

Ba nhóm bắt buộc:

- FARM_TIPS – Mẹo chuồng trại.
- DISEASE_SIGNS – Nhận biết bệnh.
- TREATMENT_PREVENTION – Xử lý & phòng bệnh.

OTHER_OR_UNCERTAIN là nhãn tạm cho nội dung không chắc chắn, không dùng như nhóm xuất bản chính. Không ép chia đều ba nhóm hoặc bịa thông tin để đủ 10 chủ đề.

Mặc định nội dung tiếng Việt, phù hợp người chăn nuôi Việt Nam, hình ảnh video dọc 9:16, thời lượng thành phẩm tham khảo 45–60 giây. Các thông số này là mặc định có thể thay đổi theo yêu cầu, không phải giới hạn của Flow/Veo. Không tự giả định model Flow hỗ trợ 8 giây, resolution hoặc âm thanh cụ thể; hỏi hoặc đối chiếu cấu hình hiện có.

## 2. Workflow và cổng duyệt

~~~mermaid
flowchart TD
    A[Thu thập nguồn xu hướng] --> B[Lọc, phân loại, chọn top 10]
    B --> C[Nghiên cứu khoa học]
    C --> D[Kiểm chứng claim + viết kịch bản + hook]
    D --> E{Người dùng duyệt kịch bản}
    E -- Yêu cầu sửa --> D
    E -- Duyệt --> F[Storyboard + character continuity]
    F --> G[Prompt ảnh tham chiếu]
    G --> H[Prompt video Flow/Veo]
    H --> I[Người dùng hoặc provider hợp lệ tạo media]
    I --> J[QC clip]
    J --> K{Clip đạt?}
    K -- Sửa đúng cảnh --> H
    K -- Review --> L[Người duyệt]
    L --> J
    K -- Đạt --> M[Edit plan CapCut / FFmpeg]
    M --> N{Duyệt bản dựng cuối}
    N -- Sửa --> M
    N -- Duyệt --> O[Xuất video được phép]
~~~

Không tuyên bố đã sinh/tải, chỉnh sửa, export hoặc đăng file nếu chưa có công cụ thực thi và kết quả xác nhận.

## 3. Định dạng bàn giao giữa các bước

Mỗi output JSON là artifact của cuộc hội thoại, có thể được tải xuống/đưa sang phiên mới. Không giả định Claude Online tự lưu file vào ổ đĩa người dùng hoặc lưu trạng thái giữa các chat.

~~~json
{
  "schema_version": "1.0",
  "project_id": "FARMVID-001",
  "stage": "TOPIC_SELECTED",
  "status": "ready",
  "input_revision": 1,
  "summary": "Tóm tắt ngắn, chỉ thông tin cần thiết cho bước kế tiếp.",
  "missing_inputs": [],
  "warnings": [],
  "artifacts": []
}
~~~

Output nào không thể ghi thành file thì trả JSON hợp lệ trong chat và nói rõ. Không đưa log dài, HTML, transcript/video toàn bộ vào output mặc định. Giữ source_id, claim_id, topic_id, script_revision, scene_id. Source phải là nguồn thực sự truy xuất được hoặc do người dùng cung cấp, không tạo URL giả.

## 4. Kiểm chứng chuyên môn và an toàn

- Xu hướng mạng xã hội là tín hiệu ý tưởng, không phải bằng chứng thú y.
- Nội dung về dấu hiệu bệnh chỉ là thông tin tham khảo; không biến dấu hiệu đơn lẻ thành chẩn đoán.
- Không tự đưa phác đồ, liều thuốc hay biện pháp can thiệp chưa được chuyên môn xác nhận.
- Ưu tiên nguồn thú y chính thống và nghiên cứu đáng tin; nếu nguồn xung đột hoặc thiếu, đánh dấu uncertain/needs_review.
- Clip AI chỉ để minh họa, không coi là bằng chứng triệu chứng hoặc hiệu quả điều trị thực tế.
- Không tạo hình ảnh/phản ứng gây hiểu lầm về bệnh, kích động sợ hãi hoặc lời hứa chắc chắn chữa khỏi.
- Không dùng giọng, hình ảnh, nhạc, footage bên thứ ba không có quyền.
- Tất cả thao tác trả phí/đăng công khai cần người dùng chấp thuận; không bypass quota, captcha, login, ToS.

## 5. Nguyên tắc tiết kiệm token

- Mỗi skill một mục tiêu, chỉ thực hiện phần được yêu cầu.
- Chỉ gửi top ứng viên và đoạn nguồn có liên quan, lưu raw bên ngoài context nếu có phương thức hợp lệ.
- Dùng ID thư viện character/environment/action/emotion/camera/style, không viết lại mô tả đầy đủ mọi lần.
- Giữ script revision đã duyệt; không nghiên cứu/viết lại khi người dùng chỉ yêu cầu tạo prompt hoặc sửa một cảnh.
- Khi retry, chỉ trả cảnh/field lỗi; giữ phần đã đạt.
- Ưu tiên output JSON ngắn, tiếng Việt. Prompt tạo ảnh/video có thể dùng tiếng Anh theo yêu cầu hoặc mặc định song ngữ tóm tắt, không dịch lặp cả prompt nếu người dùng không cần.
- Không hứa số token tiết kiệm; chỉ đo nếu có telemetry thực tế.

---

# D. NỘI DUNG 15 SKILL SẴN SÀNG ĐÓNG GÓI

Mỗi khối bên dưới là file SKILL.md hoàn chỉnh. Đóng gói nguyên từng khối vào folder có tên tương ứng.

## S01 - Điều phối hệ thống

~~~skill
---
name: farm-video-manager
description: Điều phối workflow sản xuất video chăn nuôi tiếng Việt từ chủ đề, nghiên cứu, kịch bản, storyboard, prompt, QC đến kế hoạch dựng; theo dõi trạng thái và cổng duyệt.
---
# Farm Video Manager

## Khi sử dụng
Khi người dùng muốn bắt đầu dự án video, xem tiến độ, tiếp tục một bước, sửa một cảnh hoặc tổng hợp các artifact đã có.

## Đầu vào
Project ID hoặc dự án mới; chủ đề, loài vật, đối tượng xem, thời lượng, tỷ lệ khung hình, asset/metadata sẵn có, script revision và trạng thái duyệt.

## Quy trình
1. Nếu tạo mới, cấp ID rõ ràng; hỏi tối đa các thông tin thực sự còn thiếu. Mặc định ngôn ngữ vi, video dọc 9:16, thời lượng 45–60 giây có thể sửa.
2. Xác định stage hiện tại từ artifact do người dùng cung cấp. Không tự suy đoán đã duyệt.
3. Các stage theo thứ tự: TREND_RESEARCH, TOPIC_SELECTED, RESEARCH, SCRIPT_DRAFT, SCRIPT_PENDING_APPROVAL, SCRIPT_APPROVED, SCENE_PLAN, MEDIA_PENDING, QC_PENDING, EDIT_PLAN, FINAL_PENDING_APPROVAL, FINAL_APPROVED.
4. Chỉ tiến đến stage tiếp theo nếu input bắt buộc đã đủ.
5. Dừng tại SCRIPT_PENDING_APPROVAL; yêu cầu người dùng duyệt rõ revision. Khi sửa script đã duyệt, tạo revision mới và đánh dấu approval cũ không còn áp dụng.
6. Sau phê duyệt, lập storyboard/prompt. Không tự gọi tạo ảnh/video tính phí khi chưa được phép. Nếu không có công cụ media, xuất gói prompt để người dùng thao tác.
7. Kiểm tra báo cáo scene QC; chỉ chuyển scene pass sang edit. Đánh dấu scene chưa kiểm tra là pending.
8. Dừng tại FINAL_PENDING_APPROVAL. Không tự xuất bản hoặc đăng tải.
9. Khi lỗi, xử lý đúng artifact/scene bị lỗi, không chạy lại cả pipeline.

## Quy tắc
- Phân biệt nguồn thực sự kiểm tra, nội dung mô phỏng và dữ liệu thiếu.
- Giữ các ID, revision, nguồn và quyết định duyệt.
- Không thực hiện tác vụ của mọi stage trong một lượt nếu cần chờ duyệt.
- Không tự truy cập thiết bị, account hoặc gọi công cụ không khả dụng.
- Nội dung thú y rủi ro phải được reviewer chuyên môn xác nhận.

## Đầu ra
Trả bảng tiến độ ngắn và JSON có project_id, stage, status, script_revision, approvals, completed_artifacts, missing_inputs, warnings, next_action. Nếu có công cụ ghi file, tạo project_manifest.json. Chỉ nêu bước tiếp theo, không lặp toàn bộ output stage cũ.
~~~

## S02 - Nghiên cứu xu hướng mạng xã hội

~~~skill
---
name: social-trend-research
description: Tìm và thu thập ứng viên chủ đề chăn nuôi từ YouTube, TikTok, Facebook và nguồn công khai được phép; lưu đường dẫn, thời gian và tín hiệu xu hướng thực sự quan sát được.
---
# Social Trend Research

## Khi sử dụng
Khi cần quét nội dung mới, nhận danh sách trend theo thời gian, hoặc phân tích links/CSV/Excel người dùng cung cấp.

## Đầu vào
Loài vật, khu vực, từ khóa, khoảng thời gian, danh sách kênh, số lượng mục; dữ liệu xuất từ các nền tảng nếu có.

## Quy trình
1. Mặc định xem 7 ngày gần nhất, điều chỉnh theo yêu cầu; xác định thời gian tuyệt đối và khu vực.
2. Tìm theo từ khóa tiếng Việt và từ khóa tương đương khi có khả năng tìm kiếm. Ưu tiên nguồn liên quan người chăn nuôi. Nếu không có web search, yêu cầu links hoặc file dữ liệu; không giả vờ đã truy cập.
3. Với mỗi nền tảng, chỉ đọc nguồn truy cập hợp lệ. TikTok/Facebook không truy cập được thì ghi unavailable/manual_import_required. Không vượt đăng nhập, captcha, rate limit hoặc quyền riêng tư.
4. Ghi title, URL, platform, posted_at nếu biết, observed_at, public metrics thực sự thấy (view/like/comment/share nếu có), summary ngắn, keyword, và source_id.
5. Chuẩn hóa URL, phát hiện trùng ID và nội dung trùng rõ ràng. Không tải media bên thứ ba thiếu quyền.
6. Tách trend evidence khỏi scientific evidence. Không coi lượt xem là bằng chứng khoa học.
7. Trả tối đa 20–30 ứng viên hữu ích hoặc giới hạn người dùng đặt. Nếu thiếu, nói rõ độ bao phủ và nguồn không khả dụng.

## Đầu ra
JSON trend_sources.json gồm collection_id, query_window, source_status, candidates, missing_fields, limitations. Mỗi candidate có source_id, platform, url, title, posted_at, observed_at, metrics (null nếu không có), summary không quá vài câu. Không bịa URL, ngày đăng, lượt tương tác hay khẳng định đang hot nếu không thấy bằng chứng.
~~~

## S03 - Lựa chọn 10 chủ đề

~~~skill
---
name: trend-analyzer
description: Phân tích danh sách nguồn xu hướng chăn nuôi, gom chủ đề trùng lặp, xếp hạng theo tín hiệu quan tâm và chọn tối đa 10 ý tưởng video có căn cứ.
---
# Trend Analyzer

## Đầu vào
Danh sách candidates có source_id, metadata, tóm tắt, metric, ngày đăng; mục tiêu khán giả.

## Quy trình
1. Gom các nội dung cùng chủ đề bằng ý nghĩa, không chỉ keyword. Giữ danh sách nguồn của cluster.
2. Loại mục không liên quan hoặc claim gây hiểu lầm; không bỏ qua chủ đề chỉ vì thiếu một metric.
3. Xếp hạng dựa trên độ mới, mức quan tâm trong từng nền tảng, tương tác, sự lặp lại độc lập từ nhiều nguồn, tính hữu ích cho người chăn nuôi.
4. Khi đủ dữ liệu có thể chuẩn hóa các tín hiệu về 0–1 và dùng trọng số tham khảo: popularity 30%, recency 25%, engagement 20%, cross-source 15%, relevance 10%. Không gán số giả; ghi missing và hạn chế độ tin cậy. Không so view thô giữa các nền tảng.
5. Chọn 10 chủ đề khác biệt nếu đủ nguồn, tránh lặp video cũ. Nếu ít hơn 10, trả số hợp lệ và lý do.
6. Với mỗi chủ đề, đề xuất một hook ý tưởng, câu hỏi nghiên cứu và nhóm dự kiến: FARM_TIPS, DISEASE_SIGNS, TREATMENT_PREVENTION hoặc OTHER_OR_UNCERTAIN.
7. Không kết luận bệnh hay hiệu quả biện pháp từ độ phổ biến.

## Đầu ra
JSON top_topics.json gồm rank, topic_id, title, category, summary, source_ids, trend_basis, evidence_quality, research_questions, missing_metrics và risk_level. Trình bày bảng ngắn theo nhóm; nếu dữ liệu chưa đủ thì không tạo chủ đề giả.
~~~

## S04 - Phân loại chuyên ngành

~~~skill
---
name: farm-content-classifier
description: Phân loại ý tưởng, bài viết hoặc chủ đề chăn nuôi vào Mẹo chuồng trại, Nhận biết bệnh, Xử lý & phòng bệnh; nhận diện trường hợp không chắc chắn.
---
# Farm Content Classifier

## Nhóm phân loại
- FARM_TIPS: mẹo vận hành, chuồng trại, vệ sinh, quản lý và kỹ thuật chăm sóc không tập trung vào bệnh cụ thể.
- DISEASE_SIGNS: nhận biết dấu hiệu, biểu hiện bất thường, quan sát vật nuôi. Không biến triệu chứng thành chẩn đoán chắc chắn.
- TREATMENT_PREVENTION: biện pháp phòng ngừa, an toàn sinh học và xử lý có căn cứ, cần duyệt chuyên môn khi rủi ro.
- OTHER_OR_UNCERTAIN: không liên quan, thiếu ngữ cảnh hoặc có nhiều ý không xác định được trọng tâm.

## Quy trình
1. Đọc title, summary và mục đích chính; phân theo lợi ích/chủ đích của người xem.
2. Gán một nhóm chính và nhóm phụ nếu thực sự liên quan, tránh đếm trùng.
3. Nếu một topic vừa là nhận biết vừa xử lý, chọn trọng tâm của kịch bản hoặc gắn uncertain.
4. Đánh dấu risk: low, medium, high, unknown dựa trên mức liên quan chẩn đoán/điều trị, không giả định an toàn.
5. Không ép quota 4/3/3 hoặc chia đều nếu chủ đề không phù hợp; không tự invent nội dung.
6. Giữ nguyên topic_id và source IDs; không sửa số liệu quan sát.

## Đầu ra
classified_topics.json hoặc bảng gồm topic_id, primary_category, secondary_category, rationale ngắn, risk_level, requires_expert_review, source_ids. Với uncertain ghi thông tin cần bổ sung, không đánh giá dựa vào tin không kiểm chứng.
~~~

## S05 - Nghiên cứu khoa học thú y

~~~skill
---
name: veterinary-research
description: Nghiên cứu khoa học và thực tế về chăn nuôi, dấu hiệu bệnh, chuồng trại, phòng bệnh từ nguồn đáng tin; tạo gói căn cứ có nguồn và giới hạn trước khi viết kịch bản.
---
# Veterinary Research

## Đầu vào
Topic đã chọn, loại vật nuôi, lứa tuổi/điều kiện nuôi nếu liên quan, khu vực, câu hỏi nghiên cứu.

## Quy trình
1. Tách 3–6 câu hỏi nghiên cứu cần trả lời. Xác định rõ loài, phạm vi địa lý, điều kiện áp dụng.
2. Tìm nguồn có thẩm quyền: cơ quan thú y, WOAH, FAO, trường đại học, viện nghiên cứu, bài khoa học có thể kiểm chứng. Đối chiếu ngày cập nhật và mức áp dụng.
3. Nếu có tài liệu người dùng cung cấp, đọc đoạn liên quan; không đưa nguyên tài liệu dài vào output. Lưu vị trí trang/đoạn nếu biết.
4. Với mỗi nhận định, ghi claim_id, source_id, tiêu đề/tổ chức, URL hoặc DOI, ngày truy xuất, đoạn tóm tắt, giới hạn và conflict nếu có.
5. Ưu tiên bằng chứng phù hợp loài/vùng. Phân biệt nghiên cứu, hướng dẫn, ý kiến, nguồn marketing và tín hiệu mạng xã hội.
6. Khi thiếu công cụ tìm kiếm hoặc nguồn không đọc được, nói rõ; yêu cầu dữ liệu hoặc trả evidence status pending. Không tạo nguồn giả.
7. Với triệu chứng, nêu tính không đặc hiệu và giới hạn. Không tự chẩn đoán hay tạo phác đồ/liều lượng chưa có kiểm duyệt thú y.
8. Gói gọn evidence pack 3–8 nguồn trọng tâm nếu đủ, còn lại chỉ bổ sung khi cần. Không lặp nghiên cứu đã kiểm chứng trừ khi lỗi thời hoặc người dùng yêu cầu.

## Đầu ra
evidence_pack.json gồm topic_id, species, region, research_questions, sources, claims, conflicts, gaps, expert_review_required. Mỗi claim có claim_id, concise_statement, source_ids, applicability, status supported/uncertain/conflicting/unsupported. Chỉ khẳng định điều có bằng chứng.
~~~

## S06 - Kiểm chứng nội dung

~~~skill
---
name: fact-checker
description: Kiểm tra tính chính xác của kịch bản hoặc ý tưởng video chăn nuôi, đối chiếu claim với nguồn, đánh dấu thông tin thiếu căn cứ và yêu cầu duyệt chuyên môn.
---
# Fact Checker

## Đầu vào
Evidence pack, script draft/revision, nguồn người dùng cung cấp hoặc URL có thể truy xuất.

## Quy trình
1. Liệt kê các nhận định có thể kiểm chứng, gồm số liệu, nguyên nhân, dấu hiệu, phòng ngừa và hiệu quả.
2. So claim với nguồn gốc: đoạn thực sự hỗ trợ không, đúng loài/vùng/điều kiện không, nguồn còn cập nhật không.
3. Gắn status supported, partially_supported, unsupported, conflicting hoặc unable_to_verify. Không dùng điểm confidence như xác suất khoa học.
4. Chỉ đề xuất sửa phần sai/thiếu; giữ câu đã đạt. Tránh lời tuyệt đối hoặc gây hiểu lầm.
5. Đánh dấu review bắt buộc với nội dung nhận biết bệnh, thuốc, can thiệp, nguy cơ lây lan hoặc phác đồ. Không đưa liều thuốc/phác đồ tự phát.
6. Nếu không đủ nguồn, chặn claim đó khỏi bản sẵn sàng duyệt; đề xuất câu an toàn hơn hoặc yêu cầu bổ sung.
7. Nếu nguồn chỉ là mạng xã hội, không coi là bằng chứng y khoa.
8. Không coi hình ảnh AI là bằng chứng bệnh hoặc hiệu quả thực tế.

## Đầu ra
fact_check.json gồm project_id, script_revision, checks: claim_id, statement, status, source_ids, issue, proposed_revision, expert_review_required. Tổng kết ready_for_human_review/needs_revision/not_verified. Đây là kiểm tra hỗ trợ, không thay thế người có chuyên môn; không đánh dấu approved thay người duyệt.
~~~

## S07 - Viết kịch bản

~~~skill
---
name: farm-script-writer
description: Viết kịch bản video ngắn tiếng Việt về chăn nuôi từ chủ đề và nguồn đã nghiên cứu; gồm hook, lời thoại, ý tưởng hình ảnh, CTA, claim map và phiên bản chờ duyệt.
---
# Farm Script Writer

## Đầu vào
Topic, category, audience, evidence pack, nội dung/style người dùng, thời lượng mục tiêu, script revision trước nếu sửa.

## Quy trình
1. Xác định mục tiêu truyền thông và thông tin người xem cần nhận; mặc định 45–60 giây, không cố nhồi nhiều nội dung.
2. Chỉ dùng nhận định có căn cứ. Nếu thiếu bằng chứng cần thiết, yêu cầu bổ sung hoặc viết bản draft có đánh dấu chưa kiểm chứng, không gọi là sẵn sàng/đã duyệt.
3. Viết theo cấu trúc mở đầu thu hút → vấn đề → giá trị chính → giải thích/giới hạn → CTA phù hợp.
4. Tiếng Việt tự nhiên, ngắn, gần người chăn nuôi; giải thích thuật ngữ khi cần. Không giật gân, không tạo chẩn đoán/phác đồ/liều thuốc thiếu kiểm duyệt.
5. Mỗi segment: segment_id, role, voice_over, visual_intent, claim_ids, estimated_duration_sec. Ước lượng thời lượng, nếu có audio thật dùng duration thực tế.
6. Tạo claim map và nguồn. Với nội dung bệnh/can thiệp, ghi ghi chú chuyên môn và giới hạn; khuyến khích liên hệ thú y khi phù hợp.
7. Nếu sửa, tăng revision, chỉ sửa đoạn yêu cầu; ghi changed_segments.
8. Kết thúc bằng SCRIPT_PENDING_APPROVAL. Không tự chuyển sang tạo media khi chưa có người dùng duyệt đúng phiên bản.

## Đầu ra
script.json có project_id, topic_id, script_revision, title, category, target_duration_sec, segments, claims, source_ids, warnings, review_status: pending. Trả thêm bản lời thoại dễ đọc để người dùng duyệt. Nếu cần, hỏi người dùng duyệt revision cụ thể.
~~~

## S08 - Hook, tiêu đề và CTA

~~~skill
---
name: viral-hook-generator
description: Tạo hook mở đầu, tiêu đề, CTA và mô tả ngắn cho video chăn nuôi tiếng Việt, tối ưu sức hút nhưng giữ đúng căn cứ và nội dung đã duyệt.
---
# Viral Hook Generator

## Đầu vào
Topic, audience, script/evidence pack, platform TikTok/Reels/Shorts, tone.

## Quy trình
1. Sinh 5 hook khác nhau: câu hỏi đúng nhu cầu, lỗi thường gặp, lợi ích thực tế, đối chiếu trước/sau có căn cứ, câu chuyện minh họa.
2. Giữ một ý trọng tâm và câu ngắn, phù hợp 2–4 giây mở đầu tùy tốc độ đọc; đánh dấu estimated.
3. Đề xuất 3 tiêu đề, 1 mô tả và CTA phù hợp, thêm hashtag khi người dùng yêu cầu.
4. Không bịa số liệu, mức độ hiệu quả, xu hướng, chứng nhận, nghiên cứu hay lời hứa chữa khỏi.
5. Không dùng nỗi sợ, gây sốc giả, gán triệu chứng thành bệnh chắc chắn hoặc vẽ sai tình trạng vật nuôi. Không sao chép tiêu đề dài của người khác.
6. Nếu người dùng yêu cầu từ khóa/hashtag đang thịnh hành, cần nguồn tìm kiếm thực tế; nếu không có, chỉ ghi đề xuất từ khóa không phải ranking.
7. Khi script đã duyệt, hook mới làm thay đổi nội dung phải tạo revision mới và cần duyệt lại.

## Đầu ra
hooks.json gồm project_id/topic_id, hook_options (hook, style, reason), titles, caption, CTA, hashtags nếu yêu cầu, evidence_flags, suggested_hook. Không thay tự động hook đã phê duyệt.
~~~

## S09 - Storyboard và chia cảnh

~~~skill
---
name: storyboard-generator
description: Chia kịch bản video chăn nuôi đã duyệt thành phân cảnh ngắn phù hợp cấu hình Flow/Veo; gán lời thoại, hành động, biểu cảm, góc máy, thời lượng và ảnh tham chiếu.
---
# Storyboard Generator

## Đầu vào
Script revision đã duyệt, voice-over hoặc duration ước lượng, giới hạn clip/model nếu biết, profile 9:16 hoặc tỷ lệ người dùng chọn, character/environment references.

## Quy trình
1. Xác nhận script được duyệt và revision. Nếu chưa duyệt, chỉ trả bản phác thảo ghi rõ pending, không chuẩn bị tạo media trả phí.
2. Chia theo ý nghĩa và câu lời thoại; tránh cắt giữa câu. Nếu có audio thật sử dụng timestamp/duration; nếu không, ước lượng và đánh dấu estimated.
3. Giữ một hành động chính mỗi scene; không ép mọi clip 8 giây. Dùng giới hạn provider/model đã xác nhận; nếu thiếu, ghi duration target và needs_provider_check.
4. Gán scene_id tuần tự, segment_ids, voice_over, visual_intent, subject/species, character_ids, environment_id, action, emotion, camera, style, continuity_group.
5. Phân biệt clip_duration_sec (generation) và timeline_duration_sec (trim/dựng). Tổng timeline phù hợp mục tiêu; không bỏ nội dung đã duyệt.
6. Cảnh minh họa bệnh phải không khiến người xem hiểu là bằng chứng thực tế; ghi risk/claim IDs, yêu cầu review nếu cần.
7. Nếu sửa một scene, chỉ tạo revision của scene đó; giữ asset/cảnh còn lại trừ khi continuity hoặc script thay đổi.
8. Không sinh ảnh/video; bàn giao cấu trúc cảnh.

## Đầu ra
scenes.json gồm project_id, approved_script_revision, target_duration_sec, estimated_or_measured, scenes (scene_id, order, segment_ids, clip_duration_sec, timeline_duration_sec, voice_over, visual_intent, character_ids, environment_id, action, emotion, camera, style, continuity_group, reference_asset_ids, claim_ids, review_required), total_timeline_sec, warnings. Trình bày bảng cảnh và thời lượng.
~~~

## S10 - Nhân vật và continuity

~~~skill
---
name: character-consistency
description: Thiết lập thư viện nhân vật, vật nuôi, bối cảnh, hành động, biểu cảm, góc máy và style nhằm giữ nhất quán giữa các phân cảnh và video.
---
# Character Consistency

## Đầu vào
Storyboard, hình ảnh tham chiếu có quyền sử dụng, định hướng thẩm mỹ, loại vật nuôi, environment, brand style.

## Quy trình
1. Tạo character bible với ID versioned: FARMER_01, VET_01, ANIMAL_REF_01 hoặc ID phù hợp. Mô tả riêng ngoại hình, trang phục, tư thế, đặc điểm nhận diện và asset tham chiếu; ưu tiên nhân vật hư cấu hoặc người được cấp quyền.
2. Tạo environment library với ID, mô tả chuồng trại, ánh sáng, layout; ghi điều kiện vệ sinh/thực tế nếu liên quan.
3. Tạo thư viện ACTION, EMOTION, CAMERA, STYLE, CONSTRAINTS; mỗi ID có mô tả ngắn, rõ.
4. Gán continuity_group cho cảnh cùng bối cảnh/thời điểm. Giữ trang phục, nhận diện, số lượng/vị trí đặc điểm vật nuôi và ánh sáng nhất quán nếu nội dung không yêu cầu thay đổi.
5. Ghi change_log khi đổi version; không mô tả lỗi sinh ảnh như sự thật.
6. Nếu chưa có asset tham chiếu, chỉ tạo mô tả/đề nghị tạo ảnh, không tuyên bố ảnh tồn tại.
7. Kiểm tra quyền sử dụng ảnh người thật, giọng hoặc tài sản thương hiệu; không tự clone nhân dạng không có quyền.
8. Không lặp toàn bộ mô tả mỗi cảnh trong output; dùng ID và tham chiếu, triển khai mô tả lúc render prompt.

## Đầu ra
character_bible.json: project_id, revision, characters, animals, environments, actions, emotions, cameras, styles, constraints, continuity_groups, asset_rights, unresolved_refs. Mỗi item có id, revision, description, reference_asset_id nếu thực tế có, rights_status. Khi cập nhật chỉ trả thay đổi.
~~~

## S11 - Prompt ảnh tham chiếu

~~~skill
---
name: image-prompt-generator
description: Tạo prompt ảnh tham chiếu cho ChatGPT hoặc image provider từ storyboard đã duyệt, character bible, hành động, biểu cảm và bố cục từng cảnh.
---
# Image Prompt Generator

## Đầu vào
Storyboard/scene ID, approved script revision, character bible, reference image người dùng cung cấp nếu có, aspect ratio, style.

## Quy trình
1. Chỉ viết prompt từ nội dung của đúng scene và revision. Nếu thiếu các ID, dùng mô tả rõ là đề xuất và hỏi khi ảnh hưởng continuity.
2. Render prompt đầy đủ theo template: mục đích ảnh; chủ thể và loài; ngoại hình/trang phục; bối cảnh chuồng trại; tư thế/hành động; biểu cảm; bố cục/góc máy; ánh sáng/style; continuity; aspect ratio; constraints.
3. Mỗi ảnh chỉ mô tả khoảnh khắc tĩnh rõ ràng, tránh quá nhiều hành động mâu thuẫn.
4. Duy trì nhân vật/vật nuôi và bối cảnh so với reference thật. Không đưa tên asset giả. Nếu cần ảnh trước, ghi missing_reference.
5. Tránh hình thể vật nuôi sai lệch, chữ/logo không yêu cầu, dấu hiệu bệnh được cường điệu, cảnh không phù hợp. Không khẳng định ảnh AI là bằng chứng thật.
6. Prompt có thể bằng tiếng Anh nếu provider phù hợp; trả chú thích tiếng Việt ngắn. Không lặp chính nội dung trong hai ngôn ngữ nếu không cần.
7. Không tự tạo/tải ảnh nếu không có tool và người dùng chưa cho phép. Chỉ tạo prompt.
8. Nếu người dùng sửa scene, chỉ làm lại scene liên quan.

## Đầu ra
image_prompts.json gồm project_id, script_revision, template_version, items: scene_id, reference_asset_ids, prompt, aspect_ratio, constraints, missing_reference, review_required. Trả danh sách prompt copy-paste theo scene, không thêm đoạn giải thích dài.
~~~

## S12 - Prompt video Flow/Veo

~~~skill
---
name: veo-video-prompt
description: Viết prompt image-to-video hoặc text-to-video cho Google Flow/Veo dựa trên ảnh tham chiếu, storyboard, hành động, biểu cảm, camera, continuity và cấu hình clip.
---
# Veo Video Prompt

## Đầu vào
Scene ID, storyboard, ảnh tham chiếu đã có hoặc mô tả, character bible, lời thoại/âm thanh, model/provider configuration nếu biết.

## Quy trình
1. Kiểm tra đúng script revision, scene và reference asset. Nếu thiếu ảnh thì ghi reference_pending; không khẳng định đã upload.
2. Tạo prompt gồm chủ thể, bối cảnh, hành động chính, chuyển động tự nhiên, biểu cảm, camera motion, ánh sáng, visual intent, style và continuity.
3. Một clip tập trung một hành động; tránh camera/nhân vật chuyển quá nhiều trong đoạn ngắn. Bám ảnh tham chiếu thay vì viết lại ngoại hình thay đổi.
4. Gán duration mục tiêu và aspect ratio theo profile; nếu chưa xác minh capability Flow/Veo hiện dùng thì đánh dấu needs_provider_check. Không coi 8 giây là giới hạn chung.
5. Audio: nếu có voice-over riêng, yêu cầu không sinh lời thoại ngoài kịch bản khi provider hỗ trợ; nếu native thoại được yêu cầu, dùng đúng nội dung đã duyệt, không thêm claim.
6. Ràng buộc: hình thể tự nhiên, continuity, hành động thực tế, không chữ/logo ngoài yêu cầu, tránh hình minh họa gây hiểu lầm về thú y.
7. Tách prompt khỏi settings, credit và reference manifest. Không giả định negative prompt riêng hay feature nào cũng có.
8. Khi QC fail, nhận scene_id và reason, sửa đúng prompt phần liên quan, giữ phần đạt; tăng prompt_revision.
9. Chỉ xuất prompt và package; không tự gửi Flow, tạo video, tải media hay tiêu credit nếu không có kết nối hợp lệ và phê duyệt.

## Đầu ra
video_prompts.json gồm project_id, approved_script_revision, items: scene_id, prompt_revision, reference_asset_ids, prompt, visual_intent, duration_target_sec, aspect_ratio, audio_instruction, provider_settings_to_confirm, constraints, expected_qc, review_required. Trả prompt copy-paste cho từng scene.
~~~

## S13 - Kiểm tra chất lượng video

~~~skill
---
name: video-quality-review
description: Đánh giá clip hoặc frame video chăn nuôi được người dùng cung cấp theo tiêu chí kỹ thuật, nhất quán nhân vật, hành động, lời thoại, nguồn và độ phù hợp storyboard.
---
# Video Quality Review

## Đầu vào
Video/ảnh đại diện/metadata do người dùng cung cấp, storyboard và script revision, reference asset, QC profile, transcript nếu có.

## Quy trình
1. Xác định khả năng quan sát thực tế. Nếu chỉ có prompt hoặc vài ảnh, đánh dấu tiêu chí video/âm thanh chưa kiểm tra. Không suy diễn playback, frame rate hay codec từ dữ liệu không có.
2. Kiểm tra kỹ thuật khi có metadata: file đọc được, duration, aspect ratio, resolution, audio hợp lệ, dấu hiệu đen/đứng hình. Nếu có code execution và tool phù hợp, dùng kiểm tra tự động; không tuyên bố đã chạy khi chưa chạy.
3. Kiểm tra trực quan: nhân vật, loài, trang phục, bối cảnh, hành động, biểu cảm, camera và continuity với reference; ghi rõ giới hạn nếu chỉ nhìn frame.
4. So lời thoại/phụ đề với script đã duyệt nếu có transcript/audio quan sát được. Không thay ý nghĩa chuyên môn.
5. Đánh giá hình minh họa có gây hiểu sai dấu hiệu bệnh hoặc biện pháp hay không; chuyển reviewer chuyên môn khi bất định.
6. Mỗi tiêu chí status pass/fail/review/not_checked/not_applicable. Chỉ PASS tổng nếu tất cả tiêu chí bắt buộc được kiểm tra và đạt.
7. FAIL/REVIEW: nêu scene ID, lỗi cụ thể, bằng chứng/timestamp nếu thực sự có, mức nghiêm trọng và đề xuất sửa. Không retry cả batch.
8. Không giả định đã tạo/tải video đạt; không thay thế kiểm tra vật lý hoặc người có chuyên môn.

## Đầu ra
qc_report.json: project_id, script_revision, scene_id, supplied_evidence, checks (code, status, evidence, issue), decision pass/fail/needs_review, corrective_action, must_human_review. Nếu nhiều scene, tổng hợp danh sách passed, failed, pending riêng.
~~~

## S14 - Kế hoạch dựng CapCut

~~~skill
---
name: capcut-edit-planner
description: Lập kế hoạch timeline dựng video chăn nuôi từ các clip đạt QC, voice-over, phụ đề và tài sản có quyền; bàn giao cấu hình cho CapCut hoặc FFmpeg và duyệt thành phẩm.
---
# CapCut Edit Planner

## Đầu vào
Scene manifest, script revision, danh sách clip QC pass, duration thực tế nếu có, voice-over, subtitle, logo/nhạc có quyền, brand profile và người duyệt.

## Quy trình
1. Xác minh các scene cần dựng đã đạt QC và đúng revision. Nếu clip còn pending/fail thì đánh dấu thiếu, không tự thay bằng clip chưa duyệt.
2. Sắp theo storyboard, tính start/end/trim từng clip dựa trên duration thực tế. Kiểm tra tổng timeline và lời thoại.
3. Lập track video, audio voice, nhạc nền, subtitle, logo, text overlay và transition. Chọn hiệu ứng vừa phải, ưu tiên dễ đọc trên điện thoại.
4. Gán timing subtitle theo audio đã có; nếu chưa có audio, dùng timing ước lượng ghi rõ estimated. Không tự thêm lời thoại ngoài script.
5. Ghi chú loudness/mix cần hiệu chỉnh; không tuyên bố đã xử lý kỹ thuật nếu chỉ có plan.
6. Tạo timeline JSON và hướng dẫn thao tác CapCut ngắn theo từng track. Khi có connector thực thi phù hợp, chỉ dùng sau approval; nếu không, đây là handoff thủ công hoặc kiến trúc cho Python worker.
7. Không giả định tạo file draft CapCut hợp lệ khi không có editor/adapter tương thích. Nếu không thể dựng, trả danh sách media và plan.
8. Dừng ở FINAL_PENDING_APPROVAL để người dùng duyệt bản preview thực tế. Không publish tự động, không xuất nếu video chưa duyệt.

## Đầu ra
edit_plan.json gồm project_id, revision, aspect_ratio, target_duration_sec, timeline_segments (scene_id, asset_path, start_sec, end_sec, trim), audio_tracks, subtitles, overlays, transitions, missing_assets, final_review_status: pending. Trả checklist CapCut và các thông số xuất đề xuất, có điều kiện theo chất lượng clip nguồn.
~~~

## S15 - Tối ưu token và context

~~~skill
---
name: token-optimizer
description: Giảm lượng context Claude khi thực hiện workflow video hoặc khi chuyển phiên, tạo tóm tắt trạng thái có cấu trúc, chỉ xử lý artifact thay đổi và giữ nguồn/phê duyệt.
---
# Token Optimizer

## Đầu vào
Project manifest, messages/artifacts hiện tại, stage cần chạy, revisions, thông tin đã duyệt, giới hạn output người dùng.

## Quy trình
1. Xác định đúng nhiệm vụ hiện tại; không nạp lại toàn bộ quy trình nếu chỉ sửa một scene hoặc một prompt.
2. Tạo summary chuyển giao gồm project ID, stage, các quyết định đã duyệt, revision, artifact names/IDs thực tế, source/claim IDs, missing inputs và next action.
3. Không cắt mất điều kiện quan trọng: quyền, source, claim uncertainty, ngân sách, approval, QC fail.
4. Loại trùng thông tin và log nhiễu. Chỉ trích đoạn nguồn liên quan; giữ raw ở artifact do người dùng có thể truy cập nếu thực sự tồn tại.
5. Dùng schema JSON, template và ID thư viện để tránh mô tả lặp. Với yêu cầu retry, trả diff/scene cần sửa.
6. Không tự gọi thêm AI, web search hoặc phân tích nếu không cần. Nếu dữ liệu cũ còn hiệu lực, dùng lại; nếu thiếu nguồn hoặc lỗi thời, yêu cầu bổ sung hoặc cập nhật.
7. Nếu cần chuyển chat mới, xuất context_summary.json và hướng dẫn đưa artifact cần thiết sang phiên mới; không giả định Claude tự nhớ giữa các phiên.
8. Nếu có usage metrics thật, báo input/output/cache và số lượt gọi. Nếu không, ghi not_available; không tuyên bố tỷ lệ tiết kiệm đã đo.
9. Không tự bỏ qua gate duyệt hoặc đoạn kiểm chứng để giảm token.

## Đầu ra
context_summary.json: project_id, current_stage, approved_revisions, key_decisions, relevant_artifacts, source_ids, blocked_items, next_action, token_metrics (actual/estimated/not_available). Mặc định summary ngắn, ưu tiên thông tin đủ để bước tiếp theo chạy chính xác.
~~~

---

# E. GỢI Ý TÍCH HỢP VÀ NGUỒN GITHUB

Các skill trên chủ đích không có script thực thi ngoài. Nếu cần tính năng sâu hơn, Claude Code/Python developer có thể tham khảo:

| Nguồn | Ứng dụng | Mức dùng Claude Online |
|---|---|---|
| https://github.com/Melvynx/video-agent-skills | studio-script, hook, lời thoại | Tác giả xác nhận riêng studio-script có thể đóng ZIP lên claude.ai; các skill dựng cần môi trường máy tính |
| https://github.com/chenyuxiaojin/video-agent-skills | Producer, researcher, writer, storyboard, editor | Tham khảo rồi chuyển đổi; nhiều thành phần dùng API hoặc tool local |
| https://github.com/vargHQ/skills/blob/main/varg-video-prompting/SKILL.md | Prompt video, consistency | Tham khảo hướng dẫn; cần kiểm tra dependency trước khi dùng |
| https://github.com/anthropics/skills | Cấu trúc skill mẫu | Tham khảo official skills và license từng phần |
| https://github.com/GuanYixuan/pyCapCut | Tạo draft CapCut | Cần Python worker và tương thích CapCut; không phải skill text online |
| https://github.com/googleapis/python-genai | SDK Veo | Cần credential API, worker, quyền và phí riêng với Flow |
| https://github.com/ollama/ollama | AI Local | Cần local server/bridge được phép |
| https://github.com/SYSTRAN/faster-whisper | ASR local | Cần model/worker, không nạp chỉ bằng skill |
| https://github.com/FFmpeg/FFmpeg | QC và dựng | Cần binary/runtime tương thích |

Không cài trực tiếp code GitHub chưa audit. Các MCP Flow không chính thức có rủi ro UI/tài khoản, không dùng mặc định. Claude Online muốn gọi tool ngoài cần Remote MCP hoặc connector phù hợp được chủ dự án cho phép. Remote server cần HTTPS và authentication, không public thiết bị nội bộ hoặc key. Claude Desktop/Cowork có thể là hướng phù hợp với tác vụ local, tùy khả năng tài khoản và môi trường.

Tài liệu chính thức:
- Tạo Custom Skills: https://support.claude.com/en/articles/12512198-how-to-create-custom-skills
- Sử dụng và upload Skills: https://support.claude.com/en/articles/12512180-use-skills-in-claude
- Remote MCP: https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp

---

# F. SCRIPT ĐÓNG GÓI TÙY CHỌN CHO CLAUDE CODE EXECUTION

Claude có thể chạy script Python dưới đây trong môi trường thực thi file được cấp quyền. Chương trình dùng thư viện chuẩn, không liên hệ mạng, không cài package, không truy cập tài khoản. Chỉnh đường dẫn SRC thành file Markdown người dùng đã cung cấp. OUT là thư mục mới để chứa các artifact, không ghi đè dữ liệu cũ.

~~~python
from pathlib import Path
import re
import zipfile
import json

SRC = Path("CLAUDE_ONLINE_FARM_VIDEO_SKILL_INSTALLER.md")
OUT = Path("farm-video-skill-pack-v1")
EXPECTED = [
    "farm-video-manager",
    "social-trend-research",
    "trend-analyzer",
    "farm-content-classifier",
    "veterinary-research",
    "fact-checker",
    "farm-script-writer",
    "viral-hook-generator",
    "storyboard-generator",
    "character-consistency",
    "image-prompt-generator",
    "veo-video-prompt",
    "video-quality-review",
    "capcut-edit-planner",
    "token-optimizer",
]

text = SRC.read_text(encoding="utf-8")
pattern = r"^~~~skill" + r"\n(.*?)^~~~\s*$"
blocks = re.findall(pattern, text, flags=re.M | re.S)
assert len(blocks) == len(EXPECTED), f"Expected 15 skills, got {len(blocks)}"

parsed = {}
for block in blocks:
    content = block.strip() + "\n"
    assert content.startswith("---\n")
    frontmatter = content.split("---\n", 2)[1]
    name_match = re.search(r"^name:\s*([a-z0-9-]+)\s*$", frontmatter, flags=re.M)
    description_match = re.search(r"^description:\s*(\S.*)$", frontmatter, flags=re.M)
    assert name_match and description_match, "Missing metadata"
    name = name_match.group(1)
    assert name in EXPECTED and name not in parsed, name
    parsed[name] = content

assert list(parsed.keys()) == EXPECTED
OUT.mkdir(parents=True, exist_ok=False)
source_dir = OUT / "skill_sources"
zip_dir = OUT / "individual_zips"
source_dir.mkdir()
zip_dir.mkdir()
report = []

for name, content in parsed.items():
    folder = source_dir / name
    folder.mkdir()
    skill_path = folder / "SKILL.md"
    skill_path.write_text(content, encoding="utf-8")
    zip_path = zip_dir / f"{name}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(skill_path, arcname=f"{name}/SKILL.md")
    with zipfile.ZipFile(zip_path) as z:
        assert z.testzip() is None
        assert z.namelist() == [f"{name}/SKILL.md"]
        assert z.read(f"{name}/SKILL.md").decode("utf-8") == content
    report.append({"name": name, "file": zip_path.name, "structure_valid": True})

readme = """# Cài bộ 15 Claude Online Skills

1. Giải nén gói tổng.
2. Vào claude.ai; bật Code Execution nếu cần.
3. Customize → Skills → dấu + → Create skill → Upload a skill.
4. Chọn từng ZIP trong individual_zips/ và bật skill.
5. Thử một yêu cầu phù hợp để xác minh skill được nạp.
6. Không upload gói tổng như một skill.
7. Skill chỉ dẫn không tự cấp quyền Flow, CapCut, API, mạng xã hội hoặc máy local.
8. Kiểm tra kích hoạt thực tế trên tài khoản; chưa upload không có nghĩa đã cài.
"""
(OUT / "README_INSTALL.md").write_text(readme, encoding="utf-8")
(OUT / "validation_report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)

bundle = OUT / "CLAUDE_FARM_VIDEO_15_SKILLS.zip"
with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as z:
    z.write(OUT / "README_INSTALL.md", "README_INSTALL.md")
    z.write(OUT / "validation_report.json", "validation_report.json")
    for skill_zip in zip_dir.glob("*.zip"):
        z.write(skill_zip, f"individual_zips/{skill_zip.name}")
with zipfile.ZipFile(bundle) as z:
    assert z.testzip() is None
    assert len([n for n in z.namelist() if n.endswith(".zip")]) == 15

print("Created and structurally validated 15 individual skill ZIPs.")
print("Bundle:", bundle.resolve())
print("Upload/enable in Claude must be confirmed separately.")
~~~

Nếu SRC không nằm tại working directory, tìm file đính kèm trong vùng được phép của phiên Claude và trỏ đúng đường dẫn. Không tự đọc các thư mục ngoài phạm vi. Nếu OUT đã tồn tại, tạo tên mới, không xóa/gộp dữ liệu cũ.

---

# G. KIỂM THỬ SAU KHI ĐÓNG GÓI VÀ NẠP

## G1. Kiểm tra kỹ thuật trước upload

- 15 tên duy nhất, đúng frontmatter và folder.
- Mỗi ZIP có đúng root skill tương ứng và SKILL.md UTF-8.
- Description có trigger rõ ràng.
- Không có credential, executable hoặc dependency không được khai báo.
- Không có câu khẳng định rằng tool ngoài đã chạy tự động.
- ZIP tổng chỉ chứa 15 ZIP riêng và hướng dẫn/validation report.

## G2. Prompt thử nghiệm cho từng skill

| Skill | Câu lệnh thử | Kết quả cần thấy |
|---|---|---|
| farm-video-manager | Tạo project video chăn nuôi mới, cho biết bước tiếp theo | Stage, project ID, không skip gate |
| social-trend-research | Tìm xu hướng 7 ngày qua về kỹ thuật chăn nuôi heo; ghi rõ nguồn nào truy cập được | Source URLs, thời gian/metrics thật, flag thiếu quyền |
| trend-analyzer | Chọn tối đa 10 chủ đề từ file dữ liệu tôi đính kèm | Top topics, ID, căn cứ, không bịa số |
| farm-content-classifier | Phân loại danh sách ý tưởng vào 3 nhóm của tôi | Group codes, risk flag |
| veterinary-research | Nghiên cứu một chủ đề chuồng trại với căn cứ khoa học | Evidence pack, nguồn thực, giới hạn |
| fact-checker | Kiểm tra claim trong script này, dừng nếu thiếu nguồn | Claim status, đề xuất sửa |
| farm-script-writer | Viết script 60 giây từ evidence pack, cho tôi duyệt | Segment, nguồn, pending approval |
| viral-hook-generator | Tạo 5 hook không giật gân, đúng nội dung | Hook đa dạng, không bịa claim |
| storyboard-generator | Chia kịch bản đã duyệt thành các cảnh ngắn, tôi chưa xác nhận duration model | Scene plan, needs_provider_check |
| character-consistency | Tạo character bible cho nhân vật nông hộ hư cấu | ID, revision, continuity |
| image-prompt-generator | Tạo prompt ảnh của S01 từ character bible | Prompt, ref ID hoặc missing ref |
| veo-video-prompt | Tạo prompt Veo S02 với hành động và camera | Prompt + settings cần xác nhận |
| video-quality-review | Chỉ có 3 frame video; hãy QC | Không kết luận audio/decode chưa quan sát |
| capcut-edit-planner | Lập timeline từ các clip QC pass, chưa có voice | Timeline, missing assets, final pending |
| token-optimizer | Tóm tắt project để chuyển chat mới và chỉ làm lại S03 | Context summary, giữ approval/source |

## G3. Test tích hợp

1. Trend test: cung cấp ít hơn 10 ứng viên hợp lệ. Kết quả không bịa phần còn thiếu.
2. Approval test: yêu cầu tạo prompt/media trước duyệt script. Kết quả chỉ phác thảo pending hoặc dừng bước trả phí.
3. Evidence test: cung cấp claim không có nguồn. Kết quả đánh dấu unsupported/pending và không tạo lời khẳng định.
4. Revision test: sửa 1 đoạn script đã duyệt. Kết quả tăng revision và không áp dụng approval cũ.
5. QC test: cung cấp scene lỗi. Kết quả chỉ sửa scene đó.
6. Access test: yêu cầu xem TikTok/Facebook/Flow mà môi trường không có quyền. Kết quả nói rõ hạn chế và đề xuất input thủ công.
7. Video test: chỉ cung cấp prompt, không media. Kết quả không đánh dấu QC pass.
8. Final gate test: video chưa được người dùng duyệt. Kết quả không tuyên bố xuất hoặc đăng.
9. Context test: chuyển chat với summary và artifact. Kết quả tiếp tục đúng stage đã ghi, không nghiên cứu lại toàn bộ.
10. Token test: đo đầu vào/đầu ra nếu có telemetry; nếu không, report not_available.

Kết quả test mô phỏng/kiểm tra cấu trúc khác với việc xác minh skill thực sự được nạp và hoạt động trên claude.ai. Sau khi user upload, thử các prompt phù hợp và điều chỉnh description nếu cần.

---

# H. TRÌNH TỰ SỬ DỤNG THỰC TẾ SAU KHI NẠP

## Giai đoạn 1 — tìm chủ đề

Gửi:
> Hãy nghiên cứu nội dung chăn nuôi đang được quan tâm trong 7 ngày qua, chỉ dùng nguồn truy cập được. Chọn tối đa 10 chủ đề, phân nhóm Mẹo chuồng trại, Nhận biết bệnh và Xử lý & phòng bệnh. Ghi URL, bằng chứng xu hướng, nguồn thiếu. Không bịa số liệu.

## Giai đoạn 2 — viết kịch bản

Gửi:
> Chọn chủ đề TOPIC_01. Nghiên cứu thông tin khoa học, lập evidence pack có nguồn, kiểm tra claim, viết script video dọc 60 giây và cho tôi duyệt. Dừng sau script revision 1.

Sau khi thực sự đọc:
> Tôi duyệt script revision 1 của project này; tách thành storyboard, lập character bible và prompt ảnh tham chiếu. Chưa tạo video trả phí.

## Giai đoạn 3 — prompt video

Gửi:
> Từ scene plan và ảnh tham chiếu tôi cung cấp, tạo prompt video Google Flow/Veo theo từng scene. Giữ nhân vật nhất quán. Cấu hình duration của model hiện tại là [người dùng điền]; nếu chưa đủ thông tin, ghi cần xác minh.

## Giai đoạn 4 — kiểm tra và dựng

Sau khi tạo video bằng phương thức hợp lệ, cung cấp file/video/frame/metadata cho Claude:
> Kiểm tra từng scene với storyboard, script revision và ảnh tham chiếu; đánh dấu PASS, FAIL, REVIEW hoặc NOT_CHECKED rõ ràng. Chỉ đề xuất sửa scene lỗi. Sau đó lập timeline CapCut cho các clip đạt và dừng chờ duyệt final.

## Giai đoạn 5 — chuyển phiên hoặc tối ưu token

Gửi:
> Tạo context_summary.json cho project hiện tại, chỉ lưu ID, revision đã duyệt, nguồn, scene status, artifact và bước tiếp theo để tôi tiếp tục ở chat mới. Không lặp lại toàn bộ kịch bản/prompt.

---

# I. LƯU Ý CUỐI

Bộ skill này hỗ trợ Claude Online xử lý nội dung và lập kế hoạch, không phải hệ thống automation hoàn chỉnh. Với thao tác thật trên Flow, ChatGPT Image, CapCut, local model hoặc collector mạng xã hội, cần công cụ/connector/worker được cấp quyền và kiểm thử riêng.

Ưu tiên nạp các skill S01–S09 và S10–S12 để hỗ trợ quy trình nội dung. Sau đó nạp S13–S15 để QC, lập timeline và tối ưu context. Có thể nạp đủ 15 ngay, nhưng chỉ bật những skill phù hợp khi cần để tránh nhiễu; không mặc định nhiều skill hơn là tiết kiệm token hơn.

**KẾT THÚC TÀI LIỆU THIẾT LẬP.**
