import unittest

from translate import clean_vi, protect, usable_translation


class TranslationTests(unittest.TestCase):
    def test_protected_names_domains_and_lost_markers(self):
        source = 'Anthropic and Perplexity Computer launch a tool at news.example.ai'
        masked, names = protect(source)
        self.assertNotIn('Anthropic', masked)
        self.assertNotIn('news.example.ai', masked)
        decoded = 'vi: NRX0 và NRX1 ra mắt công cụ ở NRX2 .'
        self.assertEqual(clean_vi(decoded, source, names),
                         'Anthropic và Perplexity Computer ra mắt công cụ ở news.example.ai.')
        self.assertEqual(clean_vi(decoded.replace('NRX0', ''), source, names), '')
        self.assertEqual(protect('Anthropic tests NRX0')[1], {})
        self.assertEqual(protect('Anthropic.com')[0], 'NRX0')

    def test_terminology_uses_context(self):
        self.assertEqual(clean_vi('Nhân viên AI và điệp viên Claude', 'AI and Claude agents'),
                         'Tác nhân AI và tác nhân Claude')
        self.assertEqual(clean_vi('Nhân viên AI', 'AI employees'), 'Nhân viên AI')
        self.assertEqual(clean_vi('Máy gia tốc AI', 'AI accelerator'), 'Bộ tăng tốc AI')
        self.assertEqual(clean_vi('Mở " Chat GPT " .'), 'Mở “ChatGPT”.')

    def test_localized_numbers_keep_values_and_units(self):
        for source, result in [
            ('NVIDIA invests $1.5 billion', 'NVIDIA đầu tư 1,5 tỷ USD'),
            ('Startup reaches $1.2B', 'Công ty đạt 1,2 tỷ đô la'),
            ('10,000 GPUs at 2.5 GHz', 'Có 10.000 GPU ở tốc độ 2,5 GHz'),
            ('19 percent faster', 'Nhanh hơn 19%'),
            ('First 3nm chip', 'Chip 3 nm đầu tiên'),
        ]:
            with self.subTest(result=result):
                self.assertTrue(usable_translation(source, result))

    def test_number_and_name_errors_are_rejected(self):
        for source, result in [
            ('New model costs $1.5 billion', 'Mô hình mới có giá 15 tỷ USD'),
            ('New model costs $1.5 billion', 'Mô hình mới có giá 1,5 triệu USD'),
            ('Chip runs at 3 GHz', 'Chip chạy ở tốc độ 3 MHz'),
            ('Power consumption is 25 mW', 'Mức tiêu thụ điện là 25 MW'),
            ('AMD reports 25% growth', 'AMD tăng trưởng 25'),
            ('Reported growth: -5%', 'Mức tăng trưởng công bố là 5%'),
            ('Anthropic launches an AI agent', 'Nhân loại ra mắt tác nhân AI'),
            ('AI startup', ''),
        ]:
            with self.subTest(result=result):
                self.assertFalse(usable_translation(source, result))


    def test_product_subtitles_preserve_exact_names_and_versions(self):
        from translate import translate_headline
        original = 'Gemini Decision 2: A frontier decision model'
        title = translate_headline(original, 'Mô hình quyết định')
        self.assertEqual(title, 'Gemini Decision 2: Mô hình ra quyết định tiên tiến')
        self.assertTrue(usable_translation(original, title))
        self.assertEqual(translate_headline(original + ' for research', 'other'), 'other')
        self.assertEqual(translate_headline('Gemini: A frontier unknown model', 'other'), 'other')

    def test_model_and_chip_terms_require_original_context(self):
        self.assertEqual(clean_vi('Nút quá trình mới', 'A new process node'), 'Tiến trình sản xuất mới')
        self.assertEqual(clean_vi('Nút xử lý mới', 'A new button'), 'Nút xử lý mới')
        self.assertEqual(clean_vi('Cửa sổ bối cảnh dài', 'A long context window'), 'Cửa sổ ngữ cảnh dài')
