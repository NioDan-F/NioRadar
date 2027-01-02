from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import update
from channels import index_items, arxiv_entries


class NewChannels(TestCase):
    def test_index_uses_only_publisher_paths(self):
        listing = b'<a href="https://other.invalid/news/x">X</a><a href="/news/demo">Demo</a>'
        fetch = Mock(return_value=b'<h1>New model</h1><time datetime="2027-01-01"></time>')
        pairs = list(index_items('Mistral AI',listing,fetch))
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0][0].findtext('pubDate'),'2027-01-01')
        fetch.assert_called_once_with('https://mistral.ai/news/demo')

    def test_paper_uses_feed_date_and_original_abstract(self):
        rss = b"""<rss><channel><pubDate>Fri, 01 Jan 2027 00:00:00 GMT</pubDate>
        <item><title>Paper</title><link>http://arxiv.org/abs/2701.00001</link>
        <description>arXiv:2701.00001 Abstract: Research overview.</description></item>
        <item><link>https://example.org/abs/2701.12345</link></item></channel></rss>"""
        rows = list(arxiv_entries(rss))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].findtext('description'),'Research overview.')
        self.assertEqual(update.published(rows[0].findtext('pubDate')),1798761600)

    def test_no_retries_for_permanent_errors(self):
        err = HTTPError('https://example.org/feed', 404, 'missing', {}, None)
        with patch.object(update, 'fetch_once', side_effect=err) as call:
            with self.assertRaises(HTTPError):
                update.download('https://example.org/feed')
            self.assertEqual(call.call_count, 1)

    def test_mistral_date_from_matching_card(self):
        listing = b'<a href="/news/demo"><span>Demo</span>December 3, 2026 By Mistral</a>'
        fetch = Mock(return_value=b'<script>{"datePublished":"[launch date]"}</script><main><h1>Research report</h1></main>')
        row = next(index_items('Mistral AI',listing,fetch))[0]
        self.assertEqual(row.findtext('pubDate'),'2026-12-03')
