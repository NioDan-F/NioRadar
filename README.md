# NioRadar

[![Daily radar](https://github.com/NioDan-F/NioRadar/actions/workflows/news.yml/badge.svg)](https://github.com/NioDan-F/NioRadar/actions/workflows/news.yml)

**Daily AI and semiconductor news | Bản tin AI và bán dẫn tự động bằng tiếng Việt.**

🔗 **Đọc trực tuyến:** https://niodan-f.github.io/NioRadar/

## Tính năng chính

- **Tự động cập nhật mỗi 2 giờ** bằng GitHub Actions (`cron: '17 */2 * * *'`) và triển khai trực tiếp lên GitHub Pages.
- **Thu thập trực tiếp từ nguồn chính thống & báo công nghệ:**
  - **Trong nước:** VnExpress, GenK, Dân trí, Tuổi Trẻ, Thanh Niên, Znews, VOV.
  - **Quốc tế:** TechCrunch (AI), Tom's Hardware, NVIDIA Blog, Semiconductor Engineering, ExtremeTech.
  - **Nguồn hãng (Official):** OpenAI, Google DeepMind, AMD, Anthropic.
- **Dịch Anh → Việt ngay khi build:** Sử dụng mô hình **VietAI EnViT5** lượng tử hóa (`ctranslate2` + `sentencepiece`, kiểm tra SHA-256 từng file trọng số) chạy cục bộ trên GitHub Actions — không gửi dữ liệu sang dịch vụ dịch trả phí bên ngoài.
- **Lọc, chấm điểm & tóm tắt:** Tự động trích xuất nội dung bài viết, loại trùng lặp, xếp hạng theo chủ đề AI/bán dẫn và giữ tên model/phiên bản chính xác.
- **Giao diện PWA tĩnh:** Cài đặt được lên màn hình chính, hỗ trợ đọc offline qua service worker (`site/sw.js`).

## Cấu trúc dự án

```text
├── .github/workflows/news.yml   # Lịch build, kiểm thử và deploy GitHub Pages
├── sources.py                   # Danh sách nguồn tin, parser newsroom Anthropic & giới hạn fetch
├── extract.py                   # Làm sạch HTML, tách đoạn và tóm tắt bài viết
├── ranking.py                   # Chấm điểm, phân loại AI/bán dẫn và lọc tin
├── translate.py                 # Dịch Anh → Việt bằng VietAI EnViT5 (ct2-int8)
├── update.py                    # Pipeline chính xuất bản site/news.js
├── site/                        # Web app tĩnh & PWA (HTML/CSS/JS, service worker, icons)
├── tests/                       # Unit test Python, test cache Node và kiểm tra reader bằng Chromium
└── requirements.txt             # Phụ thuộc Python (ctranslate2, sentencepiece, lxml)
```

## Chạy và kiểm thử cục bộ

Yêu cầu Python 3.12+ (và Node.js để chạy test cache/reader):

```bash
python -m pip install -r requirements.txt

# Chạy kiểm thử
python -m unittest discover -s tests
node tests/cache.cjs

# Tạo bản tin mới (lần đầu sẽ tải mô hình EnViT5 ~cache vào ~/.cache/nioradar/envit5)
python update.py

# Kiểm tra dữ liệu xuất bản và JS
python tests/validate_site.py
```

## Tác giả

**Quyet Ba ([@NioDan-F](https://github.com/NioDan-F))**