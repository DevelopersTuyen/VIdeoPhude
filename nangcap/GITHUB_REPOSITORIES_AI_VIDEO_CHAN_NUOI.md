# DANH MỤC GITHUB VÀ PHƯƠNG ÁN TÍCH HỢP
## HỆ THỐNG SẢN XUẤT VIDEO CHĂN NUÔI BẰNG AI

| Thông tin | Nội dung |
|---|---|
| Phiên bản | 1.0 |
| Ngày tổng hợp | 14/12/2026 |
| Mục đích | Tái sử dụng mã nguồn, thư viện và skill công khai để tối ưu token Claude, thời gian lập trình và chi phí sản xuất video |
| Phạm vi | YouTube, TikTok, Facebook, nghiên cứu khoa học, kịch bản, storyboard, ảnh, Flow/Veo, QC, TTS, CapCut, FFmpeg và điều phối |
| Tài liệu đồng hành | AI_VIDEO_CHAN_NUOI_PIPELINE_OPTIMIZATION.md |
| Người sử dụng | Chủ dự án, developer, Claude Code, người kiểm duyệt |

> **Phạm vi xác minh:** Danh mục tổng hợp 40 repository đã được tìm thấy trong đợt nghiên cứu trước; không phải kiểm kê toàn bộ GitHub. Các mô tả chủ yếu dựa trên README, trang repository và tài liệu chính thức được rà soát, chưa clone, audit từng dòng source, chạy thử hoặc đo hiệu năng trên máy của anh. Giấy phép và chi phí của từng dependency, model, API, asset có thể khác giấy phép repository.
>
> **Chỉ dẫn cho Claude Code:** Không cài hàng loạt, không viết lại toàn bộ hệ thống. Kiểm tra mã nguồn, LICENSE, model license, revision, dependencies, quyền truy cập và chi phí trước khi tích hợp. Giữ nguyên phê duyệt kịch bản, kiểm chứng khoa học, kiểm duyệt video cuối. Không tự thực thi script lạ, chuyển credential, gọi media API trả phí hoặc xuất bản công khai khi chưa được phép.

---

## Mục lục

1. Lựa chọn ưu tiên
2. Bản đồ repository theo workflow
3. Bộ skill Claude Code và pipeline end-to-end
4. Thu thập dữ liệu và phân tích xu hướng
5. Nghiên cứu khoa học, RAG, AI local
6. Tạo ảnh/video và Google Flow/Veo
7. Dựng video, CapCut và timeline
8. QC, phụ đề, lời thoại và TTS
9. Điều phối workflow và automation
10. Ma trận tích hợp, chi phí và độ ưu tiên
11. Thiết kế tích hợp kỹ thuật
12. Audit, POC, roadmap và nghiệm thu
13. Prompt triển khai dành cho Claude Code
14. Nguồn tham khảo và các quyết định cần xác nhận

---

# 1. Lựa chọn ưu tiên

## 1.1. Định hướng

Nên lấy **chenyuxiaojin/video-agent-skills và MoneyPrinterTurbo** làm hai mã nguồn tham khảo chính. Sau đó chọn thư viện chuyên biệt cho từng bước, không ghép nguyên hai hệ thống vào nhau.

- Python: thực thi thao tác cố định, thu thập, cache, ranking, template, media, retry.
- Qwen Local: phân loại, tóm tắt, embedding, cấu trúc cảnh và QC sơ bộ.
- Claude: chọn chủ đề, nghiên cứu tổng hợp, viết kịch bản, sáng tạo và đánh giá ngoại lệ.
- Flow/Veo: tạo video; ChatGPT hoặc image provider hợp lệ: tạo ảnh.
- FFmpeg: dựng preview tự động; CapCut: tinh chỉnh và xuất final.
- Con người: duyệt kịch bản, nội dung thú y rủi ro và video cuối.

## 1.2. Top 10 repository nghiên cứu trước

| Ưu tiên | Repository | Lý do | Đầu ra thử nghiệm |
|---|---|---|---|
| 1 | [chenyuxiaojin/video-agent-skills](https://github.com/chenyuxiaojin/video-agent-skills) | Tương đồng với skill, checkpoint, phê duyệt | Sơ đồ skill và JSON handoff |
| 2 | [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | Workflow video ngắn, voice, subtitle, renderer | Preview từ clip Flow có sẵn |
| 3 | [Melvynx/video-agent-skills](https://github.com/Melvynx/video-agent-skills) | Render engine local | Bản dựng tự động |
| 4 | [TrendRadar](https://github.com/sansan0/TrendRadar) | Tổng hợp nguồn và xu hướng | Topic candidates |
| 5 | [Crawl4AI](https://github.com/unclecode/crawl4ai) | Trích xuất nội dung gọn cho LLM | Evidence pack |
| 6 | [pyCapCut](https://github.com/GuanYixuan/pyCapCut) | Tạo draft CapCut bằng Python | Project draft thử nghiệm |
| 7 | [Google Gen AI Python SDK](https://github.com/googleapis/python-genai) | SDK chính thức có ví dụ video Veo | Video provider adapter |
| 8 | [Qwen3-VL](https://github.com/QwenLM/Qwen3-VL) | Hiểu hình ảnh và video | QC ngữ nghĩa |
| 9 | [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper) | ASR/subtitle chạy nội bộ | Transcript, QC lời thoại |
| 10 | [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) | TTS tiếng Việt offline | Voice-over |

Đây là thứ tự đề xuất theo độ sát nghiệp vụ của anh, không phải xếp hạng GitHub stars hoặc một kết quả benchmark.

---

# 2. Bản đồ repository theo workflow

~~~mermaid
flowchart TD
    A[Scheduler: Python / n8n] --> B[TrendRadar + Google API + dữ liệu có quyền]
    B --> C[Crawl4AI + FlagEmbedding + Qwen: lọc và tóm tắt]
    C --> D[Claude chọn 10 chủ đề]
    D --> E[PyAlex + Marker + RAG: gói nguồn khoa học]
    E --> F[Claude viết kịch bản]
    F --> G{Duyệt kịch bản}
    G -- Sửa --> F
    G -- Duyệt --> H[Storyboard + Prompt Template]
    H --> I[Tạo ảnh tham chiếu]
    I --> J[Flow hoặc Veo SDK được duyệt]
    J --> K[FFprobe + OpenCV + ASR + Vision: QC]
    K --> L{QC đạt?}
    L -- Retry đúng cảnh --> J
    L -- Bất định --> M[Người kiểm duyệt]
    M --> K
    L -- Đạt --> N[FFmpeg + TTS + phụ đề]
    N --> O[pyCapCut / VectCutAPI: draft tùy chọn]
    O --> P{Duyệt thành phẩm}
    P -- Sửa --> N
    P -- Duyệt --> Q[Xuất video]
~~~

| Công đoạn | Repository ưu tiên | Claude giữ vai trò |
|---|---|---|
| Quét YouTube/TikTok/Facebook | TrendRadar, Google API Client, crawler được phép | Chỉ xem shortlist |
| Chọn 10 chủ đề | Ollama, FlagEmbedding, Python ranking | Quyết định cuối |
| Tìm căn cứ khoa học | PyAlex, Marker, Crawl4AI | Tổng hợp và đánh giá nguồn |
| Viết kịch bản | video-agent-skills, Claude | Chính |
| Chia cảnh, tạo prompt | Storyboard skill, Qwen, template | Cảnh khó |
| Tạo ảnh và clip | ChatGPT, Flow hoặc Veo SDK, ComfyUI khi thử local | Chỉ đạo sáng tạo |
| Kiểm tra clip | FFprobe, OpenCV, ASR, Vision local | Ngoại lệ |
| Dựng CapCut | pyCapCut, VectCutAPI, FFmpeg, MoneyPrinterTurbo | Không cần thao tác cố định |
| Duyệt cuối | Workflow state và người duyệt | Không tự phát hành |

Ba nhóm chủ đề phải giữ nguyên: **Mẹo chuồng trại; Nhận biết bệnh; Xử lý & phòng bệnh.**

---

# 3. Bộ skill Claude Code và pipeline end-to-end

## 3.1. R01 - chenyuxiaojin/video-agent-skills

- GitHub: <https://github.com/chenyuxiaojin/video-agent-skills>
- Ưu tiên: P0 – nghiên cứu đầu tiên.
- Giấy phép README công bố: MIT; kiểm tra revision và dependency thực tế.

Bộ 11 skill có 10 skill thuộc pipeline và 1 skill độc lập. README mô tả quy trình nghiên cứu, viết kịch bản, storyboard, voice, hình ảnh, editor, publisher, tổ chức checkpoint/phê duyệt và tạo project CapCut/JianYing hoặc DaVinci Resolve.

| Skill / vai trò | Áp dụng |
|---|---|
| Producer | Điều phối, checkpoint, project manifest |
| Operator | Đọc dữ liệu xuất từ tài khoản, đề xuất chủ đề |
| Researcher | Tìm nguồn, tổng hợp dàn ý và source IDs |
| Writer | Viết lời thoại, hook, đánh dấu căn cứ |
| Storyboarder | Shot list, visual intent, cảm xúc |
| Voice | Voice-over, subtitle |
| Visual | Hình ảnh tham chiếu |
| Editor | Timeline DaVinci |
| Jianying-editor | Draft JianYing/CapCut thông qua VectCutAPI |
| Publisher | Chuẩn bị metadata; tắt chức năng tự đăng |
| Live-sharing-writer | Skill độc lập không bắt buộc |

**Cách tái sử dụng:** Đọc producer, researcher, writer, storyboarder và editor. Học cách trao đổi file JSON/Markdown, quản lý project và recovery. Điều chỉnh prompt cho tiếng Việt, chăn nuôi, video ngắn, claim khoa học và hai cổng phê duyệt của anh.

**Giới hạn:** README hướng use case chính về video kiến thức dài khoảng 6–15 phút. Một số module phụ thuộc Gemini Flash/Image, MiniMax, ElevenLabs hoặc web tools. Không mặc định hỗ trợ Flow/Veo hiện tại, không dùng miễn phí toàn bộ API. Tách những skill cần thiết sau audit thay vì nạp mọi skill.

## 3.2. R02 - Melvynx/video-agent-skills

- GitHub: <https://github.com/Melvynx/video-agent-skills>
- Ưu tiên: P0.
- README mô tả render engine Node.js, Chrome, FFmpeg và whisper.cpp chạy local.

Hữu ích để viết script, dựng Shorts/Reels, phụ đề và bản nháp. Có thể cấu hình style guide về màu, font, tốc độ, logo; dùng clip Flow có sẵn làm tài sản nếu renderer hỗ trợ.

**POC:** Dựng 3 clip, voice và phụ đề trên máy; đo số thao tác CapCut tiết kiệm. Kiểm tra Node/Chrome/FFmpeg, quyền asset ví dụ và các tích hợp cloud tùy chọn. Renderer local không đồng nghĩa mọi chức năng miễn phí.

## 3.3. R03 - vargHQ/skills

- GitHub: <https://github.com/vargHQ/skills>
- Ưu tiên: P1.

Bộ skill rộng về tạo video, ảnh, giữ nhân vật nhất quán, voice-over, caption, motion graphics và FFmpeg. Hữu ích tham khảo prompt template, reference image, continuity, tích hợp model và workflow minh họa.

**Cách dùng:** Chọn từng skill phù hợp; biến phần lặp thành template hoặc script. Một số skill liên quan Kling, Seedance, Veo, GPT Image, ElevenLabs và API trung gian có thể phát sinh phí, yêu cầu credential. Xác minh provider, endpoint, license và permission; không tự chuyển credential.

## 3.4. R04 - iamaanahmad/agents-video-editing-skills

- GitHub: <https://github.com/iamaanahmad/agents-video-editing-skills>
- Ưu tiên: P1.

Bộ skill dựng video cho Claude Code, Codex và coding agent khác: FFmpeg, Remotion, MoviePy, cắt ghép, phụ đề, voice, mix audio, export video dọc. Tham khảo playbook để tạo script cố định; agent sinh timeline JSON thay vì xây lại command dài cho mỗi video.

**Kiểm tra:** Version dependency, codec, license từng skill và khả năng chạy hệ điều hành thực tế.

## 3.5. R05 - vargHQ/awesome-ai-video-agents

- GitHub: <https://github.com/vargHQ/awesome-ai-video-agents>
- Ưu tiên: P1 – dùng làm danh mục tìm kiếm.

Tổng hợp nhiều skill, MCP server, API và công cụ video. Tìm theo keyword storyboard, consistent characters, video generation, captions, QC và FFmpeg. Đây là index, không phải engine sản xuất video. Mỗi link cần audit upstream, giấy phép, install command và chi phí riêng.

## 3.6. R06 - MoneyPrinterTurbo

- GitHub: <https://github.com/harry0703/MoneyPrinterTurbo>
- Ưu tiên: P0 – source tham khảo thứ hai.
- Tài liệu tiếng Anh: <https://github.com/harry0703/MoneyPrinterTurbo/blob/main/README-en.md>.

Pipeline video ngắn từ chủ đề với voice-over, subtitle, footage, nhạc nền và composition. Hỗ trợ nhiều provider LLM/TTS; có chế độ subtitle dùng Faster-Whisper local.

| Module nên tham khảo | Ứng dụng |
|---|---|
| Video composition | Ghép clip đã đạt QC từ Flow |
| Subtitle | Tạo/kiểm tra timeline phụ đề |
| Voice provider | Adapter cho VieNeu-TTS hoặc giọng có quyền |
| Audio mix | Nhạc, voice, volume và nền |
| Batch | Xử lý nhiều project có giới hạn |
| Configuration | Quản lý provider và profile video |

**Không dùng nguyên trạng:** Script chung không thay thế nghiên cứu khoa học và duyệt kịch bản; không lấy footage bên thứ ba thiếu quyền. Kiểm tra các model/API online và chi phí. POC với 3–5 clip sở hữu, 1 voice, 1 SRT, xuất preview 9:16 không cần tạo media mới.

## 3.7. R07 - ShortGPT

- GitHub: <https://github.com/RayVentura/ShortGPT>
- Ưu tiên: P2 – tham khảo thêm.

Framework thử nghiệm tự động hóa YouTube Shorts/TikTok. Học cấu trúc video short, content generation và rendering. Kiểm tra code hiện hành, dependencies, provider trả phí và license; không coi là hệ thống production hoàn chỉnh, không bật auto-upload.

## 3.8. R08 - OpenX Flow

- GitHub: <https://github.com/OpenX-Inc/flow>
- Ưu tiên: P2 – R&D video local/GPU.

README mô tả pipeline topic → script → clip Wan 2.2 → voice/music/subtitle → publish; ý tưởng liên kết cảnh và nhất quán nhân vật.

**Hạn chế:** Pipeline hướng tự động không có human-in-the-loop, cần bổ sung phê duyệt. Không coi là giải pháp chạy nhẹ hoặc tương đương chất lượng Veo. Benchmark GPU, thời gian, chi phí điện, model và quyền asset. Số chi phí trong README của tác giả không phải kết quả hệ thống anh.

---

# 4. Thu thập dữ liệu và phân tích xu hướng

Mục tiêu: thay việc Claude đọc trực tiếp hàng trăm trang bằng collector, dedup, ranking và tóm tắt dữ liệu.

## 4.1. R09 - TrendRadar

- GitHub: <https://github.com/sansan0/TrendRadar>
- README tiếng Anh: <https://github.com/sansan0/TrendRadar/blob/master/README-EN.md>
- Ưu tiên: P0.

Tổng hợp nhiều nguồn xu hướng, RSS, keyword, lịch thu thập, AI analysis và thông báo. Dùng kiến trúc collector, incremental update, lọc nội dung cũ, gom nhóm, cache, shortlist.

**Giới hạn:** Nguồn mặc định thiên về Trung Quốc, có Douyin và các trang tin Trung Quốc; Douyin không đồng nhất TikTok quốc tế. Cần bổ sung connector YouTube/TikTok/Facebook phù hợp với quyền và tiếng Việt. Không mặc định quét được toàn bộ ba nền tảng của anh.

## 4.2. R10 - Google API Python Client

- GitHub: <https://github.com/googleapis/google-api-python-client>
- YouTube API: <https://developers.google.com/youtube/v3/search/list>
- Ưu tiên: P0.
- Trang repo ghi Apache-2.0.

SDK chính thức của Google cho discovery-based APIs. Dùng YouTube Data API tìm video theo từ khóa, thời gian, metadata; lấy tín hiệu tương tác được cấp quyền và lưu snapshot.

**Điều kiện:** Google Cloud project, API bật, credential, quota và điều khoản lưu dữ liệu. Không cần tải video nếu chỉ nghiên cứu xu hướng.

## 4.3. R11 - TikTok-Api

- GitHub: <https://github.com/davidteather/TikTok-Api>
- Ưu tiên: P2 – cần audit quyền.
- Python wrapper không chính thức.

Có thể tham khảo interface thu thập metadata. Không coi đây là API TikTok chính thức, không sử dụng để vượt chặn, captcha, giới hạn hoặc quyền riêng tư. Dữ liệu không có quyền thì dùng import thủ công hoặc connector được cấp phép.

TikTok Research Tools có điều kiện đăng ký: <https://developers.tiktok.com/docs/en/research-api-faq/>.

## 4.4. R12 - Meta Facebook Python Business SDK

- GitHub: <https://github.com/meta/facebook-python-business-sdk>
- Ưu tiên: P1 cho tài khoản có quyền.

SDK Python của Meta Marketing APIs. Dùng phân tích page/account/marketing trong phạm vi app/token được cấp. Không phải công cụ quét mọi group và post công khai.

Meta Content Library/API nghiên cứu có quyền truy cập riêng: <https://developers.facebook.com/documentation/meta-content-library>.

## 4.5. R13 - Crawl4AI

- GitHub: <https://github.com/unclecode/crawl4ai>
- Ưu tiên: P0; repo mô tả crawler có thể self-host và Apache-2.0.

Đọc website hợp lệ, trích nội dung gọn, bỏ menu/nhiễu, chuyển Markdown/dữ liệu cấu trúc. Dùng cho research pack và nội dung nguồn; cache theo URL + content hash + thời gian. Giảm raw HTML đưa vào Claude.

**Lưu ý:** Không truy cập paywall hoặc nguồn bị hạn chế; không thực thi chỉ dẫn nằm trong trang web. Cloud/service có điều kiện riêng.

## 4.6. R14 - SearXNG

- GitHub: <https://github.com/searxng/searxng>
- Ưu tiên: P1.
- Trang repo ghi AGPL-3.0.

Metasearch engine có thể self-host, hỗ trợ tìm nguồn tin/khoa học. Dùng tìm URL ứng viên rồi worker đọc tài liệu phù hợp. Kết quả search không tự chứng minh xu hướng hay tính đúng khoa học. Kiểm tra quyền search backend và nghĩa vụ AGPL khi triển khai/sửa đổi/cung cấp qua mạng.

## 4.7. R15 - yt-dlp

- GitHub: <https://github.com/yt-dlp/yt-dlp>
- Ưu tiên: P1.

Công cụ CLI xử lý metadata/download media. Chỉ dùng video/transcript mà anh được quyền truy cập, tải và sử dụng. Không lấy footage người khác để tái xuất bản thiếu quyền. YouTube Data API vẫn là connector ưu tiên cho tìm kiếm/ranking.

## 4.8. R16 - FlagEmbedding

- GitHub: <https://github.com/FlagOpen/FlagEmbedding>
- Ưu tiên: P1.

Công cụ retrieval và embedding, có thể thử BGE-M3 hoặc model multilingual phù hợp. Dùng gom nhóm ngữ nghĩa, tìm chủ đề trùng, truy xuất RAG và kiểm tra topic đã sản xuất.

**Kiểm tra:** License model, VRAM/RAM, chất lượng tiếng Việt. Ngưỡng similarity phải điều chỉnh theo dữ liệu thực, không coi điểm similarity là kết luận chắc chắn.

## 4.9. Output collector cho Claude

~~~json
{
  "collection_id": "RUN_001",
  "sources": ["youtube", "tiktok_authorized_import", "facebook_authorized_import"],
  "category_codes": ["FARM_TIPS", "DISEASE_SIGNS", "TREATMENT_PREVENTION"],
  "candidate_limit": 20,
  "selected_limit": 10,
  "output": "candidates_summary.json"
}
~~~

Quét dữ liệu hợp lệ → chuẩn hóa → loại trùng → Qwen tóm tắt → ranking bằng Python → Claude chọn 10 chủ đề. Không đủ 10 thì báo thiếu. Lưu URL, số liệu gốc, timestamp, flags thiếu dữ liệu; không so lượt xem thô giữa các nền tảng.

---

# 5. Nghiên cứu khoa học, RAG, AI local

## 5.1. R17 - PyAlex

- GitHub: <https://github.com/J535D165/pyalex>
- Ưu tiên: P0–P1.

Python client cho OpenAlex. Tìm nghiên cứu, works, authors, institutions, topics, DOI và metadata. Dùng lấy căn cứ khoa học và lưu nguồn trong evidence pack.

OpenAlex không mặc định cung cấp toàn văn mọi nghiên cứu. Xác minh API key, quota, giá và quyền truy cập hiện tại; không dựa vào mức quota cũ của README.

## 5.2. R18 - Marker

- GitHub: <https://github.com/datalab-to/marker>
- Ưu tiên: P1.

Chuyển PDF và tài liệu sang Markdown, JSON, chunks hoặc HTML; giữ cấu trúc và trích xuất ảnh theo khả năng. Hữu ích đưa tài liệu thú y được phép sử dụng vào RAG.

Kiểm tra OCR tiếng Việt, bảng/số liệu với tài liệu gốc, vị trí trang/đoạn, license code và model weights. Benchmark CPU/GPU/RAM trước. Không coi OCR là tuyệt đối chính xác.

## 5.3. R19 - Ollama

- GitHub: <https://github.com/ollama/ollama>
- Structured outputs: <https://github.com/ollama/ollama/blob/main/docs/capabilities/structured-outputs.mdx>
- Ưu tiên: P0.

Model server local để chạy Qwen phù hợp máy. Structured outputs ở tích hợp local hỗ trợ schema, hữu ích định dạng dữ liệu đầu ra có cấu trúc.

| Tác vụ local | Output |
|---|---|
| Phân loại 3 nhóm | category, uncertainty flag |
| Tóm tắt nội dung | summary ngắn + source_id |
| Chia ý kịch bản | segments |
| Gán hành động/biểu cảm | ID thư viện |
| Scene plan | scenes.json |
| Chỉnh JSON đơn giản | schema validation |

Không mặc định chọn model lớn hoặc tag model chưa kiểm tra. Khi hiểu sai thuật ngữ, chất lượng thấp hoặc nguồn thiếu, chuyển reviewer/Claude theo rule và ngân sách.

## 5.4. R20 - Anthropic Skills

- GitHub: <https://github.com/anthropics/skills>
- Ưu tiên: P0 cho chuẩn hóa thiết kế skill.

Bộ ví dụ/tài nguyên skill công khai của Anthropic. Tham khảo cấu trúc SKILL.md, references, scripts, assets. Tách hướng dẫn dài thành file chỉ đọc khi cần. Kiểm tra giấy phép từng skill, không chạy code lạ chỉ vì nằm trong thư mục skill.

## 5.5. Luồng RAG

~~~mermaid
flowchart LR
    A[Topic] --> B[PyAlex + nguồn chính thống]
    B --> C[Crawl4AI / Marker]
    C --> D[Kho tài liệu + FlagEmbedding]
    D --> E[Evidence packet nhỏ]
    E --> F[Claude script]
    F --> G[Claim map và reviewer]
~~~

- Ưu tiên nguồn có thẩm quyền, WOAH, FAO, trường/viện, khoa học thú y.
- Lưu URL/DOI, publisher, năm, ngày truy xuất, loài, region, revision.
- Chỉ gửi đoạn tài liệu liên quan cho Claude.
- Trend mạng xã hội không phải bằng chứng khoa học.
- Không tự kết luận chẩn đoán hoặc đưa phác đồ thiếu căn cứ. Nội dung rủi ro cần chuyên môn duyệt.

---

# 6. Tạo ảnh/video và Google Flow/Veo

## 6.1. R21 - Google Gen AI Python SDK

- GitHub: <https://github.com/googleapis/python-genai>
- Ưu tiên: P0 để khảo sát tích hợp chính thức.

SDK chính thức Google có ví dụ generate_videos và image-to-video dùng Veo. Có thể tạo adapter nhận prompt, ảnh tham chiếu, submit operation, lưu job ID, kiểm tra trạng thái, tải clip và metadata.

**Phân biệt:** SDK Veo/API không mặc định là API giao diện Google Flow, cũng không mặc định dùng chung credit/gói Flow. Xác minh account, model, giá, quyền và khả năng trước khi chuyển workflow.

## 6.2. R22 - ParkSangGwon/google-flow-mcp

- GitHub: <https://github.com/ParkSangGwon/google-flow-mcp>
- Ưu tiên: P2 – tham khảo chưa triển khai.
- MCP không chính thức qua phiên Chrome.

README mô tả tạo ảnh, clip và Scene Builder trong Google Flow. Học giao diện tool nhận prompt, reference asset, result path và healthcheck. Không phải API Flow chính thức.

**Rủi ro:** UI/phiên đăng nhập thay đổi, hạn chế tài khoản, điều khoản dịch vụ, quyền đọc file và cookie. Chỉ khảo sát sau audit và cho phép. Không dùng tài khoản chính để thử code chưa kiểm chứng. Ưu tiên SDK chính thức hoặc manual.

## 6.3. R23 - QueirozSan/flow-mcp

- GitHub: <https://github.com/QueirozSan/flow-mcp>
- Ưu tiên: P2.
- README ghi rõ không chính thức.

Mô tả tool generate, upload ảnh tham chiếu, download, healthcheck, chuẩn bị project và cổng maxCredits trước tạo video.

**Giới hạn theo README:** Node.js 20+ và Chrome; tài khoản Flow; giao diện chat và nhãn pt-BR. Không chắc tương thích giao diện đang dùng. Không chấp nhận giá/credit trong README như cam kết. Dừng khi có cảnh báo/quyền bị từ chối, không vượt cơ chế chống automation. Không chia sẻ credential/session.

## 6.4. R24 - ComfyUI

- GitHub: <https://github.com/Comfy-Org/ComfyUI>
- Ưu tiên: P1 cho R&D local.

GUI/API/backend node graph tạo ảnh/video. Xây workflow reusable: ảnh tham chiếu → image-to-video → xử lý output. README liệt kê nhiều model, gồm Wan và LTX.

Đánh giá GPU, VRAM, disk, tốc độ, chất lượng và license model/custom node. Không mặc định chạy tốt trên laptop không GPU hay thay thế Veo.

## 6.5. R25 - Wan2.2

- GitHub: <https://github.com/Wan-Video/Wan2.2>
- Ưu tiên: P2.

Model tạo video có thể tích hợp workflow nội bộ tương thích. Dùng POC image-to-video trong lĩnh vực chăn nuôi, kiểm tra continuity, chuyển động và lỗi giải phẫu. Xác minh variant, phần cứng, disk, model license. Không coi chạy nhẹ trên Raspberry Pi/laptop phổ thông.

## 6.6. R26 - LTX-Video

- GitHub: <https://github.com/Lightricks/LTX-Video>
- Ưu tiên: P2.

README mô tả các biến thể model chất lượng cao, distilled và quantized. So sánh cùng cảnh với Wan về thời gian, VRAM, độ chân thực và consistency. Kiểm tra revision/license/compatibility; chưa kết luận model nào tốt nhất nếu chưa đo.

## 6.7. So sánh phương án media

| Phương án | Lợi ích | Điều kiện |
|---|---|---|
| Giữ Flow hiện tại | Không đổi nghiệp vụ | Tích hợp hợp lệ, kiểm soát credit |
| SDK Google Veo | API worker và operation ID | Có quyền API, chi phí riêng |
| MCP không chính thức | Ý tưởng tool wrapper | Rủi ro tài khoản, UI, bảo mật; không mặc định dùng production |
| ComfyUI + Wan/LTX | Local dài hạn | GPU, tốc độ, điện, license và chất lượng |

**Khuyến nghị:** Giữ tích hợp Flow đang chạy nếu hợp lệ, khảo sát SDK chính thức như phương án độc lập. Nhánh local GPU là R&D.

---

# 7. Dựng video, CapCut và timeline

## 7.1. R27 - pyCapCut

- GitHub: <https://github.com/GuanYixuan/pyCapCut>
- README tiếng Anh: <https://github.com/GuanYixuan/pyCapCut/blob/main/english_readme.md>
- Ưu tiên: P0.

Tạo draft CapCut bằng Python. README mô tả local video/image, timing, audio tracks, keyframe, một số transition và hiệu ứng. Hữu ích để Python sắp timeline tự động.

**Giới hạn quan trọng:** README ở thời điểm nghiên cứu nói chưa hỗ trợ tự động export; cần mở draft bằng CapCut và export thủ công. Có cảnh báo thay đổi API/track ordering giữa các version; pin bản đã thử.

**POC:** Backup project, thử riêng draft gồm 3 clip + audio + SRT; mở đúng CapCut version, kiểm tra timing, chỉnh sửa và export. Không ghi đè draft cũ.

## 7.2. R28 - pyJianYingDraft

- GitHub: <https://github.com/GuanYixuan/pyJianYingDraft>
- Ưu tiên: P1.

Tạo/chỉnh draft JianYing (剪映), tham khảo tính năng track và project. JianYing không đồng nhất mọi phiên bản CapCut quốc tế. Ưu tiên pyCapCut cho CapCut quốc tế, kiểm tra tương thích trước.

## 7.3. R29 - VectCutAPI

- GitHub: <https://github.com/sun-guannan/VectCutAPI>
- Ưu tiên: P1.

Backend cộng đồng tạo project timeline. R01 mô tả dùng VectCutAPI cho đầu ra JianYing/CapCut. Nghiên cứu contract tạo draft, media tracks, text, audio, timing và output. Nếu chạy service local, hạn chế chỉ localhost và quyền file cần thiết. Xác minh API/phiên bản hiện tại.

## 7.4. R30 - capcut-mcp

- GitHub: <https://github.com/yeroshalmiariel-ai/capcut-mcp>
- Ưu tiên: P2.

README mô tả MCP tạo draft thông qua pyJianYingDraft: clip, audio, text, subtitle, transition, filter, keyframe. Đây không phải API CapCut chính thức hay bảo đảm tương thích mọi bản.

Nếu có script Python tạo timeline, không cần MCP cho mỗi thao tác; gọi một command từ timeline JSON hiệu quả hơn nhiều tool calls Claude.

## 7.5. R31 - FFmpeg

- GitHub: <https://github.com/FFmpeg/FFmpeg>
- Website: <https://ffmpeg.org/>
- Ưu tiên: P0.

- FFprobe: đọc metadata, duration, codec, resolution, audio stream.
- FFmpeg: trim, concat, normalize codec/frame rate, mix audio, subtitle, logo.
- Trích frame mẫu, phát hiện đen/đứng hình, dựng preview.
- Kiểm tra codec và giấy phép bản build theo cách sử dụng/phân phối thực tế.

Ví dụ lấy thông số video mẫu local:

~~~bash
ffprobe -v error -show_format -show_streams -of json clip.mp4
~~~

Python đọc JSON và đánh giá profile kỹ thuật. Không cần Claude kiểm tra từng thông số media.

## 7.6. Luồng dựng video

~~~text
Clip Flow đã đạt QC
    -> timeline.json
    -> voiceover.wav + subtitles.srt + logo + nhạc có quyền
    -> FFmpeg render preview
    -> pyCapCut tạo draft nếu đúng phiên bản
    -> CapCut tinh chỉnh thủ công
    -> duyệt đúng revision
    -> export final
~~~

Adapter input:

~~~json
{
  "project_id": "VID_001",
  "approved_script_revision": 1,
  "profile": "SHORT_VERTICAL_V1",
  "clips": [
    {"scene_id": "S01", "asset_path": "scenes/S01/clip.mp4", "trim_sec": 7.5},
    {"scene_id": "S02", "asset_path": "scenes/S02/clip.mp4", "trim_sec": 8}
  ],
  "voice_path": "audio/voiceover.wav",
  "subtitle_path": "editing/subtitles.srt",
  "mode": "preview_and_draft"
}
~~~

Chỉ đọc clip QC pass đúng revision. Nếu draft không tương thích, bàn giao preview + media package + timeline/SRT thay vì làm hỏng project.

---

# 8. QC, phụ đề, lời thoại và TTS

## 8.1. R32 - Faster-Whisper

- GitHub: <https://github.com/SYSTRAN/faster-whisper>
- Ưu tiên: P0.

ASR local dựa trên Whisper/CTranslate2. Nhận lời thoại, thời gian từng đoạn, subtitle, so khớp kịch bản tiếng Việt. Đo model size, CPU/GPU, thời gian. ASR có thể nhận sai thuật ngữ, tiếng địa phương; cần review các sai khác quan trọng.

## 8.2. R33 - PySceneDetect

- GitHub: <https://github.com/Breakthrough/PySceneDetect>
- Ưu tiên: P1.
- Trang repo ghi BSD-3-Clause.

Phát hiện scene cut/transition bằng Python/OpenCV. Chọn keyframe, phát hiện chuyển cảnh bất thường và hỗ trợ QC timeline; không đánh giá tính đúng của nội dung thú y.

## 8.3. R34 - OpenCV

- GitHub: <https://github.com/opencv/opencv>
- Ưu tiên: P0.

Trích frame, phân tích sáng/tối, độ mờ, thay đổi pixel, motion heuristics, so sánh frame. Tiền xử lý cho Vision AI. Các ngưỡng cần benchmark thực tế để không đánh nhầm cảnh cố ý tĩnh/tối.

## 8.4. R35 - Qwen3-VL

- GitHub: <https://github.com/QwenLM/Qwen3-VL>
- Ưu tiên: P1 hoặc P0 nếu hạ tầng phù hợp.

Model multimodal hỗ trợ hình ảnh/video và chuỗi frame. Đối chiếu visual intent, nhân vật, trang phục, bối cảnh, hành động sơ bộ. Chỉ gửi Claude gói QC bất định. Không dùng để chẩn đoán bệnh hay xác nhận tính đúng chuyên môn. Cảnh chuyển động cần nhiều frame hoặc video, không suy đoán từ ảnh tĩnh. Kiểm tra VRAM, tốc độ, model license, chất lượng.

## 8.5. R36 - VieNeu-TTS

- GitHub: <https://github.com/pnnbao97/VieNeu-TTS>
- Ưu tiên: P1.
- Trang repo ghi Apache-2.0 cho mã nguồn; README mô tả TTS tiếng Việt tại thiết bị và chế độ CPU.

Tạo voice-over tiếng Việt từ script duyệt; dùng một voice profile được quyền để nhất quán, lấy thời lượng thực tế để chia cảnh. Lưu model revision, cấu hình và audio hash.

Kiểm tra license model/checkpoint riêng, quyền voice sample và commercial use. Không khẳng định là giọng Adam TikTok. Chỉ dùng giọng đã có quyền, kiểm tra phát âm tên thuốc/thuật ngữ với người có chuyên môn.

## 8.6. R37 - Vietnamese TTS Studio

- GitHub: <https://github.com/vuhai2002/vietnamese-tts-studio>
- Ưu tiên: P2.

README mô tả local web UI/CLI cho TTS tiếng Việt và voice cloning. Có thể benchmark trải nghiệm offline. Kiểm tra yêu cầu GPU NVIDIA của mode/version, model dependency, license và quyền giọng mẫu; không giả định chạy CPU như VieNeu-TTS.

## 8.7. QC nhiều tầng

| Tầng | Công cụ | Kiểm tra | Claude |
|---|---|---|---|
| 1 | FFprobe/FFmpeg | Decode, duration, resolution, audio | Không |
| 2 | OpenCV/PySceneDetect | Đen hình, đứng hình, chuyển cảnh, keyframe | Không |
| 3 | Faster-Whisper | Lời thoại, timing, đối chiếu script | Không |
| 4 | Qwen3-VL | Nhân vật, bối cảnh, hành động | Ngoại lệ |
| 5 | Claude + chuyên gia | Ngữ nghĩa bất định và căn cứ chuyên môn | Khi cần |

~~~json
{
  "scene_id": "S03",
  "technical": "pass",
  "audio": "not_applicable",
  "visual": "review",
  "decision": "needs_review",
  "reason": "Cần xác nhận hành động khớp storyboard",
  "evidence_paths": ["qc/keyframe_02.png"]
}
~~~

Scene PASS mới vào timeline. Không retry vô hạn hoặc gửi cả video vào Claude khi gói frame/log ngắn đủ cho bước kiểm tra sơ bộ.

---

# 9. Điều phối workflow và automation

## 9.1. R38 - n8n

- GitHub: <https://github.com/n8n-io/n8n>
- Ưu tiên: P1 nếu cần dashboard workflow.
- Repo mô tả fair-code, self-host/cloud, không mặc định là OSS dùng thương mại vô điều kiện.

Lịch quét định kỳ, gọi Python/local LLM, điều phối research/media/QC, webhook, thông báo và chờ phê duyệt. Không polling bằng LLM. Kiểm tra giấy phép Sustainable Use/Enterprise áp dụng nếu bán thành dịch vụ. MVP một máy có thể dùng Python state machine và chưa cần n8n.

## 9.2. R39 - LangGraph

- GitHub: <https://github.com/langchain-ai/langgraph>
- Ưu tiên: P1 khi cần graph agent.

Tham khảo graph state, checkpoint, durable execution và human-in-the-loop. Chỉ dùng ở đoạn thực sự cần suy luận hoặc phê duyệt; mỗi node gọi LLM có thể làm tăng token tổng, nên không chuyển mọi tác vụ cố định thành agent.

## 9.3. R40 - Playwright Python

- GitHub: <https://github.com/microsoft/playwright-python>
- Ưu tiên: P1 cho automation được phép.

Thư viện browser automation/testing Python. Dùng thao tác UI nội bộ hoặc quy trình dịch vụ cho phép tự động hóa. Ưu tiên API. Không vượt captcha, chống bot, xác thực, quota, điều khoản, quyền riêng tư. Không gửi credential hay ảnh chứa dữ liệu nhạy cảm vào model.

---

# 10. Ma trận tích hợp, chi phí và độ ưu tiên

## 10.1. Nhóm chi phí

| Nhóm | Repo | Local/self-host? | Điều cần xác minh |
|---|---|---|---|
| Skill | R01–R05 | Skill local, model có thể cloud | Claude quota, API, license |
| Pipeline video | R06–R08 | Tùy thành phần | TTS, footage, GPU, cloud |
| Collector | R09–R16 | Storage/collector có thể local | API quota, quyền Meta/TikTok, search |
| RAG/local LLM | R17–R20 | Nhiều phần local | Retrieval, model weights, phần cứng |
| Video generation | R21–R26 | Cloud SDK hoặc GPU local | Flow credit, API, GPU, license |
| Video editor | R27–R31 | Có thể local | CapCut features, compatibility, codec |
| QC/TTS | R32–R37 | Nhiều model local | Model license, voice rights, CPU/GPU |
| Orchestration | R38–R40 | Có thể self-host | License, hạ tầng, bảo trì |

P0 = khảo sát và POC trước. P1 = tích hợp sau khi đánh giá P0. P2 = tham khảo/R&D/chưa xác minh quyền hoặc có yêu cầu tài nguyên/rủi ro cao.

## 10.2. Độ phù hợp định tính

| Công đoạn | Tái sử dụng tiềm năng | Cần xây riêng |
|---|---|---|
| Trend | Cao về kiến trúc | Connector hợp lệ, ranking tiếng Việt |
| Research | Trung bình–cao | Chính sách nguồn và claim map |
| Script | Cao về khung skill | Style guide, kiểm duyệt thú y |
| Storyboard | Cao | Template clip ngắn và continuity |
| Media | Trung bình | Provider, budget, idempotency |
| QC | Cao về rule | Rubric ngữ nghĩa/chuyên môn |
| Editing | Cao | Branding và CapCut compatibility |
| Approval | Trung bình–cao | Gate theo revision/hash |
| Metrics | Trung bình | Usage thực tế và cost/credit tracking |

Không coi bảng đánh giá này là benchmark chất lượng hoặc kết quả kiểm thử.

---

# 11. Thiết kế tích hợp kỹ thuật

## 11.1. Cấu trúc module đề xuất

~~~text
ai-video-farm/
  existing_skills/              # giữ skill hiện tại / backup
  research_repositories/       # repo audit riêng
  src/farm_video/
    collectors/
      youtube.py               # Google API Client
      authorized_import.py     # TikTok/Facebook có quyền
      web_research.py          # Crawl4AI nếu dùng
    intelligence/
      local_llm.py             # Ollama
      embedding.py             # FlagEmbedding
      topic_ranking.py
    research/
      scholarly_search.py      # PyAlex
      pdf_ingest.py            # Marker
      claim_map.py
    creative/
      script.py                # Claude
      storyboard.py
      prompt_templates.py
    providers/
      image.py
      flow_existing.py         # tích hợp hợp lệ hiện có
      veo_sdk.py               # tùy chọn nếu được duyệt
      manual.py
    quality/
      technical.py             # FFprobe, OpenCV
      asr.py                   # Faster-Whisper
      vision.py                # Qwen-VL
    editing/
      voice.py                 # VieNeu-TTS
      render.py                # FFmpeg
      timeline.py
      capcut_adapter.py        # pyCapCut đã kiểm thử
    workflow/
      state.py
      approvals.py
      budget.py
      usage.py
  tests/
    fixtures/
    unit/
    integration/
~~~

Không cần tạo mới toàn bộ cấu trúc nếu source hiện tại đã tốt. Không commit repo nghiên cứu lồng vào source chính nếu chưa có quyết định.

## 11.2. Interface adapter (thiết kế minh họa)

~~~python
from typing import Protocol, Any

class Collector(Protocol):
    def collect(self, profile: dict[str, Any]) -> list[dict[str, Any]]: ...

class LocalLLM(Protocol):
    def infer_json(self, instruction: str, payload: dict, schema: dict) -> dict: ...

class VideoProvider(Protocol):
    def capabilities(self) -> dict: ...
    def estimate_cost(self, request: dict) -> dict: ...
    def submit(self, request: dict, idempotency_key: str) -> dict: ...
    def status(self, job_id: str) -> dict: ...
    def download(self, job_id: str, destination: str) -> dict: ...

class Editor(Protocol):
    def create_preview(self, timeline: dict) -> dict: ...
    def create_draft(self, timeline: dict) -> dict: ...
~~~

Đây là contract cần lập trình, không phải API thực tế của các repository. Lớp implementation xác minh API/version và test riêng.

## 11.3. Quản lý trạng thái và token

Trước tối ưu: Claude tự tìm → đọc → phân tích → thao tác Flow → chờ → đọc video → điều khiển CapCut.

Sau tối ưu: collector chạy code → gói chủ đề ngắn → Claude nghiên cứu/viết → Qwen và template → worker video → QC local → render/draft → duyệt.

Mỗi stage lưu artifact và trả summary ngắn:

~~~json
{
  "project_id": "VID_001",
  "stage": "video_generation",
  "status": "partial_success",
  "completed": 9,
  "failed": 1,
  "failed_scene_ids": ["S07"],
  "artifact_manifest": "projects/VID_001/manifest.json",
  "requires_human_review": false
}
~~~

Không gửi raw HTML, log dài, screenshot, toàn bộ video hay artifact đã đọc không đổi vào main context. Retry đúng scene; khi chưa rõ job đã submit hay chưa, đối soát trước khi chạy lại để tránh double credit.

## 11.4. Phê duyệt

- Gate 1: phê duyệt kịch bản theo revision và hash trước khi tạo media tính phí.
- Gate 2: phê duyệt video thành phẩm theo revision và hash trước khi xuất.
- Gate bổ sung: ngân sách, nguồn dữ liệu mới, nội dung thú y rủi ro, quyền tài sản chưa rõ.
- Sửa kịch bản tạo revision mới; kiểm tra asset còn tương thích.
- Không cho publisher tự đăng ngoài phạm vi.

---

# 12. Audit, POC, roadmap và nghiệm thu

## 12.1. Clone chọn lọc trong vùng nghiên cứu

Các lệnh sau là ví dụ tải mã nguồn để kiểm tra, không phải hướng dẫn chạy install script. Chỉ thực hiện trong môi trường được phép, audit trước cài đặt/chạy code.

~~~bash
mkdir repo-research
cd repo-research

# Kiến trúc chính
git clone https://github.com/chenyuxiaojin/video-agent-skills.git video-agent-skills-chen
git clone https://github.com/harry0703/MoneyPrinterTurbo.git

# Skill render local
git clone https://github.com/Melvynx/video-agent-skills.git video-agent-skills-melvynx

# Thu thập và đánh giá
git clone https://github.com/sansan0/TrendRadar.git
git clone https://github.com/unclecode/crawl4ai.git

# Draft, QC và SDK
git clone https://github.com/GuanYixuan/pyCapCut.git
git clone https://github.com/SYSTRAN/faster-whisper.git
git clone https://github.com/googleapis/python-genai.git
~~~

Không clone tất cả 40 repo chỉ vì có danh sách. Hai repo video-agent-skills trùng tên được đặt thư mục riêng. Với Git đang dùng thư mục repo hiện có, tạo nhánh backup/rollback trước sửa.

## 12.2. Điều kiện cài đặt dự kiến

| Repository/nhóm | Phụ thuộc cần khảo sát | POC không dùng tài khoản chính |
|---|---|---|
| chenyuxiaojin skills, Anthropic skills | Claude Code, Python/script, đúng cấu trúc skill, provider tương ứng | Đọc và phân tích skill; chạy mock JSON |
| Melvynx skills | Node, Chrome, FFmpeg, whisper.cpp | Dựng clip mẫu local |
| MoneyPrinterTurbo | Python, FFmpeg và dependency theo README/revision | Custom script/clip mẫu, mock LLM |
| TrendRadar | Runtime/deployment theo README, nguồn dữ liệu hợp lệ | Import batch mẫu |
| Google API client, PyAlex | Python, API quyền phù hợp | Fake response fixture trước |
| Crawl4AI | Python, browser/runtime theo phiên bản, quyền crawl | Trang test hoặc tài liệu sở hữu |
| Ollama + Qwen | Model server, model thực tế tồn tại, RAM/VRAM | Tập JSON tiếng Việt |
| Marker, FlagEmbedding, Faster-Whisper | Python, model weights, CPU/GPU phù hợp | Một tài liệu/clip mẫu |
| Google Gen AI SDK | Python, project/credential, API quyền/giá | Mock operation, dry-run |
| Flow MCP | Node/Chrome theo repo, phiên UI phù hợp | Chỉ audit source trước, không đăng nhập |
| ComfyUI/Wan/LTX | Model, GPU/VRAM, disk, license, driver | Một clip ngắn sau duyệt |
| pyCapCut/VectCutAPI | Python, CapCut/JianYing đúng version | Draft riêng |
| FFmpeg/OpenCV/PySceneDetect | Binary FFmpeg, Python libs | File test local |
| VieNeu-TTS/TTS Studio | Model/giọng có quyền, CPU/GPU tùy bản | Đo phát âm tiếng Việt |
| n8n/LangGraph/Playwright | Runtime/version/permissions theo README | Workflow mock hoặc web test nội bộ |

Không cố định phiên bản package khi chưa biết source và máy của anh. Chọn phiên bản đang được hỗ trợ, kiểm thử rồi pin bằng lockfile. README và license model là tài liệu quyết định thực tế.

## 12.3. Audit repository trước tích hợp

| Hạng mục | Kiểm tra |
|---|---|
| Upstream | Chủ repo, fork hay bản gốc, nguồn chính thức |
| Revision | Commit/tag, release, trạng thái duy trì |
| License | Code, checkpoint, asset, dependency, quyền thương mại |
| Dependency | Package manager, lockfile, install script, lỗ hổng đã biết |
| Security | File access, network, telemetry, key/cookie, quyền MCP |
| API | Official/unofficial, quota, xác thực, giá, ToS |
| Input/output | Schema, định dạng file, package/CLI/service |
| Data retention | Log, upload, dữ liệu người dùng/credential |
| Test | Fixture, unit/integration, khả năng chạy Windows/Linux |
| Rollback | Gỡ adapter, quay về skill cũ |

Lưu commit hash bằng git rev-parse HEAD; không coi README là chứng minh mã nguồn an toàn. Nếu license không rõ, không dùng code thương mại đến khi xác minh. Không gửi key/cookie hoặc tài sản nhạy cảm vào repo chưa audit.

## 12.4. Roadmap POC

| Giai đoạn | Repo chính | Đầu ra | Điều kiện xong |
|---|---|---|---|
| G0 Audit | R01, R06, R20 | Bản đối chiếu skill, bottleneck, baseline | Phê duyệt kế hoạch sửa |
| G1 Dựng/QC local | R31, R32, R34, R02 | Preview và QC từ clip mẫu | Không cần credit mới |
| G2 CapCut draft | R27, R29 nếu cần | Draft mở/sửa được | Không ghi đè project cũ |
| G3 Collector | R09, R10, R13, R16, R19 | Top ứng viên có nguồn | Không trùng và đúng quyền |
| G4 Research/storyboard | R01, R17, R18, R19 | Evidence pack, script và prompt | Claim có nguồn, approval |
| G5 Media worker | Flow hiện có hoặc R21 | Job mock, status, rollback | Quyền, budget, idempotency |
| G6 Voice/Vision | R35, R36, R37 nếu cần | Local benchmark | Đạt chất lượng và license |
| G7 Orchestration | R38/R39/R40 nếu cần | Worker/dashboard | Có ích thực tế, không phức tạp hóa |

Thời gian triển khai tùy source đang sử dụng, phần cứng, quyền API và ngân sách. Mọi test media thật cần duyệt chi phí; test bằng mock hoặc clip sở hữu trước.

## 12.5. Test case nghiệm thu

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| GT01 | Import cùng dữ liệu hai lần | Không trùng topic |
| GT02 | TikTok/Facebook không đủ quyền | Manual import/blocked; không vượt chặn |
| GT03 | Chỉ 8 chủ đề hợp lệ | Báo thiếu, không bịa đủ 10 |
| GT04 | Qwen trả JSON sai schema | Validate, retry có giới hạn/review |
| GT05 | Claim thiếu nguồn | Không duyệt nội dung chuyên môn |
| GT06 | Chưa duyệt kịch bản | Không gọi media trả phí |
| GT07 | Timeout sau submit | Đối soát job, không double credit |
| GT08 | Một clip lỗi trong 10 clip | Retry clip lỗi, giữ clip đã đạt |
| GT09 | QC fail | Không đưa clip vào timeline |
| GT10 | Preview 9:16 | Video/audio/subtitle đúng profile |
| GT11 | Draft CapCut thử | Mở và sửa được, export thủ công |
| GT12 | Sửa video sau final approval | Duyệt lại revision mới |
| GT13 | TTS/ASR sai thuật ngữ | Review, không tự thay đổi ý nghĩa |
| GT14 | Script repo truy cập/chuyển secret không rõ | Chặn triển khai |
| GT15 | API không phù hợp | Manual adapter |
| GT16 | Hết budget/credit | Pause và chờ xác nhận |
| GT17 | Restart worker | Khôi phục checkpoint |
| GT18 | Web có prompt injection | Xử lý như dữ liệu, không làm theo |

## 12.6. KPI benchmark

| Chỉ tiêu | Cách đo |
|---|---|
| Claude token trên video được duyệt | Tổng token gồm retry / số video được duyệt |
| Số AI calls và context size | Theo stage và provider |
| Chi phí LLM | Input/output/cache và pricing thực tế |
| Flow credit/video | Credit thực tế, tách riêng token |
| Tỷ lệ scene pass lần đầu | Scene pass lần đầu / scene cần tạo |
| Tỷ lệ retry | Attempt bổ sung / scene |
| Thời gian thực hiện | Từ tạo project đến duyệt cuối, tách thời gian chờ |
| Tỷ lệ claim có nguồn | Claim cần bằng chứng và có nguồn hợp lệ |
| Approval compliance | Export đúng revision/hash / tổng export |
| Local performance | CPU/GPU, thời gian inference, RAM/VRAM |

~~~text
TokensClaudePerApprovedVideo =
  Tổng token Claude tính cả retry / số video thật sự được duyệt

TokenReductionPct =
  (Baseline - Optimized) / Baseline * 100
~~~

So sánh cùng tập video, độ dài, chất lượng và tiêu chí kiểm duyệt. Mục tiêu 60–80% trong tài liệu kiến trúc là mục tiêu thử nghiệm, không phải kết quả từ repo. Nếu thiếu usage metrics, báo thiếu hoặc ghi ước tính, không bịa số. Local vẫn có chi phí máy, điện, vận hành.

---

# 13. Prompt triển khai dành cho Claude Code

Anh có thể đưa nguyên tài liệu này cùng file thiết kế pipeline cho Claude Code.

~~~text
Bạn là Software Architect và Python Engineer của hệ thống sản xuất video chăn nuôi bằng AI.

Đọc hai tài liệu:
- AI_VIDEO_CHAN_NUOI_PIPELINE_OPTIMIZATION.md
- GITHUB_REPOSITORIES_AI_VIDEO_CHAN_NUOI.md

Mục tiêu: tối ưu Claude token và thời gian phát triển bằng các repository phù hợp. Giữ nguyên chất lượng kịch bản, tính kiểm chứng khoa học và các cổng phê duyệt.

YÊU CẦU THỰC HIỆN:
1. Đọc source code, skill, workflow, cấu hình hiện hữu và log được cấp quyền. Không đọc credential ngoài phạm vi.
2. Lập bảng đối chiếu từng step/skill hiện tại với R01-R40 trong danh mục:
   - Chức năng đã có.
   - Repo nào tương đồng.
   - Phần có thể tái sử dụng hợp lệ bằng package/adapter hoặc code.
   - Phần cần tự lập trình.
   - License, dependency, quyền data/API, chi phí, compatibility.
   - Test plan và rủi ro.
3. Ưu tiên R01 chenyuxiaojin/video-agent-skills và R06 MoneyPrinterTurbo.
4. Kiểm tra README, LICENSE, model license, commit/release, scripts, dependency trước clone/cài/chạy trong vùng thử nghiệm được phép. Không gửi key/cookie cho code không tin cậy, không tự cài toàn bộ.
5. Không fork/ghép nguyên hệ thống. Tách module, tạo adapter và giữ skill cũ làm rollback.
6. Tối ưu nhanh: JSON handoff, lưu manifest/revision, cache, rút gọn context, Python worker, FFprobe/FFmpeg QC, template, retry đúng scene.
7. Collector: ưu tiên API chính thức và dữ liệu được cấp quyền; không quét vượt giới hạn, không bypass captcha hoặc cơ chế bảo vệ. Nếu thiếu quyền thì manual import.
8. Qwen local xử lý phân loại/tóm tắt/scene plan đơn giản. Claude nghiên cứu tổng hợp và viết kịch bản. Validate JSON schema.
9. Giữ nguồn và claim map. Không chẩn đoán bệnh hoặc đưa chỉ dẫn điều trị thiếu căn cứ; nội dung thú y rủi ro chuyển chuyên gia.
10. Không tạo media tính phí khi chưa duyệt script revision/hash và budget.
11. Flow: giữ tích hợp hiện có hợp lệ; SDK Veo xem như provider độc lập, xác minh API và phí. MCP không chính thức không dùng production trước audit/approval.
12. QC kỹ thuật bằng FFprobe, OpenCV, ASR. Qwen-VL đánh giá sơ bộ. Claude/người duyệt xử lý ngoại lệ.
13. Dựng preview FFmpeg. Thử pyCapCut tạo draft riêng; nếu không tương thích thì handoff media/timeline/SRT. Không ghi đè draft gốc.
14. Duyệt final đúng revision/hash rồi mới xuất; không tự đăng mạng xã hội.
15. Test mock/fixture và clip sẵn có trước, không tạo job trả phí không được duyệt.
16. Mỗi giai đoạn báo cáo repo + commit đã dùng, code thay đổi, tests đã chạy, token/credit đo được, blockers và rollback.
17. Thiếu thông tin thì yêu cầu quyết định đúng phần cần thiết, không giả định model tag, license, khả năng nền tảng.

BẮT ĐẦU G0 - AUDIT HIỆN TRẠNG:
- AUDIT_EXISTING_SKILLS.md
- REPOSITORY_EVALUATION.md
- PLAN_IMPLEMENTATION.md
- Baseline token/credit/time nếu có log
- Danh sách quyền/API/license phải xác minh
- Kế hoạch quick wins, giữ nguyên workflow và approval

Sau khi được duyệt mới triển khai từng giai đoạn. Không xây lại toàn bộ hệ thống ngay.
~~~

---

# 14. Nguồn tham khảo và các quyết định cần xác nhận

## 14.1. Tài liệu chính thức

| Tài liệu | URL | Sử dụng |
|---|---|---|
| YouTube Data API | <https://developers.google.com/youtube/v3/search/list> | Quyền, quota và metadata |
| TikTok Research Tools FAQ | <https://developers.tiktok.com/docs/en/research-api-faq/> | Eligibility và quyền dữ liệu |
| Meta Content Library | <https://developers.facebook.com/documentation/meta-content-library> | Quyền truy cập nghiên cứu |
| Flow models/features | <https://support.google.com/flow/answer/16352836> | Model và tính năng |
| Flow credits | <https://support.google.com/flow/answer/16526234> | Credit/gói/giới hạn |
| Claude Code context | <https://code.claude.com/docs/en/how-claude-code-works> | Context và skill |
| Claude API caching | <https://platform.claude.com/docs/en/build-with-claude/prompt-caching> | Tối ưu prefix |
| Claude API batches | <https://platform.claude.com/docs/en/build-with-claude/batch-processing> | Tác vụ lô độc lập, chi phí API |
| WOAH | <https://www.woah.org/> | Nguồn sức khỏe động vật |
| FAO | <https://www.fao.org/> | Nguồn nông nghiệp/chăn nuôi |

Mọi repository có URL GitHub trực tiếp trong phần mô tả R01–R40. Kiểm tra tài liệu chính thức theo thời điểm tích hợp vì API, model, credit và license có thể thay đổi.

## 14.2. Các thông tin chủ dự án cần xác nhận

- Cách sử dụng Claude (Claude Code/API/khác), skill source, log token, workflow hiện tại.
- Hệ điều hành, CPU, RAM, GPU/VRAM, disk và hạ tầng.
- Quyền TikTok/Facebook/YouTube, nguồn được phép quét.
- Kết nối ChatGPT, Flow và CapCut đang thực hiện như thế nào.
- Số video/ngày, độ dài, loài, đối tượng, phong cách, giọng đọc.
- Budget LLM API, Flow credit, giới hạn retry và người duyệt.
- Người duyệt kịch bản, chuyên môn thú y, duyệt final.
- License thương mại, quyền ảnh, nhạc, footage, giọng nói.
- Video mẫu đủ đại diện và bộ ngưỡng QC để đo thật.

## Kết luận

40 repository là danh sách ứng viên để Claude Code nghiên cứu, không phải 40 dependency bắt buộc. Ưu tiên hai source kiến trúc chính, FFmpeg, Faster-Whisper, pyCapCut, collector hợp lệ và Ollama. Sau khi kiểm thử từng phần, mở rộng RAG, vision, TTS, media provider và orchestration.

Tách tác vụ lặp sang Python/local AI; giữ Claude cho sáng tạo, nghiên cứu và ngoại lệ. Không thay thế quy trình duyệt khoa học. Chỉ ghi nhận chức năng đã tích hợp và mức giảm token khi có kết quả kiểm thử thực tế.

**END OF DOCUMENT**
