"""Build a static Vietnamese edition. Only publish articles with a usable summary."""
import concurrent.futures as cf
import datetime as dt
import email.utils
import hashlib
import html
import json
import math
import os
import unicodedata
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlsplit

import lxml.html
from translate import translate

OUTPUT = Path(__file__).parent / 'site/news.js'
DAY = 86400
VN = dt.timezone(dt.timedelta(hours=7))
# Publisher, direct feed, original language, CSS class of article body.
FEEDS = [
    ('VnExpress', 'https://vnexpress.net/rss/so-hoa.rss', 'vi', 'fck_detail'),
    ('GenK', 'https://genk.vn/rss/home.rss', 'vi', 'knc-content'),
    ('Dân trí', 'https://dantri.com.vn/rss/cong-nghe.rss', 'vi', ''),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/cong-nghe.rss', 'vi', 'detail-content'),
    ('Thanh Niên', 'https://thanhnien.vn/rss/cong-nghe.rss', 'vi', 'detail-content'),
    ('TechCrunch', 'https://techcrunch.com/category/artificial-intelligence/feed/', 'en', 'entry-content'),
    ('Tom’s Hardware', 'https://www.tomshardware.com/feeds.xml', 'en', ''),
    ('NVIDIA', 'https://blogs.nvidia.com/feed/', 'en', ''),
]
# News aggregators often only repeat the title. Count coverage, don't invent a digest.
COVERAGE = [
    'https://news.google.com/rss/search?q=%22tr%C3%AD+tu%E1%BB%87+nh%C3%A2n+t%E1%BA%A1o%22+OR+OpenAI+when:5d&hl=vi&gl=VN&ceid=VN:vi',
    'https://news.google.com/rss/search?q=%22b%C3%A1n+d%E1%BA%ABn%22+OR+%22vi+m%E1%BA%A1ch%22+OR+TSMC+when:7d&hl=vi&gl=VN&ceid=VN:vi',
]
CHIP = re.compile(r'\b(chips?|chipset|vi mạch|bán dẫn|vi xử lý|bộ xử lý|gpu|cpu|tsmc|intel|amd|ryzen|dram|hbm|semiconductors?|snapdragon|geforce|risc-v|asml|nvidia)\b', re.I)
AI = re.compile(r'\b(trí tuệ nhân tạo|artificial intelligence|openai|chatgpt|gpt|llms?|gemini|claude|anthropic|deepseek|machine learning|học máy|grok|copilot)\b', re.I)
SPACE = re.compile(r'\s+')
JUNK = re.compile(r'theo dõi chúng tôi|đọc thêm|xem thêm|tin liên quan|đăng ký nhận|chia sẻ bài viết|ảnh:|video:|'
                  r'click here|sign up|subscribe|read more|follow us|affiliate links|newsletter|image credit|join us|'
                  r'promotional code|copyright|advertisement|https?://|www\.', re.I)


def valid_link(link, host):
    try:
        parsed = urlsplit(link)
        return (parsed.scheme == 'https' and parsed.hostname in (host, 'www.' + host)
                and not parsed.username and not parsed.password and parsed.port in (None, 443)
                and bool(parsed.path.strip('/')))
    except ValueError:
        return False


class SameSiteRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urlsplit(req.full_url).hostname.removeprefix('www.')
        if not valid_link(newurl, host):
            raise ValueError('Unexpected publisher redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; NioRadar/2.0)'})
    with urllib.request.build_opener(SameSiteRedirect).open(req, timeout=10) as response:
        return response.read(5_000_000)


def plain(text):
    return SPACE.sub(' ', re.sub(r'[\u200b-\u200f\ufeff]', '', html.unescape(text or ''))).strip()


def intro(raw):
    text = plain(re.sub('<[^>]+>', ' ', raw or ''))
    return re.sub(r'^\([^)]{1,22}\)\s*[-–]\s*', '', text)


def published(raw):
    raw = plain(raw)
    raw = re.sub(r' ([+-]\d\d)$', r' \g<1>00', raw)
    try:
        value = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        value = dt.datetime.strptime(raw, '%m/%d/%Y %I:%M:%S %p')
    if not value.tzinfo:
        value = value.replace(tzinfo=VN)
    return int(value.timestamp())


def tags_for(title):
    tags = []
    if CHIP.search(title):
        tags.append('Chip')
    # Vietnamese "ai" is a pronoun, not necessarily artificial intelligence.
    if AI.search(title) or re.search(r'\bAI\b', title):
        tags.append('AI')
    return tags


def paragraphs(raw, css='', fragment=False):
    if not raw:
        return []
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8', errors='replace')
    doc = lxml.html.fromstring(raw)
    if fragment:
        body = doc
    else:
        matches = (doc.find_class(css) if css else doc.xpath('//article'))
        if not matches:
            return []
        body = max(matches, key=lambda n: len(n.xpath('.//p')))
    for el in body.xpath('.//script|.//style|.//figure|.//aside|.//nav|.//footer|.//table|.//form|.//noscript|.//blockquote'):
        el.drop_tree()
    for el in body.xpath('.//*[@class]'):
        if re.search(r'caption|related|social-|newsletter|advert|wp-block-embed|more-news|other-news|recommend|box-tin', el.get('class'), re.I):
            el.drop_tree()
    result = []
    for p in body.xpath('.//p'):
        text = plain(p.text_content())
        if len(text) >= 40 and not JUNK.search(text):
            result.append(text)
    return result


def terms(text):
    return set(re.findall(r'\w+', text.casefold())) - STOP


STOP = set('và là cho ở của với trên có từ tại sau trong khi sẽ về vào theo những các một này được đã đến đang trong người công nghệ có ra để không năm mới lần ai a that of to from it is has in and with the their this on an for as are its or by at'.split())


def similar(a, b):
    return len(a & b) / max(1, len(a | b))


def sentences(text):
    for line in re.split(r'(?<=[.!?])\s+(?=[A-ZÀ-Ỹ0-9“"])', text):
        line = line.strip(' •')
        if not 46 <= len(line) <= 350 or JUNK.search(line) or re.match(r"Editor.s note", line, re.I):
            continue
        if line.endswith(('…', '...', ':', '[…]', 'U.S.', 'TP.', 'PGS.', 'TS.', 'Mr.', 'Dr.')):
            continue
        if re.match(r'^(It |They |This |These |He |She |We |Our |You |Tôi |Chúng tôi |Họ |Nó |Điều này |Trong đó,|Cũng theo |Ông nói|Bà nói)', line):
            continue
        if line.count('“') != line.count('”') or line.count('(') != line.count(')'):
            continue
        yield line


def summarize(title, lead, body):
    """Select a lead and distinct supporting facts from across the article."""
    lines = list(dict.fromkeys(s for p in body[:60] for s in sentences(p)))
    if len(lines) < 2:
        return []
    title_words = terms(title)
    first = next((x for x in sentences(lead) if similar(terms(x), title_words) < .82), lines[0])
    if similar(terms(first), title_words) > .88:
        first = lines[0]
    words = [terms(line) for line in lines]
    freq = Counter(w for group in words for w in group)
    chosen, used = [], [terms(first)]
    for _ in range(3):
        ranked = []
        for i, (line, group) in enumerate(zip(lines, words)):
            overlap = max(similar(group, seen) for seen in used)
            if not group or overlap > .46 or similar(title_words, group) > .8:
                continue
            score = (min(3, len(group & title_words)) * 1.1
                     + sum(math.log(freq[w]) for w in group) / len(group) ** .65
                     + 1.25 * bool(re.search(r'\d', line)) + 1.4 / (1 + i / 4)
                     - 3.5 * overlap - .007 * max(0, len(line) - 230))
            if any(abs(i - j) <= 1 for j in chosen):
                score -= .9
            ranked.append((score, -i))
        if not ranked:
            break
        index = -max(ranked)[1]
        chosen.append(index)
        used.append(words[index])
    summary = [first] + [lines[i] for i in sorted(chosen)]
    return summary if len(summary) >= 3 else []


def news_items(xml):
    return ET.fromstring(xml).findall('.//item')


def read_feed(spec, now, previous):
    name, url, language, css = spec
    host = urlsplit(url).hostname.removeprefix('www.')
    rows = []
    try:
        entries = news_items(download(url))
    except Exception as err:
        print(name, type(err).__name__, flush=True)
        return []
    for entry in entries:
        try:
            title = plain(entry.findtext('title'))
            link = plain(entry.findtext('link'))
            date = published(entry.findtext('pubDate'))
            tags = tags_for(title)
            if name in ('TechCrunch', 'NVIDIA') and not tags:
                tags = ['AI']
            if not tags or not valid_link(link, host) or not -900 <= now - date <= 30 * DAY:
                continue
            if not title or re.search(r'\b(deals?|save \$|saving \$|discount|giveaway)\b', title, re.I):
                continue
            lead = intro(entry.findtext('description'))
            revision = hashlib.sha256(f'{title}|{date}|{lead}'.encode()).hexdigest()[:20]
            cached = previous.get(link)
            if cached and cached.get('revision') == revision and len(cached.get('summary', [])) >= 3:
                rows.append(cached.copy())
            else:
                content = entry.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or entry.findtext('{http://purl.org/dc/elements/1.1/}content')
                body = paragraphs(content, fragment=True)
                if len(body) < 2:
                    time.sleep(.4)
                    body = paragraphs(download(link), css)
                summary = summarize(title, lead, body)
                if summary:
                    rows.append(dict(title=title, url=link, source=name, date=date, tags=tags,
                                     summary=summary, revision=revision, originalLang=language, vi=language == 'vi'))
        except Exception as err:
            print(name, 'skip:', type(err).__name__, flush=True)
        if len(rows) >= 17:
            break
    print(name, len(rows), flush=True)
    return rows


def coverage(url):
    signals = []
    try:
        for item in news_items(download(url)):
            name = plain(item.findtext('source'))
            title = plain(item.findtext('title')).removesuffix(' - ' + name)
            try:
                signals.append((title, name, published(item.findtext('pubDate'))))
            except (ValueError, TypeError):
                continue
    except Exception as err:
        print('Google News', type(err).__name__)
    return signals


def usable_translation(original, text):
    # Reject missing translations, changing numbers/currencies and runaway repetition.
    decomposed = unicodedata.normalize('NFD', text)
    if not re.search(r'[\u0300-\u036fđĐ]', decomposed) or len(text) > len(original) * 2.2:
        return False
    if re.search(r'(\b\w{3,}\b)(?:\s+\1){3,}', text, re.I):
        return False
    if '$' in original and not re.search(r'USD|đô ?la|\$', text, re.I):
        return False
    def numbers(line):
        return sorted(re.sub(r'[,.]', '', value) for value in re.findall(r'\d+(?:[.,]\d+)*', line))
    if numbers(original) != numbers(text):
        return False
    for name in ['OpenAI', 'ChatGPT', 'Anthropic', 'Devin', 'Gemini', 'NVIDIA', 'Microsoft', 'Google']:
        if name.casefold() in original.casefold() and name.casefold() not in text.casefold():
            return False
    return True


def localize(rows):
    foreign = [x for x in rows if not x['vi']]
    if not foreign:
        return rows
    translations = translate(s for x in foreign for s in [x['title'], *x['summary']])
    for item in foreign:
        headline = translations[item['title']]
        summary = list(dict.fromkeys(translations[line] for line in item['summary'] if usable_translation(line, translations[line])))
        if len(summary) < 3 or not usable_translation(item['title'], headline):
            continue
        item.update(title=headline, summary=summary, vi=True)
    return [r for r in rows if r['vi']]


def outlet(name):
    return re.sub(r'^(?:báo|tạp chí)\s+|\.(?:com|vn)$| online$', '', name.casefold()).strip()


def rank(rows, coverage_items, now):
    """Recency and independent headlines on the same event, never fabricated page views."""
    signals = [(title.casefold(), terms(title), outlet(source), date)
               for title, source, date in coverage_items + [(r['title'], r['source'], r['date']) for r in rows]]
    for row in rows:
        words = terms(row['title'])
        sources = set()
        for title, other, source, date in signals:
            if not source or source == outlet(row['source']) or abs(date - row['date']) > 3 * DAY:
                continue
            if len(words & other) < 3:
                continue
            overlap = words & other
            distinctive = overlap - {'thế', 'giới', 'việt', 'nam', 'trung', 'quốc', 'mỹ', 'tạo',
                                     'nhân', 'trí', 'tuệ', 'công', 'nghệ', 'bán', 'dẫn', 'chip',
                                     'ngành', 'mô', 'hình', 'phát', 'triển', 'dụng', 'cảnh', 'báo'}
            corroborated = len(distinctive) >= 3 and len(overlap) >= 4 and len(overlap) >= .52 * min(len(words), len(other))
            if corroborated or similar(words, other) >= .39 or SequenceMatcher(None, row['title'].casefold(), title).ratio() >= .72:
                sources.add(source)
        age = max(0, now - row['date']) / 3600
        row['coverage'] = len(sources)
        row['heat'] = round((1 + math.log2(1 + len(sources)) * .5) * 2 ** (-age / 32), 6)
    # Retain alternate reporting, but give the leading headline space on the front page.
    prominent = []
    def order(x):
        return -x['heat'], -x['date'], x['url']
    for row in sorted(rows, key=order):
        title_words = terms(row['title'])
        if any(abs(row['date'] - date) < 2 * DAY and similar(title_words, seen) >= .5
               for date, seen in prominent):
            row['heat'] = round(row['heat'] * .6, 6)
        else:
            prominent.append((row['date'], title_words))
    return sorted(rows, key=order)


def load_edition(raw):
    doc = json.loads(raw.removeprefix('const news='))
    return {x['url']: x for x in doc['items'] if x.get('vi') and x.get('summary')}


def build():
    now = int(time.time())
    previous = load_edition(OUTPUT.read_text(encoding='utf8')) if OUTPUT.exists() else {}
    if os.getenv('GITHUB_ACTIONS') == 'true':
        try:
            deployed = load_edition(download('https://niodan-f.github.io/NioRadar/news.js').decode())
            previous = {**deployed, **previous}
        except Exception as err:
            print('No published cache:', type(err).__name__)
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        signals = [pool.submit(coverage, url) for url in COVERAGE]
        groups = list(pool.map(lambda f: read_feed(f, now, previous), FEEDS))
        mentions = [r for task in signals for r in task.result()]
    items = localize([item for batch in groups for item in batch])
    seen, unique = set(), []
    for x in sorted(items, key=lambda row: -row['date']):
        if x['title'].casefold() not in seen and x['url'] not in seen:
            unique.append(x)
            seen.update([x['title'].casefold(), x['url']])
    if len(unique) < 10 or not all(any(t in x['tags'] for x in unique) for t in ('AI', 'Chip')):
        raise SystemExit('Insufficient complete stories, retaining previous deployment')
    data = dict(updated=now, items=rank(unique, mentions, now))
    temp = OUTPUT.with_suffix('.tmp')
    temp.write_text('const news=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
    temp.replace(OUTPUT)
    print('Published:', len(unique), 'Translated:', sum(x['originalLang'] == 'en' for x in unique))


if __name__ == '__main__':
    build()
