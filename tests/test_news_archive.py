"""Collector news layouts, rate limit, and rolling archive regression tests."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import monitor as m


SOURCES = {s["id"]: s for s in m.load_json(m.ROOT / "sources.json", {})["sources"]}
NOW = datetime(2026, 12, 13, 9, tzinfo=timezone.utc)


class PostalNewsTests(unittest.TestCase):
    def test_swiss_magazine_latest_issue_and_extensionless_download(self):
        from pdf_reader import is_pdf
        path = "/api/censhare/asset/11586333/master/pdf/0/11586333_master"
        page = f"""
        <h5>Lupe 1/2026</h5><a href="/first.pdf">Herunterladen</a>
        <h5>Lupe 4/2026</h5>PDF, 11.9 MB<a href="{path}">Herunterladen</a>
        <h5>Lupe 4/2025</h5><a href="/old.pdf">Herunterladen</a>
        """
        item, = m.parse_official_bulletins(page, SOURCES["swiss-lupe"])
        self.assertEqual(item["title"], "Lupe 4/2026")
        self.assertEqual(item["url"], "https://www.post.ch" + path)
        self.assertTrue(is_pdf(item["url"]))
        self.assertFalse(is_pdf("https://example.com" + path))
        self.assertFalse(is_pdf(item["url"].replace("/pdf/", "/image/")))

    def test_aland_filters_shop_links_votes_and_external_sites(self):
        src = SOURCES["aland-post-news"]
        page = """
        <a href="/en/blogs/nyheter-och-artiklar/shop">Special offers on stamps</a>December 12, 2026
        <a href="/en/blogs/nyheter-och-artiklar/vote">Your favourite stamp</a>December 11, 2026
        <a href="https://elsewhere.test/en/blogs/nyheter-och-artiklar/extra">New stamps</a>December 10, 2026
        <a href="/en/blogs/nyheter-och-artiklar/programme"><img src="pic.jpg"></a>
        <h3><a href="/en/blogs/nyheter-och-artiklar/programme">Åland Post’s stamp programme for 2027</a></h3>
        <time>November 11, 2026</time>
        <a href="/en/blogs/nyheter-och-artiklar/older">New franking labels</a>November 1, 2026
        """
        items = m.parse_official_news_links(page, src)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["published"], "2026-11-11")
        self.assertEqual(items[0]["category"], "Philatelie")
        self.assertTrue(items[0]["url"].endswith("/programme"))

    def test_posti_takes_headline_and_publication_not_event_date(self):
        page = """
        <a href="/en/latest-news-at-posti/hours"><div>Posti opening hours</div><p>Buy stamps</p>12.11.2026</a>
        <a href="/en/latest-news-at-posti/20261111-2027-stamps">
        <span>Early 2027 stamps will celebrate art</span><p>Coming on 13.1.2027.</p>11.11.2026</a>
        """
        item, = m.parse_official_news_links(page, SOURCES["finland-posti-news"])
        self.assertEqual(item["title"], "Early 2027 stamps will celebrate art")
        self.assertEqual(item["published"], "2026-11-11")
        self.assertEqual(item["category"], "New stamps")

    def test_singpost_read_more_is_scoped_to_its_own_announcement(self):
        page = """
        <div>7 December 2026</div><h2>SingPost unveils Year of the Goat stamps</h2>
        <p>Available on 8 January 2027.</p>
        <a href="/corporate/media-centre/goat">Read More</a>
        <div>8 December 2026</div><h2>Delivering parcels faster</h2>
        <a href="/corporate/media-centre/parcels">Read More</a>
        """
        item, = m.parse_official_news_links(page, SOURCES["singpost-news"])
        self.assertEqual(item["published"], "2026-12-07")
        self.assertTrue(item["url"].endswith("/goat"))
        self.assertEqual(item["category"], "New stamps")

    def test_guernsey_excludes_navigation_and_undated_headlines(self):
        page = """
        <a href="/Collections/Cinderella-Stamps">Cinderella Stamps</a>
        <a href="/current-issues/Sark-Current-Issues">Sark Current Issues</a>
        <a href="/stamp-programmes">Stamp Programmes</a>
        <a href="/no-date">Special stamps</a>
        <h4><a href="/Christmas-stamps">Christmas stamps</a></h4><p>06/10/2026</p>
        """
        src = SOURCES["guernsey-post-news"]
        item, = m.parse_official_news_links(page, src)
        self.assertEqual(item["published"], "2026-10-06")
        self.assertFalse(m.current_notice(item, src, NOW.date()))

    def test_quiet_source_vs_changed_layout(self):
        src = SOURCES["singpost-news"]
        html = '6 December 2026<h2>Parcel collection</h2><a href="/corporate/media-centre/test">Read More</a>'
        self.assertEqual(m.parse_official_news_links(html, src), [])
        with self.assertRaises(ValueError):
            m.parse_official_news_links("<div>Unknown markup</div>", src)

    def test_postmark_and_historical_issue_are_not_new_stamps(self):
        for title, expected in [("Geta post office cancel withdrawn", "Sonderstempel"),
                                ("Canada’s 1898 Christmas stamp", "Philatelie")]:
            item = m.make_item(SOURCES["aland-post-news"], title, "https://example.org/items")
            self.assertEqual(item["category"], expected)

    def test_select_latest_within_rolling_budget(self):
        existing = [{"source_id": src, "first_seen": (NOW-timedelta(days=days)).isoformat()}
                    for src, days in [("ax", 1), ("sg", 6), ("fi", 7), ("bulletin", 1)]]
        stories = [{"published": "2026-12-04"}, {"published": "2026-12-11"}]
        selected = {"ax", "sg", "fi"}
        self.assertEqual(m.select_news(stories, existing, selected, NOW), [{"published":"2026-12-11"}])
        self.assertEqual(m.select_news(stories, existing + existing, selected, NOW), [])


class ArchiveTests(unittest.TestCase):
    def test_age_uses_utc_added_day_even_for_pdfs(self):
        records = [{"id":"old", "first_seen":"2026-11-02T23:59:59Z", "pdf_page":2},
                   {"id":"keep", "first_seen":"2026-11-03T00:00:00+00:00", "published":"2024-01-01"},
                   {"id":"unknown", "first_seen":"undated"}]
        retired = set()
        kept = m.rolling_archive(records, retired, NOW)
        self.assertEqual({i["id"] for i in kept}, {"keep", "unknown"})
        self.assertEqual(retired, {"old"})

    def test_expired_entries_cannot_be_rediscovered_or_notified(self):
        src = SOURCES["deutsche-post-stempel"]
        page = b"Ausgabe 21-2026"
        expired, = m.parse_deutschepost_page(page.decode(), src)
        expired["first_seen"] = "2021-01-01T10:00:00Z"
        with TemporaryDirectory() as folder:
            root = Path(folder)
            paths = {k: root / getattr(m, k).name for k in ("DATA", "JS", "SOURCE_JS", "STATE", "RETIRED_IDS", "PDF_STATE")}
            config = root / "sources.json"
            m.atomic_json(config, {"sources":[src]})
            with patch.multiple(m, **paths), patch.object(m, "fetch", return_value=page), patch.object(m, "notify_zulip") as notify:
                m.atomic_json(m.DATA, [expired])
                m.atomic_json(m.STATE, {"last_attempt":"2026-10-01"})
                for _ in range(2):
                    self.assertEqual(m.run(config, offline_fixture="unused"), 0)
                    self.assertEqual(json.loads(m.DATA.read_text()), [])
                    self.assertEqual(m.JS.read_text().strip(), "window.WCM_DATA = [];")
                    self.assertEqual(json.loads(m.RETIRED_IDS.read_text()), [expired["id"]])
                    notify.assert_called_with([])
