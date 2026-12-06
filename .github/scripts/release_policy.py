"""Fixed brand baseline and append-only editorial release policy."""
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

MUTABLE = {
    'sitemap.xml', 'mind/sitemap.xml', 'mind/index.html',
    'mind/series/daily_ai/index.html', 'mind/series/research_review/index.html',
}
ARTICLE = re.compile(r'mind/LAV-[0-9]{4}/index\.html\Z')
COVER_NAME = 'telegram-image.png'
COVER = re.compile(r'mind/LAV-[0-9]{4}/telegram-image\.png\Z')
MAX_COVER_BYTES = 10_000_000
MANIFEST = '.github/site-manifest.json'
SOURCES = '.github/article-sources.json'


def fail(reason):
    raise SystemExit(reason)


def policy(manifest, sources, baseline):
    if not isinstance(manifest, dict) or not isinstance(sources, dict):
        fail('invalid_release_manifest')
    if not baseline.keys() <= manifest.keys():
        fail('missing_original_brand_file')
    for name, digest in manifest.items():
        if not isinstance(digest, str) or not re.fullmatch(r'[a-f0-9]{64}', digest):
            fail('invalid_manifest_digest')
        if name in baseline and name not in MUTABLE and digest != baseline[name]:
            fail('original_brand_bytes_changed')
        if name not in baseline and not (ARTICLE.fullmatch(name) or COVER.fullmatch(name)):
            fail('unexpected_editorial_path')
    articles = {name for name in manifest if ARTICLE.fullmatch(name)}
    for name in manifest:
        if COVER.fullmatch(name) and name.removesuffix(COVER_NAME) + 'index.html' not in articles:
            fail('cover_requires_article')
    if set(sources) != articles:
        fail('source_map_must_match_articles')
    for links in sources.values():
        if (not isinstance(links, list) or not links
                or len(links) > 40 or len(set(links)) != len(links)):
            fail('invalid_article_source_list')
        for link in links:
            if not isinstance(link, str) or any(c.isspace() for c in link):
                fail('invalid_article_source')
            url = urlsplit(link)
            if (url.scheme != 'https' or not url.hostname or url.username
                    or url.password or url.port not in (None, 443)
                    or url.hostname in ('localhost', 'github.com', 'raw.githubusercontent.com')
                    or not url.hostname.isascii()
                    or re.search(r'(?:token|password|secret|signature|api_key)=', url.query, re.I)):
                fail('invalid_article_source')


def compare(previous, current, previous_sources, current_sources):
    for name, digest in previous.items():
        if name not in current:
            fail('deleting_public_file_forbidden')
        if ARTICLE.fullmatch(name) and (
            current[name] != digest or current_sources.get(name) != previous_sources.get(name)
        ):
            fail('published_article_immutable')
        if COVER.fullmatch(name) and current[name] != digest:
            fail('published_cover_immutable')
        if ARTICLE.fullmatch(name):
            cover = name.removesuffix('index.html') + COVER_NAME
            if cover in current and cover not in previous:
                fail('cannot_add_cover_to_published_article')


def previous_json(ref, path):
    return json.loads(subprocess.check_output(['git', 'show', ref + ':' + path]))


def verify_transition(before):
    if not re.fullmatch(r'[0-9a-f]{40}', before) or before == '0' * 40:
        fail('explicit_predecessor_required')
    parent = subprocess.check_output(['git', 'rev-parse', 'HEAD^'], text=True).strip()
    if parent != before:
        fail('single_fast_forward_release_required')
    changed = subprocess.check_output(
        ['git', 'diff', '--name-only', '-z', before, 'HEAD']
    ).decode().split('\0')
    for path in filter(None, changed):
        if path in (MANIFEST, SOURCES):
            continue
        if not path.startswith('site/') or (
            path[5:] not in MUTABLE and not ARTICLE.fullmatch(path[5:])
            and not COVER.fullmatch(path[5:])
        ):
            fail('release_cannot_change_site_controls_or_brand')
    compare(
        previous_json(before, MANIFEST), json.loads(Path(MANIFEST).read_text()),
        previous_json(before, SOURCES), json.loads(Path(SOURCES).read_text()),
    )
