"""Direct publisher indexes and feeds. Only use dates provided by the publisher."""
import re
import datetime as dt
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
    'Intel': 'https://www.intc.com/news-events/press-releases/rss',
    'TSMC': 'https://pr.tsmc.com/english/latest-news',
}
INDEX = {'TSMC': r'/english/news/\d+/?', 'Mistral AI': r'/news/[\w-]+/?'}


def entry(title, link, date, description=''):
    item = ET.Element('item')
    for tag, text in [('title', title), ('link', link), ('pubDate', date), ('description', description)]:
        ET.SubElement(item, tag).text = text
    return item


def publication_date(page):
    # Ignore placeholders in JSON-LD, linked articles and copyright footers.
    values = page.xpath('//meta[@property="article:published_time"]/@content')
    values += re.findall(r'"datePublished"\s*:\s*"([^"]+)"', page.text_content())
    values += page.xpath('//time/@datetime|//time/text()')
    heading = ' '.join(page.xpath('//main//text()[not(ancestor::script or ancestor::style or ancestor::footer)]'))[:1200]
    values += re.findall(r'\b(?:[A-Z][a-z]{2,8} \d{1,2}, 20\d{2}|\d{1,2} [A-Z][a-z]{2,8} 20\d{2}|20\d\d[-/]\d\d[-/]\d\d)\b', plain(heading))
    for value in values:
        value = plain(value).replace('/', '-')
        try:
            return dt.date.fromisoformat(value).isoformat() if len(value)==10 else dt.datetime.fromisoformat(value.replace('Z','+00:00')).isoformat()
        except ValueError:
            for fmt in ('%B %d, %Y','%b %d, %Y','%d %B %Y','%d %b %Y'):
                try:
                    return dt.datetime.strptime(value,fmt).date().isoformat()
                except ValueError:
                    pass
    return None


def chip_reports(raw):
    """Independent TSMC coverage. Keep the reporting outlet as publisher."""
    doc = lxml.html.fromstring(raw.decode('utf8','replace'))
    seen = set()
    for a in doc.xpath('//a[@href]'):
        url = urljoin('https://www.tomshardware.com/', a.get('href')).split('?')[0].split('#')[0]
        if not re.fullmatch(r'https://www.tomshardware.com/[a-z0-9/-]+',url) or url in seen:
            continue
        cards = a.xpath('ancestor-or-self::*[.//time[@datetime] and .//h3][1]')
        if not cards:
            continue
        card = cards[0]
        titles = card.xpath('.//h3')
        dates = card.xpath('.//time/@datetime')
        if len(titles)!=1 or len(dates)!=1:
            continue
        title = plain(titles[0].text_content())
        if not title or not a.xpath('.//h3') and title not in plain(a.text_content()):
            continue
        seen.add(url)
        yield entry(title,url,dates[0])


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
            titles = (page.xpath('//meta[@property="og:title"]/@content') or
                      page.xpath('//h1//text()') or page.xpath('//title/text()'))
            date = publication_date(page)
            if titles and date:
                yield entry(plain(titles[0]), url, date), raw_article
            else:
                print(name, 'no verified publication date or title:', url)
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
