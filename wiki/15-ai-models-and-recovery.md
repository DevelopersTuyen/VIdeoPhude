# Quản lý model AI và khôi phục dịch — 0.1.1

Cập nhật 2026-11-30. Giao diện và thao tác được thực hiện trong **Cài đặt AI**.

## Cài và chạy model dịch

1. Cài [Ollama cho Windows](https://ollama.com/download/windows), mở Ollama sau khi cài.
2. Bấm **Khởi động Ollama**. Nút này dùng dịch vụ đã cài; không tự cài phần mềm hệ thống.
3. Chọn hoặc nhập tên model local, ví dụ `qwen3.5:4b`. Bấm **Tải model** nếu chưa có.
4. Bấm **Kiểm tra model** để đọc danh sách đã cài và đang nạp trong bộ nhớ.
5. Bấm **Khởi động model** để nạp model đã cài. Không gửi nội dung video hoặc câu hỏi thử;
   giữ model tối đa 10 phút khi nhàn rỗi. Model được dùng cho dịch khi bắt đầu pipeline.
6. Bấm **Lưu cài đặt** để dùng lựa chọn cho tác vụ tiếp theo; không thay cấu hình job đang chạy.

Có thể chạy thủ công trong PowerShell:

```powershell
ollama serve # chỉ khi dịch vụ chưa chạy
ollama list
ollama pull qwen3.5:4b
ollama run qwen3.5:4b
```

Các thao tác chỉ dùng endpoint Ollama loopback trong tab **Cấu hình xử lý**.
Model embedding/cloud hoặc model remote được loại khỏi danh sách dịch.
Kiểm tra danh sách không tự tải/nạp model. Tải trọng số là thao tác Internet rõ ràng của người dùng;
không gửi video/phụ đề tới dịch vụ tải model. Model lớn cần nhiều bộ nhớ và dung lượng hơn.

Nếu Ollama chưa cài hoặc endpoint sai, trạng thái hiển thị lỗi; dùng liên kết cài trong hướng dẫn.
Nếu model chưa có, nạp model báo cần tải trước. Lỗi HTTP và lỗi trong stream download giữ chi tiết thực.

## Whisper

Chọn `tiny`, `base`, `small`, `medium` hoặc `large-v3` trong nhóm **Nhận dạng lời nói**:

- **Kiểm tra đã tải**: chỉ đọc cache local, xác nhận có weights/config/tokenizer; không truy cập mạng.
- **Tải model**: tải file CTranslate2 từ `Systran/faster-whisper-<model>` trên Hugging Face,
  dùng chung cache với inference. Không tạo bản sao weights trong thư mục app.
- Whisper không có dịch vụ riêng; ứng dụng nạp khi nhận dạng video. CPU/int8 là mặc định.

Các thao tác chạy ngoài Qt main thread, có tiến độ và **Dừng**. Tiến độ Ollama theo layer đang tải;
Whisper hiện hiển thị trạng thái tải không có phần trăm. Hủy Whisper là cooperative: phải chờ
kết nối/khối tải hiện tại tới điểm kiểm tra hủy. Đóng hộp thoại yêu cầu hủy rồi chờ worker kết thúc,
không hủy cưỡng bức QThread. Mở cài đặt không tự truy cập mạng hay tải model.

## Danh sách model dự kiến — 0.1.2

Theo yêu cầu, bổ sung **Hy-MT3 1.8B**, **NLLB 600M**, **M2M100 418M** trong nhóm riêng
**Model dịch dự kiến**. Mỗi dòng ghi **Chưa hỗ trợ • Chưa cho phép chọn** bằng VI/EN.
Đây là nhãn tham khảo, không nằm trong selector Ollama/Whisper, không có nút tải hoặc nạp.
Chưa tích hợp provider hoặc tải weights của các model này. Không giả định chúng tương thích Ollama.
Tab cài đặt có thanh cuộn để nội dung không tràn khỏi cửa sổ.

Đã kiểm tra 12 test liên quan model/UI, lint và format; kiểm tra widget thực tế xác nhận đủ ba tên,
ghi chú VI/EN, không có điều khiển chọn/tải/nạp và không phát sinh worker khi mở.
Bằng chứng local: `cache/upcoming-models-validation.json` và ảnh `cache/ai-settings-vi.png`,
`cache/ai-settings-en.png`. Các kiểm chứng 46 test và model thật ở dưới thuộc bản 0.1.1.
Bản EXE 0.1.2 đã cập nhật, giữ config/output/draft; smoke từ thư mục tạm đạt
với UI 7 bước, decoder, FFmpeg và Deno (`cache/packaged-0.1.2-final.json`).
Lượt smoke này không nạp lại Whisper; kiểm chứng model trước đó được giữ nguyên phạm vi.

## Kiểm tra và tải model dịch dự kiến — F19A

Mục 0.1.2 ở trên đã được thay: mỗi model dự kiến nay có **i**, **Kiểm tra** và **Tải xuống**.
Model vẫn **chưa dùng để dịch và chưa cho chọn** cho tới F19B.

| Model | Repo tải (commit ghim) | Định dạng | Giấy phép | Dung lượng |
|---|---|---|---|---|
| Hy-MT3 1.8B | `tencent/Hy-MT3-1.8B-GGUF` (`02969629feae`) — chính thức | GGUF Q4_K_M | Apache-2.0 | ~1,35 GB |
| NLLB 600M | `JustFrederik/nllb-200-distilled-600M-ct2-int8` (`302d78f00e6f`) — cộng đồng | CTranslate2 int8 | CC-BY-NC-4.0, cấm thương mại | ~0,65 GB |
| M2M100 418M | `gn64/M2M100_418M_CTranslate2` (`18e406c615ef`) — cộng đồng | CTranslate2 int8 | MIT | ~0,50 GB |

- Chọn bản CTranslate2 cho NLLB/M2M100 vì app đã có `ctranslate2`; bản gốc của Meta là PyTorch
  (`pytorch_model.bin` dạng pickle) cần torch. File `model.bin` CTranslate2 không phải pickle.
- **Kiểm tra** chỉ đọc cache Hugging Face, đúng commit ghim và đúng kích thước từng file; file cắt cụt
  hoặc commit khác bị coi là chưa tải. Không truy cập mạng.
- **Tải xuống** hỏi xác nhận (dung lượng, repo, giấy phép), cần Internet và bản quyền online, kiểm tra
  ổ trống (dư 200 MB), tải từng file thiếu bằng `hf_hub_download` có tiến độ % và Dừng cooperative.
  Dùng chung worker/thanh tiến độ/nút Dừng của Cài đặt AI nên mỗi lúc chỉ một thao tác.
- Danh mục, commit và kích thước ở `providers/translation_catalog.py` (đọc từ API Hugging Face 2026-11-30).
  Đổi phiên bản model = sửa commit và kích thước tại đó.

## Lỗi HTTP 500 đã sửa

Tác vụ thực tải video và ASR thành công, nhưng nhóm ID 41–48 trong 110 dòng khiến Ollama trả:

```text
prediction aborted, token repeat limit reached
```

Đã tái hiện bằng payload cũ của app; đây là model lặp token rồi bị Ollama dừng.
Không kết luận thiếu RAM hoặc link video lỗi từ mã HTTP 500 chung.

Bản sửa dùng JSON schema quy định đủ ID/số dòng, thay sampling, retry hữu hạn và tách nhóm
khi lặp token hoặc sai định dạng. Không tắt bộ chặn lặp của Ollama. Lỗi máy chủ hiển thị nội dung
thực thay vì chỉ URL tới trang giải thích HTTP 500.

`translation-progress.json` lưu từng nhóm hoàn thành atomically. Fingerprint bao gồm phiên bản,
model, ngôn ngữ đích và các ID/time/source text. Tiếp tục chỉ gọi model cho dòng còn thiếu;
cache không phù hợp bị bỏ qua. Timestamps và nguồn gốc của caption được giữ nguyên.
Manifest bổ sung `error_details` với key/params để chẩn đoán.

## Kiểm chứng

```powershell
.venv/Scripts/python.exe -m pytest code/tests -q
.venv/Scripts/python.exe -m ruff check code
.venv/Scripts/python.exe -m ruff format --check code
.venv/Scripts/python.exe -m compileall -q code/src
```

**46 test đạt**. Bao gồm recovery nhóm dịch, cache invalidation, lỗi server/stream tải,
hủy request đang chờ, Whisper cache thiếu file, UI chạy nền/đóng khi hủy, VI/EN và lưu lựa chọn model.

Kiểm tra thực trên máy phát triển:

- Khôi phục tác vụ 110 dòng bằng video/transcript cũ, không tải hoặc nhận dạng lại.
  Hoàn thành 110 cue SRT; MP4 141,572 giây, H.264/AAC/mov_text, 110 packet phụ đề có nội dung.
  ID, timestamp và source text khớp transcript; đọc được frame 1024×576.
- UI gọi Ollama thật: kiểm tra danh sách, khởi động dịch vụ đang có, nạp Qwen3.5 4B,
  pull model đã có; kiểm tra/tải Whisper base đã cache đều thành công.
- Lượt thử Whisper đầu tiên nhận lựa chọn `large-v3` từ config cá nhân; đã dừng tiến trình
  kiểm tra riêng và chuyển sang base. Không sửa lựa chọn model của người dùng.
- Bằng chứng local, không phân phối: `cache/ai-settings-validation.json`,
  `cache/bug-translation-500/reproduction.json`, `schema-attempt.json`, `repaired-job.json`,
  `artifact-validation.json`. Video/model/cache không nằm trong bundle phát hành.
- Bản EXE 0.1.1 đã build và cập nhật tại `dist/VideoAIStudio/VideoAIStudio.exe`,
  giữ nguyên config/output/draft có sẵn. Smoke từ thư mục tạm thành công với decoder,
  FFmpeg, Deno và Whisper base cache; báo cáo `cache/packaged-0.1.1-final.json`.
  Checksum và số test nằm trong `dist/VideoAIStudio/BUILD_INFO.json`.

Chưa kiểm chứng tải mới đầy đủ mọi model, nạp model lớn trên mọi GPU, độ chính xác bản dịch
trên bộ dữ liệu chuẩn hoặc máy Windows sạch khác. Kiểm tra tải model đã cache không thay thế
kiểm tra tải mới nhiều GB khi mạng bị gián đoạn.

Tài liệu API chính thức: [Ollama Windows](https://docs.ollama.com/windows),
[pull](https://docs.ollama.com/api/pull), [generate và keep_alive](https://docs.ollama.com/api/generate),
[Hugging Face snapshot_download](https://huggingface.co/docs/huggingface_hub/package_reference/file_download).
