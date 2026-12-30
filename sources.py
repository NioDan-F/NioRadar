"""Additional direct publisher feeds for the Vietnamese edition."""

import gzip
import io


# Same tuple shape as update.FEEDS: outlet, URL, language, article body class.
# Keep Tuổi Trẻ's name identical across sections for coverage deduplication.
EXTRA_FEEDS = [
    ('Znews', 'https://znews.vn/rss/cong-nghe.rss', 'vi', 'the-article-body'),
    ('VOV', 'https://vov.vn/rss/cong-nghe.rss', 'vi', 'article-content'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/khoa-hoc.rss', 'vi', 'detail-content'),
    ('Semiconductor Engineering', 'https://semiengineering.com/feed/', 'en', 'post_cnt'),
    ('ExtremeTech', 'https://www.extremetech.com/feed', 'en', 'editor-content'),
]


def feed_limit(name):
    """Limit new translation work on the scheduled runner."""
    return 10 if name in ('Semiconductor Engineering', 'ExtremeTech') else 17


def decode_payload(raw):
    """Some publishers send gzip even when identity encoding is requested."""
    if not raw.startswith(b'\x1f\x8b'):
        return raw
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        data = stream.read(5_000_001)
    if len(data) > 5_000_000:
        raise ValueError('Publisher response exceeds size limit')
    return data
