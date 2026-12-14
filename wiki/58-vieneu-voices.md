# VieNeu-TTS v3 Turbo — 25 giọng offline

Đã đóng gói trong bản sản phẩm 0.5.12 ngày 14/12/2026. Bổ sung vào thư viện chung của tài liệu 57.

## Dùng trong ứng dụng

1. Mở **Cài đặt AI → Chung → Thư viện giọng đọc**, hoặc thư viện trong **Âm thanh & giọng đọc**.
2. Chọn bộ đọc **VieNeu v3 Turbo • Offline (CPU)**. Danh sách có 25 tên giọng, trong đó có **Adam bựa**.
3. Chọn một giọng bất kỳ, bấm **Tải giọng về máy**. Một bộ chung khoảng **617 MiB** mở toàn bộ 25 giọng;
   không tải 617 MiB lần nữa khi chuyển giọng. Cần ít nhất 2,5 GiB trống để chứa bộ chạy, model và cache tải.
4. Sau khi tải, ứng dụng nạp thử model và đối chiếu đủ 25 preset mới báo đã sẵn sàng.
5. Lọc **Miền Bắc/Trung/Nam**, **Nam/Nữ**, tìm tên, nghe thử và bấm **Dùng giọng này → Áp dụng**.
   Cài đặt AI chỉ quản lý model; để áp dụng vào video, chọn từ cửa sổ âm thanh hoặc dự án video từ ảnh.
6. Bật tạo giọng đọc rồi **Lưu / xuất lại video**. Tên giọng được lưu cùng tác vụ/nháp/dự án.

Không cần máy khách cài Python, torch hoặc CUDA. Bộ tích hợp này chạy CPU, hoàn toàn offline sau tải.
Thay GPU nhận dạng Whisper không đổi engine này. Phần tích hợp cung cấp preset tiếng Việt, không cung cấp
clone giọng/Web UI/HTTP server hoặc GPU VieNeu trong đợt này. Có thể đọc từ Anh xen trong câu Việt theo model,
nhưng bộ chọn hiện gắn các preset vào ngôn ngữ Việt; không tự đổi ngôn ngữ dịch của tác vụ phụ đề.

## Danh sách đã ghim

SDK **3.8.7**, 14 nam + 11 nữ; Bắc 15, Trung 2, Nam 8. Ngôn ngữ/vùng/giới tính/kiểu đọc lấy từ metadata
`vieneu/assets/voices_v3_turbo.json` của wheel đã kiểm SHA. Model card Hugging Face vẫn mô tả SDK 3.7.1/23 giọng,
nên không dùng bảng cũ để suy đoán tên trong phiên bản đang cài.

- **Bắc:** Adam bựa, Trúc Ly, Thiện Minh, Mai Anh, Hải Đăng, Thiền Tâm Đức, Ngọc Huyền,
  Minh Đức, Phạm Tuyên, Xuân Vĩnh, Thanh Bình, Ngọc Linh, Đoan Trang, Quỳnh Anh, Quốc Tuấn.
- **Trung:** Quang Sơn, Ngọc Trân.
- **Nam:** Thùy Dung, Thái Sơn, Thục Đoan, Minh Triết, Mỹ Duyên, Đức Trí, Kim Thanh, Adam.

Một số tên đã đổi ở SDK mới: Minh Quân/Minh Quân Pro → Hải Đăng, Anh Khôi → Thiện Minh,
Mạnh Dũng → Quốc Tuấn. Adam và Adam bựa là hai preset khác nhau. Kiểu đọc tự nhiên/tin/kể chuyện
đi theo preset; không thêm lựa chọn `style` giả vì SDK bỏ qua tham số này trên v3 Turbo.

## Bộ chạy và dữ liệu

- `assets/vieneu-runtime.json`: manifest tĩnh gồm 25 metadata, URL/size/SHA-256 của CPython embeddable,
  28 wheel CPU tối thiểu và 16 artifact model/codec/license. Không chứa embedding/ref codes/weights.
- `providers/vieneu_speech.py`: tải khi bấm nút, kiểm hash/size, staging + ZIP traversal/symlink/collision guard,
  nạp thử bằng process riêng, commit thư mục sau khi probe đạt. Lỗi trước commit giữ bản đang cài.
  Các artifact tải xong giữ trong cache; artifact đang tải dở bị bỏ khi hủy/lỗi, chưa có nối tiếp byte Range.
- `assets/vieneu-worker.py`: helper stdin/stdout JSON, CPU ONNX FP32, model giữ trong RAM giữa các câu/giọng;
  không tạo server/cổng mạng, vô hiệu kết nối socket và bật chế độ Hugging Face offline.
- Cài vào `models/voices/vieneu-3.8.7-<manifest-hash>/`, cache dùng `models/voices/downloads/`.
  Python và dependency nằm riêng; không sửa `.venv`, requirements Windows hoặc thư viện Whisper của ứng dụng.
  Wheel gốc giữ notices; không cài Gradio/librosa/torch hoặc những dependency chỉ cần cho SDK UI/cloning.
- Model commit `b5daee790bf7f94da74232259b4d8388dd2b80a7`, ONNX `onnx_update` FP32.
  Codec commit `ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae`.
  Không tự lấy main/latest khi cài trên máy khách. Cần đổi ID/cache khi đổi nội dung giọng/model trong tương lai.
- Trước khi mở worker mới, kiểm hash toàn bộ tệp đã cài. Khi worker còn sống và marker không đổi,
  dùng model đã xác minh trong RAM, chỉ kiểm tra trạng thái file cơ bản để tránh quét hàng nghìn tệp mỗi câu.
- Hủy/timeout/lỗi đọc sẽ đóng worker và bỏ file tạm của câu đang chạy; lần tiếp theo mở worker mới.
  Thoát ứng dụng đóng các worker VieNeu. Bộ quản lý AI đóng process của riêng nó khi đóng cửa sổ thư viện.
- Cache âm thanh dùng tên preset/engine/tốc độ/cao độ/khoảng nghỉ/nội dung; không lấy WAV của giọng khác.
  Âm thanh model 48 kHz được chuẩn hóa mono PCM16 24 kHz để dùng chung pipeline căn thời gian hiện có.

## Nguồn và phạm vi kiểm chứng

- [Model và công bố giấy phép](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo).
- [SDK 3.8.7](https://pypi.org/project/vieneu/3.8.7/).
- [Mã nguồn, preset và ghi chú sử dụng](https://github.com/pnnbao97/VieNeu-TTS).
- [Codec ONNX](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX).

Tác giả công bố model/preset Apache-2.0 và quyền dùng thương mại. Giữ LICENSE/NOTICE của model,
license wheel/CPython và nguồn trong `SOURCE.txt`; không biến quyền này thành cam kết cho giọng clone bên ngoài.

Đã chạy toàn bộ 25 preset bằng binary/model thật, socket worker bị khóa; kiểm PCM không trống và dùng cùng process.
Đã xuất MP4 giọng Adam bựa, hủy lúc đang sinh rồi chạy lại thành công, kiểm UI VI/EN/vùng miền native Windows.
Xem số đo tại `13-validation.md`. Chưa đánh giá cảm nhận/ngữ điệu qua nhiều kịch bản hay chạy trên máy khách,
không coi số đo quảng bá của tác giả là tốc độ của Video.O.T. Kiểm chứng EXE/bundle xem `14-windows-release.md`.
