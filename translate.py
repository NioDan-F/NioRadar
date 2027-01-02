"""English to Vietnamese in the build, without sending stories to a translation service."""
import hashlib
import os
import re
import shutil
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path

# VietAI EnViT5, OpenRAIL, quantized for CPU. Pin data files, never load remote code.
MODEL = 'https://huggingface.co/luigi000/envit5-translation-ct2-int8/resolve/f68ae0e2639dacde555fe91a36b74d662848d681/'
HASHES = {
    'config.json': 'f1859dad6c46f6b301b97634821e6f6f8928b6323293072e759ca68946dbf601',
    'shared_vocabulary.json': '89afe9585b3730300157f6039647dfb9bd5e69063f90b6072e59ddfd95fafa0d',
    'spiece.model': '3b4eda923bbac1726e8fda66254a8783ecc705be5577149ee8c98074efdb5de5',
    'model.bin': 'e8a3d9be0fc077668972ed89c351cc4c911a09e9e3c6d8966478c113fc85ff8e',
}


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def model_path():
    root = Path(os.getenv('NIORADAR_MODEL', Path.home() / '.cache' / 'nioradar' / 'envit5'))
    root.mkdir(parents=True, exist_ok=True)
    for name, checksum in HASHES.items():
        dest = root / name
        if dest.exists() and digest(dest) == checksum:
            continue
        temp = dest.with_suffix('.part')
        with urllib.request.urlopen(MODEL + name, timeout=90) as stream, temp.open('wb') as out:
            shutil.copyfileobj(stream, out)
        if digest(temp) != checksum:
            raise ValueError('Invalid model file: ' + name)
        temp.replace(dest)
    return root


# The model sometimes translates product names literally. Keep these as opaque
# tokens, along with domains that might otherwise be split at a period.
PROTECTED = re.compile(
    r'\b(?:(?:[\w-]+\.)+(?:com|ai|io|org|net|dev|vn)|'
    r'Anthropic|Omniverse|Perplexity(?: Computer)?|Palo Alto Networks|Terra Security)\b')
BRANDS = re.compile(r'\b(?:OpenAI|ChatGPT|Anthropic|Devin|Gemini|NVIDIA|Microsoft|Google|'
                    r'Claude|AMD|Intel|TSMC|DeepSeek|Perplexity|Omniverse)\b', re.I)


def protect(line):
    names = {}

    def mask(match):
        name = match.group()
        if name not in names:
            names[name] = f'NRX{len(names)}'
        return names[name]

    if re.search(r'NRX\d+', line, re.I):
        return line, {}
    return PROTECTED.sub(mask, line), names


def clean_vi(text, original='', names=None):
    for name, marker in (names or {}).items():
        if not re.search(rf'\b{marker}\b', text, re.I):
            return ''
        text = re.sub(rf'\b{marker}\b', lambda _: name, text, flags=re.I)
    text = text.replace('⁇', ' – ').replace('\u200b', '')
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'^(?:en|vi)\s*:\s*', '', text)
    text = re.sub(r'\s+([,.;!?%:])', r'\1', text)
    text = re.sub(r'"\s*([^"]+?)\s*"', r'“\1”', text)
    text = re.sub(r'\bOpen AI\b|\bOpenai\b', 'OpenAI', text)
    text = re.sub(r'\bChat GPT\b', 'ChatGPT', text, flags=re.I)

    # Only correct ambiguous terms when the matching English word is present.
    for trigger, phrase, replacement in (
        (r'agents?', r'(?:đại lý|đặc vụ|điệp viên|nhân viên) (?=AI\b|Claude\b|ChatGPT\b)', 'tác nhân '),
        (r'agents?', r'AI (?:đại lý|đặc vụ)', 'tác nhân AI'),
        (r'AI models?|language models?', r'người mẫu', 'mô hình'),
        (r'chips?', r'khoai tây chiên', 'chip'),
        (r'DRAM dies', r'DRAM chết', 'đế bán dẫn DRAM'),
        (r'input lag', r'đầu vào chậm', 'độ trễ đầu vào'),
        (r'pop-ups?', r'pop-up', 'cửa sổ bật lên'),
        (r'AI agents?', r'đại lý', 'tác nhân'),
        (r'accelerators?', r'máy (?:gia|tăng) tốc AI', 'bộ tăng tốc AI'),
        (r'chip foundr(?:y|ies)', r'xưởng đúc chip|nhà máy đúc chip', 'nhà máy gia công chip'),
        (r'process node[s]?', r'nút (?:quá trình|xử lý|tiến trình)', 'tiến trình sản xuất'),
        (r'context window[s]?', r'cửa sổ bối cảnh', 'cửa sổ ngữ cảnh'),
        (r'large language model[s]?', r'mô hình ngôn ngữ (?:rộng lớn|khổng lồ)', 'mô hình ngôn ngữ lớn'),
        (r'inference', r'sự suy diễn|sự suy luận', 'suy luận'),
        (r'frontier', r'AI (?:biên giới|Frontier)', 'AI tiên tiến'),
        (r'tokens?', r'thẻ(?= mỗi giây| trên giây)|(?<=triệu )thẻ|(?<=tỷ )thẻ', 'token'),
        (r'pull requests?', r'yêu cầu kéo', 'yêu cầu hợp nhất mã'),
        (r'graphics cards?', r'thẻ đồ họa', 'card đồ họa'),
        (r'foundr(?:y|ies)', r'xưởng đúc', 'nhà máy gia công chip'),
    ):
        if re.search(rf'\b{trigger}\b', original, re.I):
            def fix(m):
                return replacement[0].upper() + replacement[1:] if m.start() == 0 else replacement
            text = re.sub(rf'\b(?:{phrase})\b', fix, text, flags=re.I)
    return text


NUMBER = r'\d+(?:[.,]\d+)*'
SCALES = {'million': 'triệu', 'billion': 'tỷ', 'trillion': 'nghìn tỷ'}
UNITS = re.compile(rf'({NUMBER})\s*(%|percent\b|phần trăm\b|(?:[kMGT]Hz|[KMGT]B|nm|[kmMG]?W|TOPS)\b)')


def quantities(line, vi=False):
    # Numbers may move or change separators. Keep decimal information, units
    # and orders of magnitude so e.g. $1.5 billion cannot become $15 million.
    def normal(value):
        if vi:
            value = value.translate(str.maketrans('.,', ',.'))
        if re.fullmatch(r'\d{1,3}(?:,\d{3})+(?:\.\d+)?', value):
            value = value.replace(',', '')
        return value

    result = Counter((normal(n), '') for n in re.findall(NUMBER, line))
    for n in re.findall(rf'(?<!\w)[−-]({NUMBER})', line):
        result[normal(n), 'negative'] += 1
    for n, unit in UNITS.findall(line):
        result[normal(n), '%' if unit in ('percent', 'phần trăm') else unit] += 1
    for n, suffix in re.findall(rf'\$\s*({NUMBER})\s*(M|B|T|bn)\b', line):
        result[normal(n), {'M': 'triệu', 'B': 'tỷ', 'T': 'nghìn tỷ', 'bn': 'tỷ'}[suffix]] += 1
    for n, scale in re.findall(rf'({NUMBER})\s+(million|billion|trillion|triệu|tỷ|nghìn tỷ)\b',
                               line.lower().replace('tỉ', 'tỷ').replace('ngàn tỷ', 'nghìn tỷ')):
        result[normal(n), SCALES.get(scale, scale)] += 1
    return result


def usable_translation(original, text):
    if not text or len(text) > len(original) * 2.2 or len(text) < .48 * len(original):
        return False
    if re.search(r'\bNRX\d+|\b(?:the|of|for|and|on|with)\s+(?:the|a|an|their)\b|\) Name$', text, re.I):
        return False
    if len(text) > 30 and text.isupper() and not original.isupper():
        return False
    if not re.search(r'[\u0300-\u036fđĐ]', unicodedata.normalize('NFD', text)):
        return False
    if re.search(r'(\b\w{3,}\b)(?:\s+\1){3,}', text, re.I):
        return False
    if '$' in original and not re.search(r'USD|đô ?la|\$', text, re.I):
        return False
    numbers = quantities(original)
    if numbers != quantities(text, vi=True) and numbers != quantities(text):
        return False
    return all(name.casefold() in text.casefold() for name in BRANDS.findall(original))


def translate(lines):
    import ctranslate2
    import sentencepiece
    root = model_path()
    encoder = sentencepiece.SentencePieceProcessor(model_file=str(root / 'spiece.model'))
    model = ctranslate2.Translator(str(root), compute_type='int8', intra_threads=4)
    unique = list(dict.fromkeys(lines))
    masked = [protect(s) for s in unique]
    tokens = [encoder.encode('en: ' + s, out_type=str) + ['</s>'] for s, _ in masked]
    batch = model.translate_batch(tokens, beam_size=2, max_batch_size=16,
                                  max_decoding_length=210, repetition_penalty=1.04)
    result = {source: clean_vi(encoder.decode(out.hypotheses[0]), source, names)
              for source, (_, names), out in zip(unique, masked, batch)}
    failed = [i for i,s in enumerate(unique) if not usable_translation(s,result[s])][:80]
    if failed:
        try:
            retry = model.translate_batch([tokens[i] for i in failed], beam_size=5, num_hypotheses=3,
                                          max_batch_size=8, max_decoding_length=240, repetition_penalty=1.08)
            for i,out in zip(failed,retry):
                source = unique[i]
                for hypothesis in out.hypotheses:
                    candidate = clean_vi(encoder.decode(hypothesis),source,masked[i][1])
                    if usable_translation(source,candidate):
                        result[source] = candidate
                        break
        except RuntimeError as err:
            print('Optional translation retry unavailable:',type(err).__name__)
    return result


# Product announcements often use a name and version followed by a short subtitle.
# Translate only known complete subtitles, preserving the exact product name.
MODEL_TYPES = {
    'decision': 'ra quyết định',
    'reasoning': 'suy luận',
    'language': 'ngôn ngữ',
    'multimodal': 'đa phương thức',
    'ai': 'AI',
}


def translate_headline(original, candidate):
    match = re.fullmatch(
        r'((?:Gemini|Claude|GPT|Lyria|Veo|Gemma)[\w .-]{0,50}):\s+'
        r'[Aa] frontier ([a-zA-Z]+) model[.]?', original)
    if match:
        product, kind = match.groups()
        if kind.lower() in MODEL_TYPES:
            title = f'{product}: Mô hình {MODEL_TYPES[kind.lower()]} tiên tiến'
            if usable_translation(original, title):
                return title
    return candidate
