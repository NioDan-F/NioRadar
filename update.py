"""Build a static Vietnamese edition. Only publish articles with a usable summary."""
import concurrent.futures as cf
import datetime as dt
import email.utils
import hashlib
import json
import os
import re
import time
import urllib.request
import urllib.error
from channels import INDEX, arxiv_entries, index_items, chip_reports
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

from translate import translate, usable_translation, translate_headline
from extract import plain, paragraphs, summarize, sentences, terms, _repeat, public_story_text, matching_prose
from ranking import rank
from discover import collect, week
from sources import OFFICIAL, newsroom, EXTRA_FEEDS, feed_limit, decode_payload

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
TSMC_NEWS = 'https://www.tomshardware.com/tag/tsmc'
FEEDS.append(('Tom’s Hardware', TSMC_NEWS, 'en', ''))
FEEDS += EXTRA_FEEDS
FEEDS += [(name, url, 'en', '') for name, url in OFFICIAL.items()]
# News aggregators often only repeat the title. Count coverage, don't invent a digest.
COVERAGE = [
    'https://news.google.com/rss/search?q=%22tr%C3%AD+tu%E1%BB%87+nh%C3%A2n+t%E1%BA%A1o%22+OR+OpenAI+when:5d&hl=vi&gl=VN&ceid=VN:vi',
    'https://news.google.com/rss/search?q=%22b%C3%A1n+d%E1%BA%ABn%22+OR+%22vi+m%E1%BA%A1ch%22+OR+TSMC+when:7d&hl=vi&gl=VN&ceid=VN:vi',
]
CHIP = re.compile(r'\b(chips?|chipset|vi mạch|bán dẫn|vi xử lý|bộ xử lý|gpus?|cpus?|npus?|tpus?|microchips?|cuda|rtx|asics?|fpgas?|quang khắc|bộ vi xử lý|tsmc|taiwan semiconductor manufacturing|intel|amd|ryzen|dram|hbm|semiconductors?|snapdragon|geforce|risc-v|asml|nvidia|chiplets?|soc|card đồ họa|graphics cards?|hbm[234]e?|vram|wafer|lithography|finfet|ram ddr[45]|arm cortex|euv)\b', re.I)
AI = re.compile(r'\b(trí tuệ nhân tạo|artificial intelligence|openai|chatgpt|gpt|llms?|gemini|claude|anthropic|deepseek|machine learning|học máy|grok|copilot|deep learning|trí tuệ tạo sinh|chatbots?|xai|deepmind|codex|mistral|perplexity|gpt-?[345]|agentic)\b', re.I)


def valid_link(link, host):
    try:
        parsed = urlsplit(link)
        return (parsed.scheme == 'https' and parsed.hostname in (host, 'www.' + host)
                and not parsed.username and not parsed.password and parsed.port in (None, 443)
                and bool(parsed.path.strip('/')))
    except ValueError:
        return False


def allowed_redirect(origin, destination):
    host = urlsplit(origin).hostname.removeprefix('www.')
    if valid_link(destination, host):
        return True
    return (host == 'deepmind.google' and urlsplit(origin).path.startswith('/blog/')
            and valid_link(destination, 'blog.google')
            and urlsplit(destination).hostname == 'blog.google')


class SameSiteRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_redirect(req.full_url, newurl):
            raise ValueError('Unexpected publisher redirect to ' + str(urlsplit(newurl).hostname))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url):
    for attempt in range(3):
        try:
            return fetch_once(url)
        except urllib.error.HTTPError as err:
            if err.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise
            pause = err.headers.get('Retry-After', '') if err.headers else ''
            if pause and (not pause.isdigit() or int(pause) > 15):
                raise
            delay = int(pause or 0)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
            delay = 0
        time.sleep(max(2 ** attempt, delay))


def fetch_once(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; NioRadar/3.0)'})
    with urllib.request.build_opener(SameSiteRedirect).open(req, timeout=10) as response:
        return decode_payload(response.read(5_000_000))


def intro(raw):
    text = plain(re.sub('<[^>]+>', ' ', raw or ''))
    return re.sub(r'^\([^)]{1,22}\)\s*[-–]\s*', '', text)


def published(raw):
    raw = plain(raw)
    raw = re.sub(r' ([+-]\d\d)$', r' \g<1>00', raw)
    try:
        value = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        try:
            value = dt.datetime.fromisoformat(raw.replace('Z', '+00:00'))
        except ValueError:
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


def news_items(xml):
    return ET.fromstring(xml).findall('.//item')


def fingerprint(*parts):
    return hashlib.sha256(json.dumps(parts,ensure_ascii=False).encode()).hexdigest()[:24]


def read_feed(spec, now, previous):
    name, url, language, css = spec
    host = urlsplit(url).hostname.removeprefix('www.')
    rows = []
    articles = {}
    deadline = time.monotonic() + 65

    def article_download(link):
        if time.monotonic() > deadline:
            raise TimeoutError('Per-source deadline reached')
        time.sleep(.45)
        return download(link)

    if name == 'arXiv':
        host = 'arxiv.org'
    try:
        raw = download(url)
        if url == TSMC_NEWS:
            entries = list(chip_reports(raw, article_download, articles))
            print('TSMC independent index:',len(entries))
        elif name in INDEX:
            entries = []
            for item, page in index_items(name, raw, article_download):
                entries.append(item)
                articles[item.findtext('link')] = page
        elif name == 'arXiv':
            entries = list(arxiv_entries(raw))
        else:
            entries = list(newsroom(raw)) if name == 'Anthropic' else news_items(raw)
        if not entries:
            print(f'::warning::{name} ({url}) returned no readable entries')
    except Exception as err:
        reason = plain(str(err))[:100] if isinstance(err, ValueError) else getattr(err, 'code', '')
        print(f'::warning::{name} ({url}) unavailable after fetch: {type(err).__name__} {reason}', flush=True)
        return []
    attempts = 0
    for entry in entries:
        if time.monotonic() > deadline:
            print(f'::warning::{name}: time limit reached, keeping {len(rows)} usable items')
            break
        if name in OFFICIAL and attempts >= feed_limit(name) + 3:
            break
        link = ''
        stage = 'metadata'
        try:
            title = plain(entry.findtext('title'))
            link = plain(entry.findtext('link'))
            stage = 'date'
            date = published(entry.findtext('pubDate'))
            stage = 'filter'
            tags = tags_for(title)
            if (url == TSMC_NEWS or name in ('Intel', 'TSMC')) and 'Chip' not in tags:
                tags.append('Chip')
            if name in ('Microsoft Research','Meta AI') and not tags:
                tags = tags_for(intro(entry.findtext('description')))
            if name in OFFICIAL and name not in ('AMD','Intel','TSMC','Microsoft Research','Meta AI') and 'AI' not in tags:
                tags.append('AI')
            if not tags and name in ('TechCrunch', 'NVIDIA', 'Semiconductor Engineering'):
                tags = tags_for(intro(entry.findtext('description')))
                if name == 'Semiconductor Engineering' and not tags:
                    tags = ['Chip']
            if name == 'Meta AI' and not tags and re.search(r'\b(?:Llama|Meta AI)\b', title):
                tags.append('AI')
            if not tags or not valid_link(link, host) or date > now or (now+25200)//DAY - (date+25200)//DAY > 30:
                continue
            if not title or re.search(r'\b(deals?|save \$|saving \$|discount|giveaway)\b', title, re.I):
                continue
            attempts += 1
            lead = intro(entry.findtext('description'))
            content = entry.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or entry.findtext('{http://purl.org/dc/elements/1.1/}content')
            revision = fingerprint(title,date,lead,content or '')
            cached = previous.get(link)
            if (cached and (language == 'vi' or cached.get('english')) and cached.get('revision') == revision
                    and now-cached.get('checked',0) < 24*3600 and len(cached.get('summary', [])) >= 3):
                rows.append(dict(cached, tags=tags))
            else:
                stage = 'RSS body'
                body = paragraphs(content, fragment=True)
                if name == 'arXiv':
                    body, lead = [lead], ''
                elif len(body) < 2:
                    stage = 'download'
                    article = articles.get(link) or article_download(link)
                    stage = 'article body'
                    body = paragraphs(article, css)
                    if name in OFFICIAL and len(body) < 2:
                        body = paragraphs(article, '@main')
                body_key = fingerprint(title,date,lead,*body)
                if cached and cached.get('bodyKey')==body_key and (language=='vi' or cached.get('english')):
                    rows.append(dict(cached, tags=tags, checked=now, revision=revision))
                    if len(rows)>=feed_limit(name):
                        break
                    continue
                changed = bool(cached and cached.get('bodyKey') and cached['bodyKey'] != body_key)
                stage = 'summary'
                summary = summarize(title, lead, body)
                if not summary and name in OFFICIAL:
                    print(name, 'insufficient summary:', len(body), 'paragraphs', link.split('?')[0])
                if summary:
                    rows.append(dict(title=title, url=link, source=name, date=date, tags=tags,
                                     summary=summary, revision=revision, originalLang=language, vi=language == 'vi',
                                     checked=now,bodyKey=body_key,edited=now if changed else 0))
        except Exception as err:
            reason = plain(str(err)).split('?')[0][:120] if isinstance(err, ValueError) else getattr(err, 'code', '')
            print(name, 'skip:', stage, type(err).__name__, reason, link.split('?')[0][:180], flush=True)
        if len(rows) >= feed_limit(name):
            break
    if entries and not rows:
        print(name, 'no eligible articles from', len(entries), 'entries')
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


def recover(item):
    # Rebuild both sides from the same source. Never back-translate a Vietnamese copy.
    try:
        import lxml.html
        raw = download(item['url'])
        doc = lxml.html.fromstring(raw.decode('utf-8','replace'))
        titles = doc.xpath('//meta[@property="og:title"]/@content') or doc.xpath('//h1//text()')
        if not titles or not plain(titles[0]):
            print('Backfill missing original title:',item['source'],item['url'].split('?')[0])
            return None
        title = plain(titles[0])
        lead = next(iter(doc.xpath('//meta[@name="description"]/@content')), '')
        css = next((f[3] for f in FEEDS if f[0]==item['source']), '')
        candidates = [paragraphs(raw,css), paragraphs(raw,'@story'), paragraphs(raw,'@main')]
        if item['source']=='Tom’s Hardware':
            candidates.extend([paragraphs(raw,'text-copy'), paragraphs(raw,'bodyCopy'), paragraphs(raw,'article-body')])
            fallback = matching_prose(doc, title)
            print('Archive paragraph match:',len(fallback),item['source'],item['id'])
            candidates.append(fallback)
            visible = public_story_text(doc)
            if len(visible)>=3 and terms(title) & terms(' '.join(visible[:3])):
                candidates.append(visible)
        body = max(candidates, key=lambda paras:sum(len(list(sentences(p))) for p in paras))
        summary = summarize(title,plain(lead),body)
        if not summary:
            print('Backfill insufficient text:',item['source'],len(body),'paragraphs',len(doc.xpath('//p')),'p tags',len(doc.xpath('//h1')),'headings',item['url'].split('?')[0])
        else:
            # Keep a few alternatives in case the translator drops a unit or model name.
            for paragraph in [lead,*body[:40]]:
                for line in sentences(paragraph):
                    if len(summary)<14 and line not in summary and not _repeat(terms(line),terms(title)) and not any(_repeat(terms(line),terms(other)) for other in summary):
                        summary.append(line)
        if summary:
            return dict(item,title=title,summary=summary,vi=False,restored=True)
    except Exception as err:
        print('Backfill unavailable',item['source'],type(err).__name__)
    return None


def localize(rows):
    foreign = [x for x in rows if not x['vi']]
    if not foreign:
        return rows
    try:
        translations = translate(s for x in foreign for s in [x['title'], *x['summary']])
    except Exception as err:
        print('Translation unavailable, retaining Vietnamese edition:', type(err).__name__, flush=True)
        return [x for x in rows if x['vi']]
    for item in foreign:
        headline = translate_headline(item["title"], translations[item["title"]])
        aligned = {}
        for line in item['summary']:
            translated = translations.get(line, '')
            if usable_translation(line, translated):
                aligned.setdefault(translated, line)
                if len(aligned)==4:
                    break
        summary = list(aligned)
        if item.get('restored'):
            print('Archive verified:',item.get('id','unknown'),len(summary),'of',len(item['summary']))
        title_ok = usable_translation(item['title'], headline)
        if not title_ok and len(summary) >= 4 and (item.get('restored') or item.get('source') in ('Mistral AI','arXiv')):
            # Use a verified translated excerpt as the lead instead of a broken headline.
            excerpt = next((x for x in summary if len(x)<=175),None)
            if excerpt:
                headline = excerpt
                item['excerptTitle'] = True
                aligned.pop(excerpt)
                summary = list(aligned)
                title_ok = True
        if len(summary) < 3 or not title_ok:
            if item.get('source') in OFFICIAL or item.get('restored'):
                print(item['source'], 'translation rejected: title', title_ok,
                      'sentences', len(summary), item.get('url', '').split('?')[0])
            continue
        item['english'] = dict(title=item['title'], summary=list(aligned.values()))
        item.update(title=headline, summary=summary, vi=True)
    return [r for r in rows if r['vi']]


def load_edition(raw):
    doc = json.loads(raw.removeprefix('const news='))
    hosts = {(name, urlsplit(url).hostname.removeprefix('www.')) for name, url, _, _ in FEEDS}
    hosts.add(('arXiv', 'arxiv.org'))
    return {x['url']: x for x in doc['items']
            if x.get('vi') is True and len(x.get('summary', [])) >= 3
            and all(isinstance(line, str) and line.strip() for line in x['summary'])
            and x.get('tags') and x.get('title') and isinstance(x.get('date'), int)
            and any(name == x.get('source') and valid_link(x['url'], host) for name, host in hosts)}


def edition_report(groups, live, final, now):
    """Report each publisher once, even when several feeds carry the same URL."""
    lines = ['## NioRadar', '',
             '| Nguồn | Có tóm tắt | Đạt yêu cầu tiếng Việt | Trong bản tin | Tuổi bài mới nhất |',
             '| --- | ---: | ---: | ---: | ---: |']
    candidates = [row for group in groups for row in group]
    for name in sorted({spec[0] for spec in FEEDS}):
        sets = [{row['url'] for row in rows if row['source'] == name}
                for rows in (candidates, live, final)]
        newest = max((row['date'] for row in final if row['source'] == name), default=None)
        age = f'{(now - newest) / 3600:.1f} giờ' if newest is not None else '—'
        lines.append(f'| {name} | {len(sets[0])} | {len(sets[1])} | {len(sets[2])} | {age} |')
    lines.extend(['', 'Cột cuối tính từ giờ đăng bài. Bản tin có thể giữ bài cũ trong 7 ngày khi nguồn gián đoạn.', ''])
    return '\n'.join(lines)


def build():
    now = int(time.time())
    old_catalog = {}
    previous = load_edition(OUTPUT.read_text(encoding='utf8')) if OUTPUT.exists() else {}
    if os.getenv('GITHUB_ACTIONS') == 'true':
        try:
            last = download('https://niodan-f.github.io/NioRadar/news.js').decode()
            deployed = load_edition(last)
            old_catalog = json.loads(last.removeprefix('const news=')).get('catalog',{})
            # Prefer the published version and its body check timestamp.
            previous.update(deployed)
        except Exception as err:
            print('No published cache:', type(err).__name__)
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        catalog = pool.submit(collect,download,now,old_catalog)
        signals = [pool.submit(coverage, url) for url in COVERAGE]
        groups = list(pool.map(lambda f: read_feed(f, now, previous), FEEDS))
        mentions = [r for task in signals for r in task.result()]
    current = [item for batch in groups for item in batch]
    feed_urls = {r['url'] for r in current}
    pending = [x for k,x in previous.items() if k not in feed_urls
               and x.get('originalLang')=='en' and not x.get('english') and 0<=now-x['date']<=7*DAY]
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        recovered = [x for x in pool.map(recover, pending[:32]) if x]
    localized = localize(current + recovered)
    items = [x for x in localized if not x.get('restored')]
    restored = [x for x in localized if x.pop('restored',False)]
    print('Backfill:',len(restored),'of',len(pending),'archived English items')
    print('Revised articles:',sum(bool(x.get('edited')) for x in items))
    # A slow source must not make a whole week of reading history disappear.
    if len(items) < 10 or len({x['source'] for x in items}) < 2:
        raise SystemExit('Insufficient live feeds, retaining previous deployment')
    live = items.copy()
    for name in sorted({spec[0] for spec in FEEDS}):
        if not any(x['source'] == name for x in live):
            print(f'::notice::{name}: no qualifying live articles. Keeping recent history.')
        elif all(now - x['date'] > 7 * DAY for x in live if x['source'] == name):
            print(f'::notice::{name}: latest qualifying article is over 7 days old')
    items.extend(restored)
    urls = {x['url'] for x in items}
    items.extend(x for url, x in previous.items()
                 if url not in urls and 0 <= now - x['date'] <= 7 * DAY and x.get('id'))
    seen, unique = set(), []
    for x in sorted(items, key=lambda row: -row['date']):
        if x['title'].casefold() not in seen and x['url'] not in seen:
            unique.append(x)
            seen.update([x['title'].casefold(), x['url']])
    if len(unique) < 10 or not all(any(t in x['tags'] for x in unique) for t in ('AI', 'Chip')):
        raise SystemExit('Insufficient complete stories, retaining previous deployment')
    unique = unique[:400]
    newest = max(x['date'] for x in unique)
    if now - newest > DAY:
        print('::warning::No article published in the last 24 hours')
    print('Latest article age (hours):', round((now - newest) / 3600, 1))
    for name in OFFICIAL:
        print(name, 'in edition:', sum(x['source'] == name for x in unique))
    for company,pattern in [('TSMC', r'\b(?:TSMC|Taiwan Semiconductor Manufacturing)\b'),
                            ('Intel', r'\bIntel\b')]:
        reports = [x for x in unique if x['source'] != company
                   and re.search(pattern, ' '.join([x['title'], *x['summary']]), re.I)]
        print(company, 'covered by other outlets:', len(reports), 'articles,',
              len({x['source'] for x in reports}), 'publishers')
    data = dict(updated=now, items=rank(unique, mentions, now))
    data.update(catalog=catalog.result(), week=week(data['items'],now),
                trigger=os.getenv('GITHUB_EVENT_NAME','local'))
    temp = OUTPUT.with_suffix('.tmp')
    temp.write_text('const news=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
    temp.replace(OUTPUT)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        try:
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf8') as report:
                report.write(edition_report(groups, live, unique, now))
        except OSError as err:
            print('Summary unavailable:', type(err).__name__)
    print('Published:', len(unique), 'Translated:', sum(x['originalLang'] == 'en' for x in unique))


if __name__ == '__main__':
    build()
