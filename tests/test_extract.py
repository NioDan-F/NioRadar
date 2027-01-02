import unittest

from extract import paragraphs, sentences, summarize


class ExtractionTests(unittest.TestCase):
    def test_article_body_beats_embedded_related_story(self):
        fact = "Nhà máy tại miền Trung dự kiến bắt đầu sản xuất từ tháng sau."
        noise = "Tin không liên quan này có rất nhiều từ nhưng cần được loại bỏ."
        raw = f"""
          <article><p>{noise}</p>
            <div id="article-body">
              <p>{fact}</p>
              <p hidden>{noise}</p>
              <aside><p>{noise}</p></aside>
              <p aria-hidden="true">{noise}</p>
              <div class="related-news"><p>{noise}</p></div>
              <div class="wp-block-embed"><p>{noise}</p></div>
            </div>
          </article>"""
        self.assertEqual(paragraphs(raw), [fact])
        self.assertEqual(paragraphs(raw, 'missing-class'), [])

    def test_single_rss_paragraph_and_wordpress_tail(self):
        fact = "This round of investment covers the cost of a new research lab."
        self.assertEqual(paragraphs(f'<p>{fact}</p>', fragment=True), [fact])
        self.assertEqual(paragraphs(f'<p>{fact}</p><p>The post Example appeared first on Our Technology Blog.</p>',
                                    fragment=True), [fact])

    def test_abbreviations_quotes_and_numbers(self):
        one = 'U.S. chip company Example announced a 2.5 billion dollar deal.'
        two = 'The CEO of Example said, “Production will start next spring.”'
        three = 'PGS. Nguyễn Văn A cho biết thiết kế này vẫn trong giai đoạn thử nghiệm.'
        self.assertEqual(list(sentences(' '.join([one, two, three]))), [one, two, three])
        self.assertEqual(list(sentences('VOV.VN - ' + three)), [three])
        self.assertEqual(list(sentences(three[:-2] + '...')), [])

    def test_no_padded_or_partial_summaries(self):
        first = 'Các nhà khoa học vừa thử nghiệm thành công một vi mạch mới.'
        repeated = 'Ngày 16 tháng 5, các nhà khoa học vừa thử nghiệm thành công một vi mạch mới.'
        other = 'Mỗi con chip được sản xuất có kích thước nhỏ hơn một đầu ngón tay.'
        self.assertEqual(summarize('Vi mạch mới', first, [first, repeated, other]), [])
        extra = 'Kế hoạch sản xuất hàng loạt dự kiến được công bố vào đầu năm tới.'
        self.assertEqual(summarize('Vi mạch mới', first, [repeated, other, extra]),
                         [first, other, extra])


    def test_prose_without_article_landmark(self):
        from extract import public_story_text
        import lxml.html
        text = 'The manufacturer launched three processors for laptop computers in December.'
        html = f'<p>{text}</p><h1>Processors</h1><section><p>{text}</p></section><footer><p>{text} Footer</p></footer><aside><p>{text} Sidebar</p></aside>'
        self.assertEqual(public_story_text(lxml.html.fromstring(html)),[text])

    def test_headline_match_does_not_select_unrelated_sections(self):
        from extract import matching_prose
        import lxml.html
        a = 'Chip designers announced a new graphics processor in December.'
        b = 'The graphics processor will initially ship in small quantities.'
        html = f'<div><p>{a}</p><p>{b}</p></div><aside><p>{a}</p><p>{b}</p></aside>'
        doc = lxml.html.fromstring(html)
        self.assertEqual(matching_prose(doc,'Graphics processor production'),[a,b])
        self.assertEqual(matching_prose(doc,'Independent software developers'),[])
