import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from postage import check_announcements
from postage.check_announcements import candidate, Page

class AnnouncementTests(unittest.TestCase):
    def test_languages(self):
        for text in ("Post und Preisüberwacher vereinbaren Preisanpassungen ab 2027",
                     "New international letter postage prices effective January 2027",
                     "La Poste annonce une augmentation des tarifs courrier 2027",
                     "Correos anuncia nuevas tarifas de cartas 2027"):
            with self.subTest(text=text):
                self.assertTrue(candidate(text, 2026))
    def test_current_price_not_enough(self):
        self.assertFalse(candidate("International letter postage 1.90 CHF",2026))
        self.assertFalse(candidate("New postage prices 2024",2026))
    def test_link(self):
        page=Page()
        page.feed('<a href="/news">Neue Briefpreise ab 2027</a>')
        self.assertEqual(page.links,[("/news","Neue Briefpreise ab 2027")])
        self.assertTrue(candidate(page.links[0][1],2026))

    def test_public_report_omits_coverage_diagnostics(self):
        finding = {"url": "https://post.example/prices", "countries": ["Example"],
                   "excerpt": "New tariff", "status": "needs_review"}
        error = {"url": "https://post.example/unavailable", "countries": ["Private gap"],
                 "error": "Source lookup failed"}
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "rates.json").write_text('{"rates": []}', encoding="utf-8")
            (base / "announcement_sources.json").write_text('[]', encoding="utf-8")
            stdout = io.StringIO()
            with patch.object(check_announcements, "BASE", base), patch.object(
                    check_announcements, "run", side_effect=[[([finding], [], error)], []]), redirect_stdout(stdout):
                check_announcements.main()
            report = json.loads((base / "announcement_report.json").read_text(encoding="utf-8"))
        self.assertEqual(set(report), {"checked_at", "findings", "disclaimer"})
        self.assertEqual(report["findings"], [dict(finding, already_linked=False)])
        self.assertEqual(stdout.getvalue().strip(), "1 tariff candidates. No prices changed.")
