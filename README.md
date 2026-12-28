# NioRadar

[Đọc bản tin AI và bán dẫn](https://niodan-f.github.io/NioRadar/)

## Đọc tin

- Chuyển tin Tiêu điểm bằng nút mũi tên, bấm điểm sáng trên radar hoặc vuốt ngang trên điện thoại. Mục này ưu tiên tin tiếng Việt gần đây và đa dạng nguồn. Dòng tin bên dưới vẫn có đủ các bài.
- Tìm tiêu đề hoặc tên nguồn có dấu hay không dấu. Trên máy tính, nhấn `/` để tìm nhanh và `Esc` để đóng tìm kiếm.
- Lọc theo AI, bán dẫn, ngôn ngữ và nguồn. Chọn một từ khóa nổi bật để xem các bài có từ đó trong tiêu đề. Mỗi biểu đồ đếm số bài theo 7 ngày lịch gần nhất, tính đến lần cập nhật theo giờ Việt Nam.
- Nhấn biểu tượng đánh dấu để lưu hoặc bỏ lưu. Bài đã lưu, ngôn ngữ và chế độ sáng/tối nằm trên trình duyệt hiện tại. Xóa dữ liệu trang sẽ xóa các lựa chọn này.

## Cập nhật

GitHub Actions lấy RSS lúc 01:17, 07:17, 13:17 và 19:17 giờ Việt Nam (có thể trễ). Để chạy thủ công, vào Actions → Daily radar → Run workflow. Nếu thiếu hẳn một chủ đề, lần triển khai trước được giữ nguyên.

Mở `site/index.html` để xem bản đã tải. Chạy `python3 update.py` với Python 3.10+ từ thư mục gốc để cập nhật bản cục bộ. Thêm nguồn trong `feeds` ở `update.py`. Tiêu đề giữ nguyên ngôn ngữ nguồn. Nhãn ngôn ngữ và chủ đề dựa trên nguồn và từ khóa nên đôi khi có thể chưa chính xác.

Giao diện chạy trực tiếp từ thư mục `site`, không cần bước biên dịch. Phông Inter được lưu cục bộ với [giấy phép SIL Open Font License](site/fonts/OFL.txt).
