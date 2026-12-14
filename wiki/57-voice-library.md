# Thư viện giọng đọc

Nguồn local ngày 14/12/2026; đã đóng gói trong bản 0.5.12.

Đã bổ sung **VieNeu v3 Turbo — 25 giọng Việt**, tải chung ~617 MiB, CPU offline; có lọc vùng miền.
Hướng dẫn và danh sách đúng SDK 3.8.7: [58 — VieNeu](58-vieneu-voices.md).

## Mở và sử dụng

- **Cài đặt AI → Chung → Âm thanh & giọng đọc → Thư viện giọng đọc**: quản lý,
  nghe thử, cập nhật danh sách online và tải model offline. Không tự đổi giọng của tác vụ đang chạy.
- Trong tùy chọn xử lý hoặc dưới bảng phụ đề: **Âm thanh & giọng đọc → Thư viện giọng đọc**.
  Chọn ngôn ngữ/bộ đọc/nam nữ, chọn một hàng, **Dùng giọng này**, rồi **Áp dụng**.
  Bật đọc phụ đề và Lưu / xuất lại video để tạo bản MP4 có giọng mới.
- **Tạo video từ ảnh → Thư viện giọng đọc** cũng dùng danh sách này.
- Ô tên giọng trong màn âm thanh giữ mã đã chọn. **Theo nam / nữ** bỏ lựa chọn tên riêng,
  trở về giọng mặc định theo ngôn ngữ và giới tính của bộ đọc.
- Lựa chọn lưu cùng nháp/tác vụ/dự án ảnh; mở lại không phải chọn lại. Đổi ngôn ngữ hoặc
  giới tính trong màn âm thanh sẽ xóa lựa chọn tên cũ để tránh đọc sai ngôn ngữ.
  Trong tác vụ phụ đề, chỉ dùng được giọng cùng ngôn ngữ dịch; có thể xem/nghe/tải giọng ngôn ngữ khác,
  nhưng cần đổi ngôn ngữ dịch ở tùy chọn tác vụ trước khi áp dụng. Dự án ảnh có thể đổi ngôn ngữ theo giọng đã chọn.
- Nhân vật cùng giới tính dùng giọng tên riêng đã chọn; nhân vật khác giới tính dùng
  giọng mặc định theo giới tính trong cùng bộ đọc. Không tự chuyển sang dịch vụ online.

## Các nguồn giọng

| Nguồn | Cách dùng | Trạng thái mạng |
| --- | --- | --- |
| Edge | Có 24 mục mặc định; bấm Cập nhật để lấy danh sách đang cung cấp. Chọn tên cụ thể, vùng/ngôn ngữ, nghe thử. | Cần Internet và cho phép tạo giọng online. Model không tải về được. |
| Piper | Bấm Tải để lấy model + bộ đọc độc lập lần đầu. Khi đã có có thể nghe, chọn, xuất video offline. | Tải cần Internet; đọc không cần mạng, GPU, CUDA hoặc Python riêng trên máy khách. |
| Windows | Bấm Quét để đọc danh sách giọng SAPI đang được bật trên máy, rồi chọn tên. | Quét và đọc đều offline; không giả định mọi máy có giọng Việt. |

Cập nhật Edge chỉ gửi yêu cầu lấy danh sách; không gửi phụ đề. Nghe thử online chỉ gửi văn bản
trong ô nghe thử sau khi người dùng bật cho phép và bấm Nghe thử. Giọng offline không gửi văn bản.
Đóng cửa sổ khi tải/nghe đang chạy sẽ yêu cầu hủy và chờ worker kết thúc trước khi giải phóng cửa sổ.
Mất mạng thì khóa cập nhật/download/nghe online/chọn Edge; giọng offline đã cài vẫn dùng được nếu bản quyền cho phép.

## Giọng offline hiện tích hợp

| Model | Ngôn ngữ | Giới tính theo nguồn | Tải model + config | Giấy phép dataset ghi trong model card |
| --- | --- | --- | --- | --- |
| VAIS1000 medium | Việt | Nguồn không ghi; không gán nhãn nam/nữ giả | 60,3 MiB | CC BY 4.0 |
| LJ Speech medium | Anh Mỹ | Nữ | 60,6 MiB | Public domain |
| Joe medium | Anh Mỹ | Nam | 60,3 MiB | CC0 |
| John medium | Anh Mỹ | Nam | 60,6 MiB | Public domain |

Bộ đọc chung khoảng 21,4 MiB nén, chỉ tải một lần. Danh sách không thêm model dataset Unknown
hoặc CC BY-NC-SA như 25hours_single, huayan và Ryan vào lựa chọn tải của sản phẩm.
VAIS1000 không xuất hiện khi lọc chỉ nam hoặc nữ vì nguồn không công bố giới tính.

Nguồn được khảo sát trực tiếp ngày 14/12/2026:

- [Edge TTS](https://github.com/rany2/edge-tts).
- [Piper standalone 2023.11.14-2](https://github.com/rhasspy/piper/releases/tag/2023.11.14-2).
- [VAIS1000](https://huggingface.co/rhasspy/piper-voices/blob/v1.0.0/vi/vi_VN/vais1000/medium/MODEL_CARD).
- [LJ Speech](https://huggingface.co/rhasspy/piper-voices/blob/v1.0.0/en/en_US/ljspeech/medium/MODEL_CARD).
- [Joe](https://huggingface.co/rhasspy/piper-voices/blob/v1.0.0/en/en_US/joe/medium/MODEL_CARD).
- [John](https://huggingface.co/rhasspy/piper-voices/blob/v1.0.0/en/en_US/john/medium/MODEL_CARD).

Nhãn giấy phép ở trên là thông tin dataset từ model card, không phải cam kết mọi điều khoản của
model/base/dịch vụ giống nhau. Cửa sổ có nút **Nguồn và giấy phép** mở đúng model card. Bản tải có
`SOURCE.txt` ghi nguồn/revision và tham chiếu bản quyền. Piper gốc MIT; thành phần eSpeak NG GPL-3.0.
Không đóng gói model/binary đã tải vào repository hoặc tự đổi quyền của chúng.

## Triển khai và kiểm tra

- `providers/voice_library.py`: catalogue có tên; Edge refresh theo thao tác, cache đã kiểm tra định dạng.
  Năm ngôn ngữ đang dùng trong ứng dụng: Việt, Anh, Trung, Nhật, Hàn. Số giọng online phụ thuộc dịch vụ.
- `providers/piper_speech.py`: tải Windows x64 độc lập, không sửa dependency/venv, không dùng torch/CUDA.
  Model ghim commit `375a0fe641dea077c2a47b4e9a056d6da521eed3` (tag v1.0.0) để tương thích runtime.
  **Không thay URL sang main**: một số model hiện tại yêu cầu Piper >=1.5.
- Mỗi model/config/archive có kích thước và SHA-256 cố định; staging kiểm tra ZIP trước giải nén,
  từ chối traversal/symlink/trùng tên, cài thay thế sau khi tải đủ. Hủy/lỗi không ghi đè model đang có;
  tệp tải xong giữ trong cache để dùng lại. Nút Kiểm tra / tải lại sửa file model/runtime hỏng.
- Lưu ở `models/voices/` của root ứng dụng; cache danh sách `cache/voices/edge-catalog.json`.
  Không tự tải khi mở thư viện. Audio đã tạo dùng cache theo engine/tên giọng/tốc độ/cao độ/khoảng nghỉ/nội dung.
- CLI chạy argv, cwd Unicode nhưng tham số tệp tương đối ASCII để hỗ trợ đường dẫn tiếng Việt có khoảng trắng.
  Đầu ra được chuẩn hóa mono PCM16 24 kHz để dùng chung căn thời gian/nhạc nền/xuất video hiện có.
- Giọng đọc thật đã kiểm tra bốn model offline, một giọng Edge mới và MP4 có giọng; chi tiết `13-validation.md`.
  Chưa đo chất lượng tự nhiên trên nhiều nội dung hoặc kiểm chứng máy khách/bản EXE mới trong lượt này.
