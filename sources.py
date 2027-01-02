"""Additional direct publisher feeds for the Vietnamese edition."""

import gzip
import io
import re
import datetime as dt
import xml.etree.ElementTree as ET
import lxml.html

from channels import CHANNELS

OFFICIAL = {
    **CHANNELS,
    'OpenAI': 'https://openai.com/news/rss.xml',
    'Google DeepMind': 'https://deepmind.google/blog/rss.xml',
    'AMD': 'https://ir.amd.com/news-events/press-releases/rss',
    'Anthropic': 'https://www.anthropic.com/news',
}


def newsroom(raw):
    """Convert dated articles from Anthropic's news index into RSS-like entries."""
    doc = lxml.html.fromstring(raw.decode('utf-8', errors='replace'))
    seen = set()
    for a in doc.xpath('//a[@href]'):
        path = a.get('href').removeprefix('https://www.anthropic.com')
        if path in seen or not re.fullmatch(r'/(?:news/|research/)?[A-Za-z0-9-]+/?', path):
            continue
        # The date may be outside the headline link, in the same list item.
        # Never take a date from the entire page or a neighbouring story.
        card = next(iter(a.xpath('ancestor::*[self::li or self::article][1]')), a)
        parts = [' '.join(t.split()) for t in card.itertext() if t.strip()]
        stamp = card.xpath('.//time/@datetime')
        try:
            if stamp:
                date = dt.date.fromisoformat(stamp[0][:10])
            else:
                value = next(t for t in parts if re.fullmatch(r'[A-Z][a-z]{2} \d{1,2}, \d{4}', t))
                date = dt.datetime.strptime(value, '%b %d, %Y').date()
        except (ValueError, StopIteration):
            continue
        titles = a.xpath('.//h2|.//h3|.//h4')
        title = titles[0].text_content().strip() if titles else ' '.join(a.text_content().split())
        title = re.sub(r'^[A-Z][a-z]{2} \d{1,2}, \d{4}\s*', '', title)
        if not 12 <= len(title) <= 160 or title.endswith('.'):
            continue
        item = ET.Element('item')
        ET.SubElement(item, 'title').text = title
        ET.SubElement(item, 'link').text = 'https://www.anthropic.com' + path
        ET.SubElement(item, 'pubDate').text = date.strftime('%d %b %Y 00:00:00 +0000')
        descriptions = [t for t in parts if len(t) > len(title) and t.endswith('.')]
        if descriptions:
            ET.SubElement(item, 'description').text = descriptions[0]
        seen.add(path)
        yield item



# Same tuple shape as update.FEEDS: outlet, URL, language, article body class.
# Keep Tuổi Trẻ's name identical across sections for coverage deduplication.
EXTRA_FEEDS = [
    ('Znews', 'https://znews.vn/rss/cong-nghe.rss', 'vi', 'the-article-body'),
    ('VOV', 'https://vov.vn/rss/cong-nghe.rss', 'vi', 'article-content'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/khoa-hoc.rss', 'vi', 'detail-content'),
    ('Semiconductor Engineering', 'https://semiengineering.com/feed/', 'en', 'post_cnt'),
    ('ExtremeTech', 'https://www.extremetech.com/feed', 'en', 'editor-content'),
]


def feed_limit(name):
    """Limit new translation work on the scheduled runner."""
    if name == 'Google DeepMind':
        return 10
    if name in OFFICIAL:
        return 5
    return 10 if name in ('Semiconductor Engineering', 'ExtremeTech') else 17


def decode_payload(raw):
    """Some publishers send gzip even when identity encoding is requested."""
    if not raw.startswith(b'\x1f\x8b'):
        return raw
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        data = stream.read(5_000_001)
    if len(data) > 5_000_000:
        raise ValueError('Publisher response exceeds size limit')
    return data
