"""Send only aggregate counts for the Actions summary."""
import datetime as dt
import json
from pathlib import Path
import os


def snapshot(data):
    rows = data['items']
    stamp = dt.datetime.fromtimestamp(data['updated'], dt.timezone(dt.timedelta(hours=7)))
    return {'edition': stamp.isoformat(), 'articles': len(rows),
            'publishers': len({x['source'] for x in rows}),
            'events': len({x['event'] for x in rows}),
            'translated': sum(x['originalLang']=='en' for x in rows),
            'bilingual': sum(bool(x.get('english')) for x in rows)}


if __name__ == '__main__':
    doc = json.loads(Path('site/news.js').read_text(encoding='utf8').removeprefix('const news='))
    counts = snapshot(doc)
    print(counts)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf8') as stream:
            print(f"\n**{counts['articles']} bài · {counts['events']} sự kiện · "
                  f"{counts['publishers']} nguồn · {counts['bilingual']} bài song ngữ**", file=stream)
