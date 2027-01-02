from unittest import TestCase
from unittest.mock import patch
import json
import lxml.html

import discover
from channels import publication_date, chip_reports
from update import fingerprint


class CatalogTests(TestCase):
    def test_placeholder_never_becomes_a_date(self):
        page = lxml.html.fromstring('<html><script>{"datePublished":"[launch date]"}</script><main>December 28, 2026</main></html>')
        self.assertEqual(publication_date(page),'2026-12-28')
        self.assertIsNone(publication_date(lxml.html.fromstring('<main>[launch date]</main>')))

    def test_chip_reports_keep_attribution(self):
        html = b'<article><a href="/tech/story"><h3>TSMC factories</h3></a><time datetime="2026-12-29"></time></article>'
        rows = list(chip_reports(html+html))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].findtext('link'),'https://www.tomshardware.com/tech/story')

    def test_trending_only_keeps_matching_repositories(self):
        row = '<article class="Box-row"><h2><a href="/org/project">name</a></h2><p>{}</p><span>142 stars today</span></article>'
        hits = discover.trending((row.format('LLM inference') + row.format('Maps')).encode())
        self.assertEqual([x['today'] for x in hits],['142'])

    def test_model_dates_and_visibility(self):
        model = dict(id='google/test',createdAt='2027-01-01T00:00:00Z')
        data = [model,dict(model,id='google/private',private=True),dict(model,id='google/old',createdAt='2025-01-01T00:00:00Z')]
        self.assertEqual([x['id'] for x in discover.models(lambda _:json.dumps(data),1798761600)],['google/test'])

    def test_revised_article_even_with_identical_title(self):
        self.assertNotEqual(fingerprint('AI',1,'intro','before'),fingerprint('AI',1,'intro','after'))

    def test_week_excludes_old_and_groups_duplicate_reporting(self):
        item = dict(date=999999,event='a',id='a',tags=['AI','Chip'],source='Znews',coverage=1)
        stats = discover.week([item,dict(item,id='b'),dict(item,event='c',date=1)],1000000)
        self.assertEqual((stats['articles'],stats['events'],stats['ids']),(2,1,['a']))
