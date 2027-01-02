"""Direct publisher indexes and feeds. Only use dates provided by the publisher."""
import re
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET
import lxml.html
from extract import plain

CHANNELS = {
    'Hugging Face': 'https://huggingface.co/blog/feed.xml',
    'Microsoft Research': 'https://www.microsoft.com/en-us/research/feed/',
    'Meta AI': 'https://about.fb.com/feed/',
    'Mistral AI': 'https://mistral.ai/news/',
    'arXiv': 'https://rss.arxiv.org/rss/cs.AI',
    'Intel': 'https://ir.intel.com/news-events/press-releases/rss',
    'TSMC': 'https://pr.tsmc.com/english/latest-news',
}
INDEX = {'TSMC': r'/english/news/\d+/?', 'Mistral AI': r'/news/[\w-]+/?'}


def entry(title, link, date, description=''):
    item = ET.Element('item')
    for tag, text in [('title', title), ('link', link), ('pubDate', date), ('description', description)]:
        ET.SubElement(item, tag).text = text
    return item


def index_items(name, raw, download):
    base = CHANNELS[name]
    doc = lxml.html.fromstring(raw.decode('utf8', 'replace'))
    seen = set()
    for href in doc.xpath('//a/@href'):
        url = urljoin(base, href).split('?')[0].split('#')[0]
        if not url.startswith('https://' + urlsplit(base).netloc + '/') or url in seen:
            continue
        if not re.fullmatch(INDEX[name], urlsplit(url).path):
            continue
        if len(seen) >= 7:
            break
        seen.add(url)
        try:
            raw_article = download(url)
            page = lxml.html.fromstring(raw_article.decode('utf8', 'replace'))
            titles = page.xpath('//meta[@property="og:title"]/@content|//h1/text()|//title/text()')
            dates = page.xpath('//meta[@property="article:published_time"]/@content|//time/@datetime')
            dates = [d for d in dates if re.match(r'20\d{2}-', d)]
            if not dates:
                dates = re.findall(r'"datePublished"\s*:\s*"([^"]+)"', page.text_content())
            if not dates:
                dates = re.findall(r'\b(20\d\d[-/]\d\d[-/]\d\d)\b', ' '.join(page.xpath('//body//text()[not(parent::script)]')))
            if titles and dates:
                item = entry(plain(titles[0]), url, dates[0].replace('/', '-'))
                yield item, raw_article
        except (ValueError, OSError, lxml.etree.ParserError) as err:
            print(name, 'article unavailable', type(err).__name__)


def arxiv_entries(raw):
    doc = ET.fromstring(raw)
    date = doc.findtext('channel/pubDate') or doc.findtext('channel/lastBuildDate')
    for row in doc.findall('.//item'):
        link = row.findtext('link', '').replace('http://arxiv.org/', 'https://arxiv.org/')
        if not re.fullmatch(r'https://arxiv.org/abs/\d{4}\.\d{4,5}(v\d+)?', link):
            continue
        abstract = plain(row.findtext('description')).split('Abstract:')[-1].strip()
        yield entry(row.findtext('title'), link, row.findtext('pubDate') or date, abstract)
