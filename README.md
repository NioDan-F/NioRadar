# NioRadar

[Đọc bản tin AI và bán dẫn](https://niodan-f.github.io/NioRadar/)

## Đọc tin

- Chọn tiêu đề trong Tiêu điểm, Dòng tin hoặc Đã lưu để đọc bản tóm tắt tiếng Việt. Cuối bản tóm tắt có liên kết đến bài gốc.
- Trong Tiêu điểm, bấm điểm sáng trên radar, dùng mũi tên hoặc vuốt ngang để đổi bài.
- **Nóng nhất** là thứ tự mặc định. NioRadar ước tính độ nóng từ độ mới và số nguồn khác có tiêu đề tương đồng trong vòng 72 giờ. Điểm giảm một nửa sau 32 giờ. Các tiêu đề quá giống nhau được xếp cách ra để dành chỗ cho sự kiện khác. Đây là chỉ số ước tính, không đo lượt xem. Có thể chuyển sang **Mới nhất** hoặc **Cũ nhất**.
- **Làm mới** tải bản tin đã xuất bản gần nhất và giữ bộ lọc hiện tại. Nút này không khởi chạy tác vụ thu thập RSS. Nếu mất kết nối, trang giữ bản đang đọc.
- Tìm kiếm không dấu bằng phím `/`. Dùng `Esc` để đóng ô tìm kiếm hoặc bản tóm tắt. Bộ lọc Nguồn gốc cho phép chọn bài gốc tiếng Việt hoặc bản dịch. Biểu đồ từ khóa đếm theo 7 ngày lịch gần nhất tính đến lần cập nhật, theo giờ Việt Nam.
- Bài đã lưu và tùy chọn giao diện nằm trên trình duyệt hiện tại. Bài cũ được bổ sung bản tóm tắt nếu còn cùng đường dẫn trong bản tin. Với bài đã ra khỏi nguồn, NioRadar giữ liên kết ban đầu.

## Cách tạo bản tin

GitHub Actions cập nhật theo lịch 01:17, 07:17, 13:17 và 19:17 giờ Việt Nam (có thể trễ). Để chạy ngay, chọn Actions → Daily radar → Run workflow.

`update.py` đọc RSS trực tiếp từ VnExpress, GenK, Dân trí, Thanh Niên, Tuổi Trẻ, TechCrunch, Tom’s Hardware và NVIDIA. Tiêu đề từ Google News bổ sung tín hiệu xếp hạng. Chương trình chọn câu dẫn và các ý liên quan từ nội dung công khai của từng bài, loại câu trùng hoặc đoạn quảng cáo. Bài thiếu nội dung để rút ra ít nhất ba ý sẽ không xuất hiện trong bản tin mới. Nếu còn quá ít bài hoặc thiếu hẳn một chủ đề, bản đã triển khai được giữ nguyên.

Tin tiếng Anh được dịch khi tạo bản tin bằng [EnViT5 của VietAI](https://huggingface.co/VietAI/envit5-translation), [bản CTranslate2 int8](https://huggingface.co/luigi000/envit5-translation-ct2-int8) theo giấy phép OpenRAIL. Mô hình chạy trên CPU, không cần khóa API. Các tệp mô hình được kiểm tra SHA-256 và lưu bên ngoài thư mục công khai. Phần mềm giữ lại bản dịch và tóm tắt đã có nếu địa chỉ, tiêu đề, ngày đăng và mô tả RSS chưa đổi. Bản dịch, phần trích ý và việc nhóm chủ đề tự động đều có thể sai. Hãy đối chiếu bài gốc khi cần.

## Chạy tại máy

Mở `site/index.html` để đọc bản có sẵn. Để cập nhật và thử nút Làm mới, dùng Python 3.12 trong môi trường ảo rồi chạy ở thư mục dự án.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python update.py
python -m http.server 8000 --directory site
```

Lần đầu dịch bài mới cần tải khoảng 278 MB mô hình về `~/.cache/nioradar/envit5`. Biến `NIORADAR_MODEL` có thể đổi thư mục này. Giao diện dùng phông Inter lưu cục bộ theo [SIL Open Font License](site/fonts/OFL.txt).
