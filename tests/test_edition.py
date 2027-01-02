"""Regression tests covering daily story grouping and partial feed outages."""
import json
from unittest import TestCase
from unittest.mock import patch

import update
from ranking import rank, DAY


def story(name, title, age=0, lang='vi'):
    return dict(title=title, source=name, date=100 * DAY - age, url='https://' + name + '/a',
                originalLang=lang, tags=['AI'], vi=True, summary=['Giới thiệu', 'Một', 'Hai'])


class EditionResilience(TestCase):
    def test_grouping_across_languages_and_dates(self):
        headline = 'Hãng phần mềm thử nghiệm mô hình trợ lý điều khiển máy tính tại Hà Nội'
        a = story('VnExpress', headline, 90)
        b = story('NVIDIA', headline + ' hôm qua', 0, 'en')
        c = story('GenK', 'Hãng phần mềm ra mắt vi xử lý mới cho máy tính tại TP HCM')
        old = story('Znews', headline, 4 * DAY)
        rank([b, c, old, a], [], 100 * DAY)
        self.assertEqual(a['event'], b['event'])
        self.assertNotEqual(a['event'], c['event'])
        self.assertNotEqual(a['event'], old['event'])
        self.assertGreater(a['heat'], b['heat'])
        self.assertEqual(a['coverage'], 1)
        self.assertEqual(c['coverage'], 0)
        self.assertEqual(len({x['id'] for x in (a,b,c,old)}), 4)

    def test_ranking_keeps_article_id_across_refreshes(self):
        article = story('GenK', 'Hội nghị công nghệ bán dẫn tại Hà Nội')
        rank([article], [], 100 * DAY)
        ident = article['id']
        article['title'] += ' lần thứ hai'
        rank([article], [], 101 * DAY)
        self.assertEqual(article['id'], ident)

    def test_translation_failure_keeps_native_news(self):
        domestic = story('VOV', 'Ra mắt chip mới')
        foreign = story('ExtremeTech', 'New chips', lang='en')
        foreign['vi'] = False
        with patch.object(update, 'translate', side_effect=TimeoutError):
            self.assertEqual(update.localize([foreign, domestic]), [domestic])

    def test_published_cache_is_checked(self):
        a = story('VnExpress', 'Tin')
        a['url'] = 'https://vnexpress.net/abc'
        bad = dict(a, url='https://external.invalid/abc')
        missing = dict(a, url='https://vnexpress.net/xyz', summary=['Một câu'])
        self.assertEqual(list(update.load_edition('const news='+json.dumps({'items':[a,bad,missing]}))),[a['url']])

    def test_topics(self):
        self.assertEqual(update.tags_for('Ai cũng làm được'), [])
        self.assertEqual(update.tags_for('Chiplet cho FPGA và GPU'), ['Chip'])
        self.assertEqual(update.tags_for('Tạo chatbot với GPU RTX'), ['Chip','AI'])


    def test_report_separates_archived_and_live_coverage(self):
        fresh = story('Google DeepMind', 'Current', 3600)
        old = dict(fresh, url='https://deepmind.google/blog/old/', date=fresh['date'] - DAY)
        report = update.edition_report([[fresh], [fresh]], [fresh], [fresh, old], 100 * DAY)
        self.assertIn('| Google DeepMind | 1 | 1 | 2 | 1.0 giờ |', report)
        self.assertIn('| AMD | 0 | 0 | 0 | — |', report)

    def test_timeout_then_success(self):
        with patch.object(update, 'fetch_once', side_effect=[TimeoutError, b'ok']), patch.object(update.time, 'sleep') as sleep:
            self.assertEqual(update.download('https://example.org/'), b'ok')
            sleep.assert_called_once_with(1)

    def test_aligned_english_sentences(self):
        item = story('Google DeepMind', 'Title', lang='en')
        item.update(vi=False, summary=['a','b','c','d'])
        with patch.object(update, 'translate', return_value={'Title':'Tiêu đề','a':'Một','b':'','c':'Hai','d':'Ba'}), patch.object(update, 'usable_translation', side_effect=lambda a,b: bool(b)):
            result = update.localize([item])[0]
        self.assertEqual(result['english']['summary'], ['a','c','d'])
        self.assertEqual(result['summary'], ['Một','Hai','Ba'])

    def test_recover_limits_translation_to_four_verified_pairs(self):
        item = story('Tom’s Hardware','Chip', lang='en')
        item.update(vi=False,restored=True,summary=['bad','first','second','third','fourth','fifth'])
        with patch.object(update, 'translate', side_effect=lambda lines:{s:s for s in lines}), patch.object(update, 'usable_translation', side_effect=lambda a,b:a!='bad'):
            restored = update.localize([item])[0]
        self.assertEqual(restored['english']['summary'], ['first','second','third','fourth'])
        self.assertEqual(restored['english']['summary'],restored['summary'])
