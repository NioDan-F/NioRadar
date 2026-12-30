"""Group reporting on the same event. Scores use the current edition, never click counts."""
from collections import Counter
from hashlib import sha256
from math import log, log2, sqrt
import re

DAY = 86400
STOP = set("""
và là cho ở của với trên có từ tại sau trong khi sẽ về vào theo những các một này được đã đến đang trong
người có ra để không năm mới lần ai a that of to from it is has in and with the their this on an for
as are its or by at trí tuệ nhân tạo công nghệ bán dẫn thế giới việt nam trung quốc mỹ tỷ hơn nhất
là cũng nhưng vì nhiều lại như do việc đó kỳ rồi rất gì hay tới vẫn có thể bằng chưa phải còn vừa
trước về chỉ nói từng đã bị cao hiện sử dụng phát triển máy tính nào trong liệu thông tin biết rằng
hãng tập đoàn doanh nghiệp ngành ngày tháng nhà lên tăng lớn đầu tiên giữa vì sao loạt công ty sản phẩm
""".split())


def words(text):
    text = re.sub(r'\bhacker[s]?\b', 'tin tặc', text, flags=re.I)
    return set(re.findall(r'\w+', text.casefold())) - STOP


def outlet(name):
    label = re.sub(r'^(?:báo|tạp chí)\s+|(?:\.com|\.vn| online)+$', '', name.casefold()).strip()
    return re.sub(r'\W+', '', label)


def score(a, b, weights):
    overlap = a & b
    if len(overlap) < 3:
        return 0
    weight = lambda group: sum(weights.get(t, 1) for t in sorted(group))
    return weight(overlap) / sqrt(weight(a) * weight(b))


def matches(a, b, weights):
    title, lead, full = a
    other, intro, body = b
    common = title & other
    if len(common) < 2 and len(lead & intro) < 6:
        return False
    title_match = score(title, other, weights)
    if title_match >= .74 and len(common) >= 4:
        return True
    lead_match = score(lead, intro, weights)
    body_match = score(full, body, weights)
    return (title_match >= .50 and max(lead_match, body_match) >= .25 or
            lead_match >= .45 and body_match >= .23 or
            body_match >= .39 and lead_match >= .31)


def rank(rows, coverage_items, now):
    """Use group leaders rather than transitive chains to avoid merging unrelated events."""
    by_url = {}
    counts = Counter()
    for row in rows:
        title = words(row['title'])
        summary = row.get('summary') or ['']
        lead = title | words(summary[0])
        body = lead | words(' '.join(summary[1:]))
        counts.update(body)
        by_url[row['url']] = (title, lead, body)
        row['id'] = sha256(row['url'].encode()).hexdigest()[:16]
    weights = {w: 1 + log((1 + len(rows)) / (1 + n)) for w, n in counts.items()}
    signals = [(words(title), outlet(src), date) for title, src, date in coverage_items
               if src and 0 <= now - date <= 7 * DAY]
    groups = []
    for row in sorted(rows, key=lambda x: (-x['date'], x['url'])):
        vector = by_url[row['url']]
        for group in groups:
            lead = group[0]
            if lead['date'] - row['date'] > 2 * DAY:
                continue
            if matches(vector, by_url[lead['url']], weights):
                group.append(row)
                break
        else:
            groups.append([row])

    for group in groups:
        publishers = {outlet(row['source']) for row in group}
        for row in group:
            title = by_url[row['url']][0]
            for other, source, date in signals:
                if source in publishers or not source or abs(date - row['date']) > 2 * DAY:
                    continue
                if title == other or (len(title & other) >= 4 and score(title, other, weights) >= .65):
                    publishers.add(source)
        for row in group:
            # Prefer original Vietnamese reporting within the same event on the same day.
            day = (row['date'] + 7 * 3600) // DAY
            peers = [x for x in group if (x['date'] + 7 * 3600) // DAY == day]
            best = max(peers, key=lambda x: (x.get('originalLang') == 'vi', x['date'], x['url']))
            age = max(0, now - max(x['date'] for x in peers)) / 3600
            penalty = 1 if row is best else .94
            row['event'] = group[0]['id']
            row['coverage'] = len(publishers) - 1
            row['heat'] = round(penalty * (1 + .58 * log2(len(publishers))) * 2 ** (-age / 22), 6)

    return sorted(rows, key=lambda x: (-x['heat'], -x['date'], x['url']))
