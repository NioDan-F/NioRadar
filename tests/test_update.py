import datetime
import unittest
from unittest.mock import patch

import update


class EditionTests(unittest.TestCase):
    def test_extracts_different_facts_and_skips_noise(self):
        raw = """<article class="fck_detail">
            <p>Hãng công bố bộ xử lý mới cho trung tâm dữ liệu vào ngày hôm qua.</p>
            <p>Những bộ xử lý này sử dụng công nghệ sản xuất 3 nm và có 16 nhân.</p>
            <p>Việc sản xuất hàng loạt dự kiến sẽ bắt đầu vào quý III năm tới.</p>
            <p>Những bộ xử lý này sử dụng công nghệ sản xuất 3 nm và có 16 nhân.</p>
            <figure><p>Đoạn chú thích hình minh họa được loại khỏi nội dung chính của bài.</p></figure>
            <aside><p>Nội dung của bài khác không xuất hiện trong bản tóm tắt này.</p></aside>
            </article>"""
        body = update.paragraphs(raw, 'fck_detail')
        result = update.summarize('Chip mới', body[0], body)
        self.assertEqual(result, body[:3])
        self.assertFalse(update.summarize('Chip mới', 'Chỉ có một tiêu đề', []))

    def test_language_and_links(self):
        self.assertEqual(update.tags_for('Ai đang dẫn đầu ngành bán dẫn?'), ['Chip'])
        self.assertEqual(update.tags_for('Chip AI mới'), ['Chip', 'AI'])
        self.assertTrue(update.valid_link('https://www.example.org/story', 'example.org'))
        self.assertFalse(update.valid_link('https://example.org.bad/story', 'example.org'))
        self.assertFalse(update.valid_link('http://127.0.0.1/secret', 'example.org'))
        self.assertFalse(update.usable_translation('AMD costs $184', 'AMD có giá 184 đồng'))
        self.assertFalse(update.usable_translation('30 GPUs', 'Có 300 GPU'))
        self.assertTrue(update.usable_translation('30 GPUs', 'Có 30 GPU'))
        self.assertFalse(update.usable_translation('English', 'A title in English'))

    def test_dates(self):
        target = datetime.datetime(2026, 12, 27, 17, 27, tzinfo=update.VN)
        for raw in ['12/27/2026 5:27:00\u202fPM','Sun, 27 Dec 2026 17:27:00 +07',
                    'Sun, 27 Dec 26 10:27:00 +0000']:
            self.assertEqual(update.published(raw), target.timestamp())

    def test_heat_counts_distinct_publishers_not_reposts(self):
        now = 2_000_000
        item = dict(title='Nhà máy chế tạo chip bắt đầu sản xuất', source='GenK', url='a', date=now-3600)
        latest = dict(title='Trung tâm mới mở cửa', source='B', url='b', date=now)
        signals = [(item['title'], source, now) for source in ['GenK.vn','Báo ABC','ABC','ABC']]
        signals.append((item['title'], 'Expired', now-6*86400))
        ranked = update.rank([latest, item], signals, now)
        self.assertEqual(ranked[0]['url'], 'a')
        self.assertEqual(ranked[0]['coverage'], 1)
        self.assertEqual(ranked[1]['coverage'], 0)

    def test_bad_translation_is_not_published_as_vietnamese(self):
        rows = [dict(vi=False,title='English',summary=['one','two','three'])]
        with patch.object(update, 'translate', side_effect=lambda lines: {s:s for s in lines}):
            self.assertEqual(update.localize(rows), [])


if __name__ == '__main__':
    unittest.main()
