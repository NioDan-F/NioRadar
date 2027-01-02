import gzip
import unittest
from urllib.parse import urlsplit

from sources import EXTRA_FEEDS, decode_payload, feed_limit


class PublisherTests(unittest.TestCase):
    def test_direct_feeds(self):
        urls = set()
        for source, url, language, selector in EXTRA_FEEDS:
            with self.subTest(url=url):
                self.assertEqual(urlsplit(url).scheme, 'https')
                self.assertNotIn(url, urls)
                urls.add(url)
                self.assertTrue(source and selector)
                self.assertIn(language, {'en', 'vi'})
                self.assertGreater(feed_limit(source), 0)
                if language == 'en':
                    self.assertLessEqual(feed_limit(source), 10)

    def test_implicit_gzip(self):
        payload = '<p>Điểm nóng hôm nay</p>'.encode()
        self.assertEqual(decode_payload(payload), payload)
        self.assertEqual(decode_payload(gzip.compress(payload)), payload)

    def test_compressed_response_limit(self):
        with self.assertRaises(ValueError):
            decode_payload(gzip.compress(b'x' * 5_000_001))

    def test_newsroom(self):
        from sources import newsroom
        from update import published
        raw = b'<a href="/news/claude"><time>Jan 1, 2027</time><span>Introducing Claude</span></a>'
        items = list(newsroom(raw + raw + b'<a href="/news/bad">No date</a>'))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].findtext('link'), 'https://www.anthropic.com/news/claude')
        self.assertEqual(published(items[0].findtext('pubDate')), 1798761600)

    def test_newsroom_date_outside_headline(self):
        from sources import newsroom
        from update import published
        raw = (b'<li><a href="/claude-release">New Claude release</a><time>Dec 21, 2026</time></li>'
               b'<li><a href="/news/no-date">No date available</a></li>')
        entries = list(newsroom(raw))
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].findtext('title'), 'New Claude release')
        self.assertEqual(published(entries[0].findtext('pubDate')), published('2026-12-21T00:00:00Z'))

    def test_deepmind_redirects_only_to_google_blog(self):
        from update import allowed_redirect
        origin = 'https://deepmind.google/blog/story/'
        target = 'https://blog.google/technology/ai/story/'
        self.assertTrue(allowed_redirect(origin, target))
        self.assertTrue(allowed_redirect(origin, origin + 'more/'))
        for bad in ['http://blog.google/news', 'https://blog.google.evil.invalid/news',
                    'https://blog.google:444/news', 'https://guest@blog.google/news',
                    'https://blog.google/']:
            self.assertFalse(allowed_redirect(origin, bad))
        self.assertFalse(allowed_redirect('https://vnexpress.net/story', target))
        self.assertFalse(allowed_redirect(target, 'https://elsewhere.invalid/story'))
