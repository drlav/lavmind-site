import json
import unittest
from pathlib import Path

from release_policy import policy, compare

BASE = json.loads(Path('.github/brand-baseline.json').read_text())
ARTICLE = 'mind/LAV-0004/index.html'
DIGEST = '1' * 64
LINKS = {ARTICLE: ['https://developers.openai.com/api/docs/guides/prompt-engineering']}


class PolicyTests(unittest.TestCase):
    def test_baseline(self):
        policy(BASE, {}, BASE)

    def test_new_article(self):
        policy(BASE | {ARTICLE: DIGEST}, LINKS, BASE)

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
