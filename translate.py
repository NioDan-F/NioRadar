"""English to Vietnamese in the build, without sending stories to a translation service."""
import hashlib
import os
import re
import shutil
import urllib.request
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


def clean_vi(text):
    text = text.replace('⁇', ' – ').replace('\u200b', '')
    text = re.sub(r'\s+', ' ', text)
    for before, after in (
        ('Nhân chủng học', 'Anthropic'), ('Mạng Palo Alto', 'Palo Alto Networks'),
        ('An ninh Terra', 'Terra Security'), ('người mẫu', 'mô hình'),
        ('đặc vụ AI', 'tác nhân AI'), ('nhân viên AI', 'tác nhân AI'),
        ('đại lý AI', 'tác nhân AI'), ('đại lý tự động', 'tác nhân tự động'),
        ('yêu cầu kéo', 'yêu cầu hợp nhất mã'), ('máy gia tốc AI', 'bộ tăng tốc AI'),
        ('AI biên giới', 'AI tiên tiến'), ('thẻ mỗi giây', 'token mỗi giây'),
        ('đám mây địa phương', 'máy cục bộ'), ('AI đại lý', 'AI tác nhân'),
    ):
        text = text.replace(before, after)

    text = re.sub(r'^(?:\S{1,3}\s+)?(?:en|vi)\s*:\s*', '', text).strip()
    text = re.sub(r'\s+([,.;!?%])', r'\1', text)
    text = re.sub(r'\bđại lý AI\b', 'tác nhân AI', text, flags=re.I)
    text = re.sub(r'\b(?:Open AI|Openai)\b', 'OpenAI', text)
    text = re.sub(r'\bChat GPT\b', 'ChatGPT', text, flags=re.I)
    return text


def translate(lines):
    import ctranslate2
    import sentencepiece
    root = model_path()
    encoder = sentencepiece.SentencePieceProcessor(model_file=str(root / 'spiece.model'))
    model = ctranslate2.Translator(str(root), compute_type='int8', intra_threads=4)
    unique = list(dict.fromkeys(lines))
    tokens = [encoder.encode('en: ' + s, out_type=str) + ['</s>'] for s in unique]
    batch = model.translate_batch(tokens, beam_size=1, max_batch_size=16,
                                  max_decoding_length=210, repetition_penalty=1.04)
    return {source: clean_vi(encoder.decode(out.hypotheses[0]))
            for source, out in zip(unique, batch)}
