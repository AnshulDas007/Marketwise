import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from marketwise.report import MarketBrief
from scripts.build_pages import build


class PagesTests(unittest.TestCase):
    def test_build_uses_relative_links_and_contains_no_server_forms(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            build(site)
            for page in site.glob("*.html"):
                text = page.read_text(encoding="utf-8")
                self.assertNotIn("<form", text)
                self.assertNotIn("csrf", text)
                self.assertNotIn("built-in method", text)
                for link in re.findall(r'(?:href|src)="([^"]+)"', text):
                    if link.startswith(("https://", "#")):
                        continue
                    self.assertFalse(link.startswith("/"))
                    self.assertTrue((site / link).is_file(), link)
            runs = []
            for path in site.glob("*/brief.json"):
                brief = MarketBrief.model_validate(json.loads(path.read_text(encoding="utf-8")))
                self.assertEqual(
                    brief.markdown(), path.with_suffix(".md").read_text(encoding="utf-8")
                )
                runs.append(bool(brief.run_notes["clarifications"]))
            self.assertEqual(set(runs), {False, True})

    def test_build_refuses_a_nonempty_directory(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            (site / "unrelated").touch()
            with self.assertRaises(ValueError):
                build(site)
