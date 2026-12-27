# NioRadar

[Đọc bản tin AI và chip](https://niodan-f.github.io/NioRadar/)

Dùng bộ lọc ngôn ngữ để ưu tiên tin Việt. Bấm ☆ để lưu bài trên trình duyệt đang dùng.

GitHub Actions lấy RSS lúc 01:17, 07:17, 13:17 và 19:17 giờ Việt Nam (có thể trễ). Chạy thủ công tại Actions → Daily radar → Run workflow. Nếu thiếu hẳn một chủ đề, lần triển khai trước được giữ nguyên.

Mở site/index.html để xem bản đã tải. Chạy python update.py với Python 3.10+ từ thư mục gốc để cập nhật bản cục bộ. Thêm nguồn trong feeds ở update.py. Tiêu đề giữ nguyên ngôn ngữ nguồn. Chủ đề được gắn theo từ khóa và nguồn nên đôi khi có tin ngoài chủ đề.
