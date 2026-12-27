import concurrent.futures as cf
import datetime as dt
import email.utils
import html
import json
import pathlib
import re
import urllib.request
import xml.etree.ElementTree as ET

feeds = [
    ('VnExpress','https://vnexpress.net/rss/so-hoa.rss',''),
    ('Google News','https://news.google.com/rss/search?q=%22tr%C3%AD+tu%E1%BB%87+nh%C3%A2n+t%E1%BA%A1o%22+OR+OpenAI+when:5d&hl=vi&gl=VN&ceid=VN:vi','AI'),
    ('Google News','https://news.google.com/rss/search?q=%22b%C3%A1n+d%E1%BA%ABn%22+OR+%22vi+m%E1%BA%A1ch%22+OR+TSMC+when:7d&hl=vi&gl=VN&ceid=VN:vi','Chip'),
    ('TechCrunch','https://techcrunch.com/category/artificial-intelligence/feed/','AI'),
    ("Tom’s Hardware",'https://www.tomshardware.com/feeds/all',''),
    ('NVIDIA','https://blogs.nvidia.com/feed/','AI')
]
def read(feed):
    name,url,default=feed
    rows=[]
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; NioRadar/1.0)'})
        with urllib.request.urlopen(req,timeout=20) as res:
            root=ET.fromstring(res.read(6000000))
        for item in root.findall('.//item'):
            try:
                source=item.findtext('source') or name
                title=html.unescape(item.findtext('title')).removesuffix(' - '+source).strip()
                link=item.findtext('link').strip()
                date=int(email.utils.parsedate_to_datetime(item.findtext('pubDate')).timestamp())
                tags=[]
                if re.search(r'\b(chips?|chipset|vi mạch|bán dẫn|vi xử lý|bộ xử lý|gpu|cpu|tsmc|intel|amd|ryzen|dram|hbm|semiconductors?|snapdragon|geforce|risc-v|asml)\b',title,re.I): tags.append('Chip')
                if re.search(r'\b(AI|trí tuệ nhân tạo|openai|chatgpt|gpt|llm|gemini|claude|anthropic|deepseek|machine learning)\b',title,re.I): tags.append('AI')
                if default and default not in tags: tags.append(default)
                if tags and title and link.startswith('https://'):
                    rows.append(dict(title=title,url=link,date=date,source=source,tags=tags,vi=name in ('VnExpress','Google News')))
            except (ValueError,TypeError,AttributeError,OverflowError):
                continue
    except Exception as err:
        print(name,str(err))
    print(name,default,len(rows))
    return sorted(rows,key=lambda r:-r['date'])[:35]

if __name__=='__main__':
    with cf.ThreadPoolExecutor(6) as pool:
        items={r['title'].casefold():r for batch in pool.map(read,feeds) for r in batch}
    if not all(any(t in x['tags'] for x in items.values()) for t in ('AI','Chip')):
        raise SystemExit('Missing topic, keeping previous deployment')
    data=dict(updated=int(dt.datetime.now().timestamp()),items=sorted(items.values(),key=lambda r:-r['date']))
    pathlib.Path('site/news.js').write_text('const news='+json.dumps(data,ensure_ascii=False),encoding='utf8')
