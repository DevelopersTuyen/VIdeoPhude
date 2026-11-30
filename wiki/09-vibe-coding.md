# Quy trình vibe code

## Một phiên làm việc

1. Đọc `AGENTS.md`, trang trạng thái và task ưu tiên trong backlog.
2. Chọn kết quả nhỏ có thể chạy; xác định input/output và điều kiện nghiệm thu.
3. Đọc mã liên quan, triển khai xuyên suốt UI/service/adapter khi task cần.
4. Chạy kiểm tra phù hợp; mock dependency ngoài trong unit test, ghi riêng thử nghiệm thật.
5. Xem lại lỗi và diff; cập nhật status/backlog theo bằng chứng đã có.
6. Bàn giao ngắn: thay đổi gì, chạy lệnh nào, kết quả nào, còn giới hạn gì.

Nếu task quá lớn, chia theo hành vi người dùng, ví dụ “chọn video và xem duration”
trước “dịch video có giọng đọc”. Không cần xây mọi class/provider trước khi có luồng chạy đầu tiên.

## Prompt mở đầu phiên

```text
Đọc AGENTS.md, wiki/10-status.md và wiki/08-roadmap.md.
Tiếp tục task chưa hoàn thành đầu tiên theo thứ tự phụ thuộc.
Triển khai một lát cắt có thể chạy và kiểm chứng, cập nhật trạng thái sau khi xong.
Không tự tải model hoặc bật dịch vụ online chỉ để mở app.
```

Workflow hiện tại ưu tiên URL 7 bước theo `12-url-workflow.md`. Khi chọn task, kiểm tra
các mục `[-]` trong backlog và phạm vi nghiệm thu trước; không quay lại dựng khung 8 module cũ.

## Prompt task cụ thể

```text
Thực hiện F01 theo wiki/08-roadmap.md.
Đọc thêm wiki/03-architecture.md và wiki/07-data.md.
Tạo parser cấu hình và kiểm tra môi trường theo tính năng; nối thông báo vào UI.
Kiểm thử validation bằng dữ liệu tổng hợp, không cần model AI.
Cập nhật wiki/10-status.md với các lệnh kiểm chứng thực tế.
```

## Prompt giao diện

```text
Hoàn thiện màn hình Video Translator theo Ảnh giao diện/download.svg
và wiki/05-interface.md. Dùng PySide6, giữ xử lý nặng ngoài main thread.
Chỉ bật những thao tác đã có engine thực. Kiểm tra resize và thông báo lỗi.
```

## Prompt sửa lỗi

```text
Đọc trạng thái và mã liên quan. Tái hiện lỗi sau: <mô tả + lệnh + log>.
Xác định nguyên nhân, sửa phạm vi cần thiết và kiểm tra hành vi lỗi cùng luồng thành công.
Không thay công nghệ hoặc viết lại toàn bộ pipeline nếu chưa có bằng chứng cần thiết.
```

## Mẫu bàn giao

```text
Task:
Hành vi đã chạy được:
File/module chính:
Lệnh kiểm chứng và kết quả:
Chưa xác minh / giới hạn:
Task tiếp theo:
```

Không dùng “đã hoàn thành” cho code chưa nối vào luồng hoặc dữ liệu demo giả kết quả AI.
Không cần hỏi lại các lựa chọn nhỏ đã được stack và kiến trúc này định hướng.
