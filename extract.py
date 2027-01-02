"""Select complete, attributable quotations from a publisher's article, before translation."""
import html
import math
import re
from collections import Counter

import lxml.html


SPACE = re.compile(r'\s+')
JUNK = re.compile(
    r'theo dõi chúng tôi|đọc thêm|xem thêm|tin liên quan|đăng ký nhận|chia sẻ bài viết|'
    r'\b(?:ảnh|video|nguồn|đồ họa|chú thích):|xem tại đây|bạn đọc có thể|để lại bình luận|'
    r'click here|sign up|subscribe|read more|follow us|affiliate links|newsletter|image credit|'
    r'join us|promotional code|advertisement|https?://|www\.|all rights reserved|'
    r'follow .{1,30} on (?:X|Facebook|LinkedIn)|buy now|shop now|learn more about|'
    r'editor.s note|the post .+ appeared first on|skip to content|accept cookies|'
    r'download the .{1,40} app\b|^\s*if you (?:want|think|like)\b',
    re.I,
)
NOISE = re.compile(
    r'caption|related|social-|newsletter|advert|wp-block-embed|more-news|other-news|'
    r'recommend|box-tin|credit|author-bio|promo-|paywall-overlay|'
    r'(^|[ _-])(popup|share|comments?|hidden|sidebar|widget|sponsored|ads?)([ _-]|$)', re.I,
)
STOP = set(
    'và là cho ở của với trên có từ tại sau trong khi sẽ về vào theo những các một này được đã '
    'đến đang người công nghệ ra để không năm mới lần ai a that of to from it is has in and '
    'with the their this on an for as are its or by at'.split()
)


def plain(text):
    return SPACE.sub(' ', re.sub(r'[\u200b-\u200f\ufeff]', '', html.unescape(text or ''))).strip()


def paragraphs(raw, css='', fragment=False):
    """Use only the article body; never fall back to navigation or sidebar text."""
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8', errors='replace')
    if not raw or not raw.strip():
        return []
    if fragment:
        body = lxml.html.fragment_fromstring(raw, create_parent='div')
    else:
        doc = lxml.html.fromstring(raw)
        if css == '@story':
            matches = doc.xpath('//*[@itemprop="articleBody" or @id="article-body" or @id="articleBody"]') or doc.xpath('//article')
        elif css == '@main':
            matches = doc.xpath('//main|//*[@role="main"]')
        elif css:
            matches = doc.find_class(css)
        else:
            matches = (doc.xpath('//*[@id="article-body" or @id="desktop-in-article"]') or doc.find_class('entry-content')
                       or doc.xpath('//article'))
        if not matches:
            return []
        body = max(matches, key=lambda n: len(n.xpath('.//p')))
    for el in body.xpath('.//script|.//style|.//figure|.//figcaption|.//aside|.//nav|.//footer|'
                         './/table|.//form|.//noscript|.//blockquote|.//iframe|.//button|'
                         './/*[@hidden or @aria-hidden="true"]'):
        el.drop_tree()
    for el in body.xpath('.//*[@class or @id]'):
        if css == '@story' and el.tag in ('span','strong','a','em') and el.xpath('ancestor::p'):
            continue
        if NOISE.search(el.get('class', '') + ' ' + el.get('id', '')):
            el.drop_tree()
    result = []
    for p in body.xpath('.//p'):
        text = plain(p.text_content())
        if len(text) >= 40 and not JUNK.search(text):
            result.append(text)
    return result


def terms(text):
    return set(re.findall(r'\w+', text.casefold())) - STOP


def similar(a, b):
    return len(a & b) / max(1, len(a | b))


ABBREV = re.compile(r'\b(?:U\.S|U\.K|Mr|Ms|Mrs|Dr|Sr|Jr|Prof|St|Inc|Corp|No|TP|PGS|TS|GS|ThS|BS|HCM)\.$')
DEPENDENT = re.compile(
    r'^(?:It|They|This|These|That|He|She|We|Our|You|His|Her|Their|Tôi|Chúng tôi|Họ|Nó|Điều này|'
    r'Trong đó|Cũng theo|Ông nói|Bà nói|Ông cho biết|Bà cho biết|Ông cũng|Bà cũng|'
    r'Vị này|Người này|Có thể bạn quan tâm|Đọc tiếp)\b'
)
SPLIT = re.compile(r'(?<=[.!?])["”’]?\s+(?=[A-ZÀ-Ỹ0-9“"(])')
PREFIX = re.compile(r'^(?:VOV\.VN|TTO|\(Dân trí\))\s*[-–]\s*', re.I)


def sentences(text):
    """Keep decimal points, initials, honorifics and short quoted statements intact."""
    text = PREFIX.sub('', plain(text))
    start = 0
    for end in [m.end() for m in SPLIT.finditer(text)] + [len(text)]:
        line = text[start:end].strip(' •')
        if end < len(text) and (ABBREV.search(line) or re.search(r'\b[A-ZĐ]\.$', line)):
            continue
        start = end
        if not 46 <= len(line) <= 340 or JUNK.search(line) or DEPENDENT.search(line):
            continue
        if not re.search(r'[.!?]["”’)]?$', line) or line.endswith('...') or ABBREV.search(line):
            continue
        if line.count('“') != line.count('”') or line.count('"') % 2 or line.count('(') != line.count(')'):
            continue
        yield line


def _repeat(a, b):
    """A headline with a short date or attribution tacked on is still a duplicate."""
    return similar(a, b) > .46 or len(a & b) >= .8 * max(1, min(len(a), len(b)))


def summarize(title, lead, body):
    """Select a lead, supporting evidence and context in the order the author gave them."""
    lines = list(dict.fromkeys(s for p in body[:60] for s in sentences(p)))
    if len(lines) < 2:
        return []
    subject = terms(title)
    options = [s for s in sentences(lead) if similar(terms(s), subject) < .8]
    options.extend(s for s in lines if similar(terms(s), subject) < .8)
    if not options:
        return []
    first = next((s for s in options if not re.match(
        r'^(?:Tuy nhiên|Tại đây|Đồng thời|Do đó|Vì vậy|Trong khi đó|But|However|Meanwhile)\b', s
    )), options[0])
    words = [terms(line) for line in lines]
    freq = Counter(w for group in words for w in group)
    chosen, used = [], [terms(first)]
    for _ in range(3):
        ranked = []
        for i, (line, group) in enumerate(zip(lines, words)):
            if len(group) < 4 or similar(subject, group) >= .8 or any(_repeat(group, seen) for seen in used):
                continue
            overlap = max(similar(group, seen) for seen in used)
            # Favour details related to the event and explanatory or qualifying statements.
            score = (min(3, len(group & subject)) * 1.1
                     + sum(math.log(freq[w]) for w in group) / len(group) ** .72
                     + 1.1 * bool(re.search(r'\d', line)) + 1.7 / (1 + i / 4)
                     + .75 * bool(re.search(r'\b(?:tuy nhiên|dự kiến|vì|nhằm|nhưng|because|however|but)\b', line, re.I))
                     - 4 * overlap - .014 * max(0, len(line) - 185))
            if any(abs(i - j) <= 1 for j in chosen):
                score -= .55
            ranked.append((score, -i))
        if not ranked:
            break
        index = -max(ranked)[1]
        chosen.append(index)
        used.append(words[index])
    summary = [first] + [lines[i] for i in sorted(chosen)]
    return summary if len(summary) >= 3 else []



def public_story_text(doc):
    """Visible prose following a headline, for layouts without article/main landmarks."""
    if not doc.xpath('//h1'):
        return []
    out = []
    for p in doc.xpath('(//h1)[1]/following::p'):
        if p.xpath('ancestor::nav|ancestor::aside|ancestor::footer|ancestor::header|ancestor::form|'
                   'ancestor::figure|ancestor::dialog|ancestor::table|ancestor::noscript|'
                   'ancestor-or-self::*[@hidden or @aria-hidden="true"]'):
            continue
        trail = ' '.join((el.get('id','')+' '+el.get('class','')).lower() for el in p.iterancestors() if el.tag!='body')
        if NOISE.search(trail) or re.search('signup|recirculat|legal|privacy|consent|modal|cookie|shopping|subscription|newsletter|paywall',trail):
            continue
        line = plain(p.text_content())
        if len(line) < 46 or JUNK.search(line) or re.search(
                r'by submitting|agree to|email address|affiliate commission|terms and conditions|'
                r'contact me|preferred source|has been writing|sign in|^join the|^follow ',line,re.I):
            continue
        if line not in out:
            out.append(line)
    return out[:40]


def matching_prose(doc, title):
    """Find a cluster of visible paragraphs that independently mention the headline."""
    keys = {w for w in terms(title) if len(w)>3 and w not in {'with','from','what','than','into','this','hardware'}}
    clusters = {}
    for p in doc.xpath('//p'):
        if p.xpath('ancestor::nav|ancestor::aside|ancestor::footer|ancestor::header|ancestor::form|'
                   'ancestor::figure|ancestor::dialog|ancestor::table|ancestor::noscript|'
                   'ancestor-or-self::*[@hidden or @aria-hidden="true"]'):
            continue
        parent = p.getparent()
        if parent is None:
            continue
        if any(re.search(r'sidebar|caption|popup|newsletter|paywall|promoted|related|recommend|comment|share-|author-bio|cookie|sponsor',
                         (a.get('class','')+' '+a.get('id','')),re.I) for a in [p,parent]):
            continue
        text = plain(p.text_content())
        if len(text)<46 or JUNK.search(text) or re.search(r'email address|by submitting|affiliate commission|privacy policy',text,re.I):
            continue
        clusters.setdefault(parent,[]).append(text)
    result = []
    for lines in clusters.values():
        joined = terms(' '.join(lines))
        if len(keys & joined)>=2 and len(lines)>=2:
            result.extend(lines)
    return list(dict.fromkeys(result))[:45]
