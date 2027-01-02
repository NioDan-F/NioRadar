"""The primary and backup triggers share the same two-hour UTC slot."""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone, timedelta

OFFSET = 17 * 60
PERIOD = 2 * 3600


def slot(now):
    return (now - OFFSET) // PERIOD * PERIOD + OFFSET


def due(now, last):
    return not (slot(now) <= last <= now)


def gate():
    now = int(time.time())
    last = 0
    try:
        url = f'https://niodan-f.github.io/NioRadar/news.js?check={now}'
        with urllib.request.urlopen(url, timeout=12) as response:
            doc = json.loads(response.read(5000000).decode().removeprefix('const news='))
        if len(doc['items']) >= 10:
            last = int(doc['updated'])
    except (OSError, KeyError, ValueError, TypeError) as err:
        print('Could not verify deployed edition, rebuilding:', type(err).__name__)
    run = due(now, last)
    start = datetime.fromtimestamp(slot(now), timezone(timedelta(hours=7)))
    message = f"Khung giờ {start:%d/%m %H:%M} VN · " + ('Tạo bản tin' if run else 'Đã có bản tin trong khung giờ này')
    if last:
        message += f' · Bản gần nhất cách {(now - last) // 60} phút'
    print(message)
    if last and now-last > PERIOD + 3600:
        print('::warning::Last edition is more than three hours old')
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as out:
        print(message, file=out)
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:
        print('due='+str(run).lower(), file=out)


if __name__ == '__main__':
    gate()
