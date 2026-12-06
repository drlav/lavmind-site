import json
import unittest
from pathlib import Path

from release_policy import compare, policy
from verify_site import Document, cover_bytes_valid, validate_cover_markup

BASE = json.loads(Path('.github/brand-baseline.json').read_text())
ARTICLE = 'mind/LAV-0004/index.html'
COVER = 'mind/LAV-0004/telegram-image.png'
DIGEST = '1' * 64
LINKS = {ARTICLE: ['https://developers.openai.com/api/docs/guides/prompt-engineering']}


class PolicyTests(unittest.TestCase):
    def test_baseline(self):
        policy(BASE, {}, BASE)

    def test_new_article(self):
        policy(BASE | {ARTICLE: DIGEST}, LINKS, BASE)

    def test_new_article_with_its_own_cover(self):
        policy(BASE | {ARTICLE: DIGEST, COVER: '2' * 64}, LINKS, BASE)

    def test_orphan_and_unreviewed_paths_refused(self):
        for path in (COVER, 'mind/LAV-0004/cover.png', 'assets/telegram-image.png'):
            with self.assertRaises(SystemExit):
                policy(BASE | {path: DIGEST}, {}, BASE)

    def test_previous_cover_is_immutable(self):
        page = BASE | {ARTICLE: DIGEST}
        before = page | {COVER: '2' * 64}
        for after in (page, before | {COVER: '3' * 64}):
            with self.assertRaises(SystemExit):
                compare(before, after, LINKS, LINKS)
        with self.assertRaises(SystemExit):
            compare(page, before, LINKS, LINKS)

    def test_required_cover_alt_and_local_file(self):
        for src, alt in (
            ('telegram-image.png', ''),
            ('https://example.com/image.png', 'Учебное изображение'),
            ('/mind/LAV-0020/telegram-image.png', 'Учебное изображение'),
        ):
            doc = Document()
            doc.feed(f'<img class="editorial-cover" src="{src}" alt="{alt}">')
            with self.assertRaises(SystemExit):
                validate_cover_markup(ARTICLE, doc, {COVER: b'bytes'})
        doc = Document()
        doc.feed('<img class="editorial-cover" src="telegram-image.png" alt="Учебное изображение">')
        validate_cover_markup(ARTICLE, doc, {COVER: b'bytes'})
        with self.assertRaises(SystemExit):
            validate_cover_markup(ARTICLE, doc, {})
        original = next(Path('site/assets').glob('og.*.png')).read_bytes()
        self.assertTrue(cover_bytes_valid(original))
        self.assertFalse(cover_bytes_valid(b'<svg></svg>'))

    def test_homepage_change_refused(self):
        with self.assertRaises(SystemExit):
            policy(BASE | {'index.html': DIGEST}, {}, BASE)

    def test_private_paths_refused(self):
        with self.assertRaises(SystemExit):
            policy(BASE | {'post.md': DIGEST}, {}, BASE)

    def test_source_links_required(self):
        with self.assertRaises(SystemExit):
            policy(BASE | {ARTICLE: DIGEST}, {}, BASE)

    def test_credentials_in_links_refused(self):
        with self.assertRaises(SystemExit):
            policy(BASE | {ARTICLE: DIGEST}, {ARTICLE: ['https://example.com/?token=x']}, BASE)

    def test_prior_article_cannot_be_deleted_or_modified(self):
        before = BASE | {ARTICLE: DIGEST}
        for after in (BASE, before | {ARTICLE: '2' * 64}):
            with self.assertRaises(SystemExit):
                compare(before, after, LINKS, LINKS)

    def test_previous_sources_immutable(self):
        with self.assertRaises(SystemExit):
            compare(BASE | {ARTICLE: DIGEST}, BASE | {ARTICLE: DIGEST}, LINKS,
                    {ARTICLE: ['https://example.com/']})

if __name__ == '__main__':
    unittest.main()
