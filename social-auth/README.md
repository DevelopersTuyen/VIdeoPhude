# Kết nối Fanpage cho Video.O.T

> Mẫu API cũ đã ngừng dùng trong luồng đăng hiện tại. Không cần triển khai để sử dụng OpenClaw.
> Xem [hướng dẫn OpenClaw](../wiki/54-openclaw-publishing.md).

Dịch vụ Google Apps Script riêng, giữ Facebook App Secret phía chủ sản phẩm.
Không dùng chung `Code.gs` với license-server.

Hướng dẫn cấu hình developer, triển khai `/exec`, đóng gói cấu hình và chạy thử:
[wiki/53-social-publishing.md](../wiki/53-social-publishing.md).

Kiểm tra logic giao thức: `node --test social-auth/tests/broker.test.cjs`.
Không có key hay token thật trong thư mục này.
