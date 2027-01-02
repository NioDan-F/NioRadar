"""Check the final static artifacts, including the on-disk RSS snapshot."""
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

site = Path(__file__).resolve().parents[1] / 'site'
edition = json.loads((site / 'news.js').read_text(encoding='utf8').removeprefix('const news='))
rows = edition['items']
ids = {x['id'] for x in rows}
assert len(ids) == len(rows) >= 10
assert len({x['url'] for x in rows}) == len(rows)
assert {'AI','Chip'} == {tag for x in rows for tag in x['tags']}
for x in rows:
    if 'english' in x:
        pair = x['english']
        assert x['originalLang']=='en' and pair['title'].strip()
        assert len(pair['summary'])==len(x['summary']) and all(line.strip() for line in pair['summary'])
    assert x['event'] in ids and re.fullmatch('[0-9a-f]{16}', x['id'])
    assert x['date'] <= edition['updated']
    assert x['vi'] and x['originalLang'] in ['vi','en']
    assert 3 <= len(x['summary']) <= 4 and len(set(x['summary'])) == len(x['summary'])
    assert all(t.strip() and '�' not in t for t in [x['title'],*x['summary']])
    assert urlsplit(x['url']).scheme == 'https'

markup = (site / 'index.html').read_text(encoding='utf8')
elements = re.findall(r'\bid="([^"]+)"', markup)
assert len(set(elements)) == len(elements)
for filename in ['daily.js','reader.js','personal.js','discover.js']:
    for ident in re.findall(r"\$\('([^']+)'\)", (site / filename).read_text(encoding='utf8')):
        assert ident in elements, ident
for asset in re.findall(r'(?:src|href)="(?!#)([^"]+)"', markup):
    assert (site / asset).is_file(), asset
manifest = json.loads((site / 'app.webmanifest').read_text(encoding='utf8'))
for icon in manifest['icons']:
    assert (site / icon['src']).is_file()
print(len(rows),'articles;',len({x['event'] for x in rows}),'events;',len({x['source'] for x in rows}),'publishers')
