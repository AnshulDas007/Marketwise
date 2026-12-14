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

    def test_video_player_includes_only_the_finished_video_and_english_captions(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            build(site)
            self.assertIn('href="walkthrough.html"', (site / "index.html").read_text(encoding="utf-8"))
            player = (site / "walkthrough.html").read_text(encoding="utf-8")
            self.assertIn('src="walkthrough.mp4"', player)
            self.assertIn('src="walkthrough.vtt"', player)
            self.assertIn('kind="captions"', player)
            media = {p.name for p in site.rglob("*") if p.suffix in {".mp4", ".vtt", ".wav", ".m4a", ".mp3"}}
            self.assertEqual(media, {"walkthrough.mp4", "walkthrough.vtt"})
            with (site / "walkthrough.mp4").open("rb") as video:
                self.assertEqual(video.read(8)[4:], b"ftyp")
            captions = (site / "walkthrough.vtt").read_text(encoding="utf-8")
            self.assertTrue(captions.startswith("WEBVTT"))
            cues = re.findall(r"^([0-9:.]+) --> ([0-9:.]+)$", captions, re.MULTILINE)
            self.assertTrue(cues)
            previous = ""
            for start, end in cues:
                self.assertLessEqual(previous, start)
                self.assertLess(start, end)
                previous = end

    def test_build_refuses_a_nonempty_directory(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            (site / "unrelated").touch()
            with self.assertRaises(ValueError):
                build(site)
