"""Small, cacheable catalogs for the static reader. Never run external repository code."""
import datetime as dt
import json
import re
from urllib.parse import urlencode
import lxml.html
from extract import plain

REPO = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,125}')
AI = re.compile(r'\b(ai|llms?|machine learning|agents?|deep learning|neural|transformers?|inference|embeddings?|diffusion|rag|gpt|claude|codex|openai|gemini|speech.to.text|pytorch|computer vision|language models?|multimodal)\b',re.I)
TOOLS = [
    ('ollama/ollama','Trò chuyện với mô hình chạy trên máy cá nhân.','MIT'),
    ('ggml-org/whisper.cpp','Chuyển giọng nói thành văn bản và tạo phụ đề.','MIT'),
    ('ggml-org/llama.cpp','Chạy mô hình ngôn ngữ trên CPU hoặc GPU.','MIT'),
    ('AUTOMATIC1111/stable-diffusion-webui','Tạo và chỉnh sửa hình ảnh trên máy cá nhân.','AGPL-3.0'),
    ('huggingface/transformers','Dùng mô hình cho văn bản, hình ảnh và âm thanh bằng Python.','Apache-2.0'),
    ('chroma-core/chroma','Tìm tài liệu theo ý nghĩa để xây dựng trợ lý hỏi đáp.','Apache-2.0'),
]
OWNERS = {'google','openai','meta-llama','mistralai','qwen','deepseek-ai','microsoft','nvidia',
          'huggingfacetb','ibm-granite','stabilityai','black-forest-labs','tiiuae','baai','apple',
          'moonshotai','cohereforai','zai-org','allenai','tencent','facebook','liquidai','stepfun-ai'}


def trending(raw):
    doc = lxml.html.fromstring(raw.decode('utf8','replace'))
    result = []
    for card in doc.xpath('//article[contains(@class,"Box-row")]'):
        path = next(iter(card.xpath('.//h2/a/@href')), '').lstrip('/')
        description = plain(' '.join(card.xpath('.//p//text()')))
        if not REPO.fullmatch(path) or not AI.search(path+' '+description):
            continue
        text = plain(card.text_content())
        stars = re.search(r'([\d,]+) stars? today',text)
        result.append(dict(id=path,description=description[:200],today=stars.group(1) if stars else ''))
    return result[:12]


def repositories(download, now):
    try:
        hits = trending(download('https://github.com/trending?since=daily'))
        if hits:
            return 'trending', hits
    except Exception as err:
        print('Trending:',type(err).__name__)
    since = dt.datetime.fromtimestamp(now-7*86400,dt.timezone.utc).date().isoformat()
    params = urlencode(dict(q='topic:artificial-intelligence archived:false created:>='+since,
                            sort='stars',order='desc',per_page=10))
    doc = json.loads(download('https://api.github.com/search/repositories?'+params))
    return 'weekly', [dict(id=x['full_name'],description=plain(x.get('description'))[:200],
                           stars=x['stargazers_count']) for x in doc['items'] if REPO.fullmatch(x['full_name'])]


def models(download,now):
    found = {}
    for order in ('trendingScore','createdAt'):
        query = urlencode(dict(sort=order,direction=-1,limit=150,full='false'))
        rows = json.loads(download('https://huggingface.co/api/models?'+query))
        for row in rows:
            name = row.get('id','')
            if not REPO.fullmatch(name) or row.get('private') or row.get('disabled'):
                continue
            try:
                date = int(dt.datetime.fromisoformat(row['createdAt'].replace('Z','+00:00')).timestamp())
            except (KeyError,TypeError,ValueError,AttributeError):
                continue
            if not 0 <= now-date <= 30*86400:
                continue
            if name.split('/')[0].lower() not in OWNERS and row.get('likes',0)<20:
                continue
            found[name] = dict(id=name,date=date,task=row.get('pipeline_tag') or '',likes=row.get('likes',0))
        if len(found)>=8:
            break
    return sorted(found.values(), key=lambda x: (-x['date'],-x['likes']))[:12]


def collect(download, now, previous):
    catalog = dict(tools=[dict(id=k,description=v,license=license_id) for k,v,license_id in TOOLS])
    for key,fn in [('models',models), ('repos',repositories)]:
        try:
            data = fn(download,now)
            kind, rows = data if key=='repos' else ('models',data)
            if not rows:
                raise ValueError('Empty catalog')
            catalog[key] = dict(kind=kind,updated=now,items=rows)
        except Exception as err:
            print('::warning::Discovery',key,type(err).__name__)
            prior = previous.get(key) if isinstance(previous,dict) else None
            if isinstance(prior,dict) and 0<=now-prior.get('updated',0)<=7*86400:
                catalog[key] = prior
        block = catalog.get(key,{})
        print('Discover',key,block.get('kind'),len(block.get('items',[])))
    return catalog


def week(items, now):
    rows = [x for x in items if 0<=now-x['date']<7*86400]
    groups = {}
    for row in rows:
        groups.setdefault(row['event'],[]).append(row)
    def priority(group):
        return (len(set(x['source'] for x in group)),max(x['coverage'] for x in group),
                max(x['date'] for x in group))
    top = sorted(groups.values(),key=priority,reverse=True)[:7]
    return dict(start=now-7*86400,events=len(groups),articles=len(rows),
                ai=sum(any('AI' in x['tags'] for x in group) for group in groups.values()),
                chip=sum(any('Chip' in x['tags'] for x in group) for group in groups.values()),
                ids=[group[0]['id'] for group in top])
