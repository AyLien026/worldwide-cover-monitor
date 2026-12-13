#!/usr/bin/env python3
"""Worldwide Covers Monitor, Python 3.9+, mit optionaler PDF-Textauswertung."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html import unescape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "items.json"
JS = ROOT / "data" / "items.js"
SOURCE_JS = ROOT / "data" / "sources.js"
STATE = ROOT / "data" / "state.json"
PDF_STATE = ROOT / "data" / "pdf_state.json"
RETIRED_IDS = ROOT / "data" / "retired_ids.json"
USER_AGENT = "WorldwideCoversMonitor/1.0 (philatelic RSS watcher; contact via site owner)"
MAX_ITEMS = 400
ARCHIVE_DAYS = 40
SELECTED_NEWS_PER_WEEK = 3
ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/elements/1.1/}"


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.ignore = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignore += 1
        if tag in ("p", "h1", "h2", "h3", "li", "br"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.ignore = max(0, self.ignore - 1)
        self.parts.append(" ")

    def handle_data(self, data):
        if not self.ignore:
            self.parts.append(data)


def clean_html(raw):
    h = TextExtractor()
    h.feed(raw or "")
    return re.sub(r"\s+", " ", unescape("".join(h.parts))).strip()


def text(elem, path, default=""):
    target = elem.find(path)
    return "".join(target.itertext()).strip() if target is not None else default


def normalize_url(url):
    p = urllib.parse.urlsplit((url or "").strip())
    if p.scheme not in ("http", "https") or not p.netloc:
        return ""
    query = [(k,v) for k,v in urllib.parse.parse_qsl(p.query) if not k.lower().startswith("utm_") and k.lower() not in {"fbclid","gclid"}]
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", urllib.parse.urlencode(query), ""))


def stable_id(source_id, url, title=""):
    key = normalize_url(url) or (source_id + "::" + title.casefold())
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]


def parse_feed(xml_data, source):
    root = ET.fromstring(xml_data)
    items = []
    if root.tag == ATOM + "feed":
        entries = root.findall(ATOM + "entry")
        for node in entries:
            title = text(node, ATOM + "title")
            links = node.findall(ATOM + "link")
            url = next((x.get("href", "") for x in links if x.get("rel", "alternate") == "alternate"), "")
            url = url or next((x.get("href", "") for x in links), "")
            summary = text(node, ATOM + "summary") or text(node, ATOM + "content")
            published = text(node, ATOM + "published") or text(node, ATOM + "updated")
            items.append(make_item(source, title, url, summary, published))
    else:
        entries = root.findall(".//item")
        for node in entries:
            title = text(node, "title")
            url = text(node, "link")
            summary = text(node, "description")
            published = text(node, "pubDate") or text(node, DC + "date")
            items.append(make_item(source, title, url, summary, published))
    return [i for i in items if i]


def classify_category(category, source_id, title, summary="", kind=""):
    """Identify stamp release announcements without treating generic bulletins as issues."""
    if category != "Philatelie":
        return category
    if source_id == "liechtenstein-philately-brochures":
        return "New stamps"
    if re.search(r"\b(?:auction|auctions|rarities|forgery|forgeries|counterfeit|historical stamps|stamp collecting tips|(?:18|19)\d\d (?:Christmas )?stamps?)\b", title, re.I):
        return category
    if kind == "official_news_links":
        if re.search(r"\b(?:postmarks?|handstamps?|special cancellations?|post office cancel)\b", title, re.I):
            return "Sonderstempel"
        if re.search(r"\bstamps?\s+(?:programme|program|calendar|competition|vote)\b", title, re.I):
            return category
        if re.search(r"\bstamps?\s+(?:will |to )?(?:celebrate|commemorate|depict|feature|honou?r)\b|\b(?:unveils?|issues?|launches|new)\b.{1,55}\bstamps?\b", title, re.I):
            return "New stamps"
    # Official source descriptions are often generic; only use actual RSS article summaries.
    text = title + (" " + summary if kind == "rss" else "")
    if re.search(r"\b(?:new\s+(?:(?:postage|commemorative|definitive)\s+)?stamps?|stamps?\s+(?:issues?|releases?|launch(?:es|ed)?)|(?:issues?|releases?|launch(?:es|ed)?|unveils?|introduces?)\s+(?:(?:a|an|the|its|new|commemorative|definitive|postage|[0-9]+)\s+){0,4}stamps?|(?:christmas|holiday|festive)\s+stamps?|briefmarkenneuausgaben?|neue[nr]?\s+(?:briefmarken?|sondermarken?)|(?:timbres?\s+nouveaux|nouveaux\s+timbres?))\b", text, re.I):
        return "New stamps"
    return category


def make_item(source, title, url, summary="", published=""):
    title = clean_html(title)
    url = normalize_url(url)
    if not title or not url:
        return None
    return {
        "id": stable_id(source["id"], url, title),
        "title": title[:200],
        "url": url,
        "source": source["name"],
        "source_id": source["id"],
        "category": classify_category(source.get("category", "Sonstiges"), source["id"], title, clean_html(summary), source.get("kind", "")),
        "summary": clean_html(summary)[:160],
        "published": published[:70],
        "first_seen": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "review_status": "ungeprüft",
        "priority": source.get("priority", "normal")
    }



class OfficialLinkScanner(HTMLParser):
    """Extrahiert anklickbare Originaldokumente samt kurzem vorherigem Kontext."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.recent = ""
        self.links = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")
            self.current = {"href": href, "text": "", "context": self.recent[-360:]}

    def handle_data(self, data):
        fragment = re.sub(r"\s+", " ", data or " ")
        if self.current is not None:
            self.current["text"] += fragment
        else:
            self.recent = (self.recent + " " + fragment)[-1000:]

    def handle_endtag(self, tag):
        if tag == "a" and self.current is not None:
            self.links.append(self.current)
            self.recent = (self.recent + " " + self.current["text"])[-1000:]
            self.current = None



class OfficialNewsRowScanner(HTMLParser):
    """Keep each official news-table row together, avoiding adjacent-story title leakage."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.current = {"text": [], "urls": []}
        elif tag == "a" and self.current is not None:
            href = dict(attrs).get("href", "")
            if href:
                self.current["urls"].append(href)

    def handle_data(self, data):
        if self.current is not None and data.strip():
            self.current["text"].append(data.strip())

    def handle_endtag(self, tag):
        if tag == "tr" and self.current is not None:
            self.rows.append(self.current)
            self.current = None


def parse_official_pdf_links(page, source):
    """Track new explicitly named official PDF bulletins without claiming to read the PDF."""
    scanner = OfficialLinkScanner()
    scanner.feed(page)
    pattern = re.compile(source["url_pattern"], re.I)
    items, seen = [], set()
    for entry in scanner.links:
        url = normalize_url(urllib.parse.urljoin(source["url"], unescape(entry["href"])))
        if not url or url in seen or not pattern.search(url):
            continue
        if not re.search(r"\.pdf(?:$|\?)", url, re.I):
            continue
        filename = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])
        title = re.sub(r"[_\-.]+", " ", filename.removesuffix(".pdf")).strip()
        item = make_item(source, title, url, source.get("summary", "Official PDF bulletin; open it for cancellation dates and requirements."))
        if item:
            items.append(item)
            seen.add(url)
            if len(items) >= source.get("max_entries", 4):
                break
    if not items:
        raise ValueError("No matching official bulletin PDF links: page structure or filename changed")
    return items


def parse_official_news_table(page, source):
    """Find dated special-handstamp articles in a single official HTML news table."""
    scanner = OfficialNewsRowScanner()
    scanner.feed(page)
    pattern = re.compile(source["row_pattern"], re.I)
    items, seen = [], set()
    for row in scanner.rows:
        row_text = re.sub(r"\s+", " ", " ".join(row["text"])).strip()
        if not pattern.search(row_text):
            continue
        date_match = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b", row_text)
        if source.get("min_year") and (not date_match or int(date_match.group(3)) < int(source["min_year"])):
            continue
        title = row_text[:date_match.start()].strip() if date_match else row_text
        title = re.sub(r"\bGo to Article\b", "", title, flags=re.I).strip(" -|")
        for href in row["urls"]:
            url = normalize_url(urllib.parse.urljoin(source["url"], unescape(href)))
            if not url or url in seen or not re.search(r"/news-details\?id=\d+", url, re.I):
                continue
            published = ("News published: " + date_match.group(0)) if date_match else ""
            item = make_item(source, title, url, source.get("summary", "Official special-handstamp notice; verify the use date in the linked article."), published)
            if item:
                items.append(item)
                seen.add(url)
            break
        if len(items) >= source.get("max_entries", 8):
            break
    if not items:
        raise ValueError("No matching special-handstamp rows found: news table structure or topic may have changed")
    return items


def parse_official_bulletins(page, source):
    """Erfasst einzelne Bulletins/PDFs einer offiziellen Veröffentlichungsseite.

    Liest nur Linktitel und Umfeld, niemals den vollständigen PDF-Text.
    PDF-Fingerprinting kann separat im Live-Lauf aktiviert werden.
    """
    from pdf_reader import is_pdf
    scanner = OfficialLinkScanner()
    scanner.feed(page)
    pattern = re.compile(source["title_pattern"], re.I)
    results = []
    seen = set()
    for link in scanner.links:
        url = normalize_url(urllib.parse.urljoin(source["url"], unescape(link["href"])))
        if not url or url in seen:
            continue
        if source.get("pdf_only") and not is_pdf(url):
            continue
        combined = link["context"] + " " + link["text"]
        matches = list(pattern.finditer(combined))
        if not matches:
            continue
        match = matches[-1]
        # Die Fundstelle direkt vor dem Link ist relevant; ein zufälliger Treffer
        # weiter oben in einer Navigation soll nicht falsch zugeordnet werden.
        if match.end() < len(combined) - 190:
            continue
        title = re.sub(r"\s+", " ", match.group(0)).strip()
        item = make_item(source, title, url, source.get("summary", "Offizielle Ausgabe; Details im Originaldokument prüfen."))
        if item:
            results.append(item)
            seen.add(url)
            if source["id"] != "swiss-lupe" and len(results) >= source.get("max_entries", 4):
                break
    if not results:
        raise ValueError("Keine passenden Dokumentlinks gefunden; Seitenstruktur oder Selektor prüfen")
    if source["id"] == "swiss-lupe":
        # Years run backwards on this page, but issues within each year run forwards.
        def issue_key(item):
            issue, year = re.findall(r"\d+", item["title"])
            return int(year), int(issue)
        return [max(results, key=issue_key)]
    return results


class NewsLinkScanner(OfficialLinkScanner):
    """Keep a headline with its own date, even when only 'Read more' is linked."""
    def __init__(self):
        super().__init__()
        self.heading = None
        self.headline = ""
        self.before_heading = ""

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag in ("h2", "h3"):
            self.heading = []
            self.before_heading = self.recent[-100:]
        if tag == "a":
            self.current.update(parts=[], after="", headline=self.headline, before=self.before_heading)
            self.headline = ""

    def handle_data(self, data):
        super().handle_data(data)
        part = " ".join(data.split())
        if not part:
            return
        if self.heading is not None:
            self.heading.append(part)
        if self.current is not None:
            self.current["parts"].append(part)
        elif self.links and len(self.links[-1]["after"]) < 80:
            self.links[-1]["after"] += " " + part[:80]

    def handle_endtag(self, tag):
        if tag in ("h2", "h3") and self.heading is not None:
            self.headline = " ".join(self.heading)
            self.heading = None
        super().handle_endtag(tag)


def dated_headline(link, layout):
    """Only parse publication dates at known positions, never event dates in prose."""
    title = " ".join(link["parts"])
    if layout == "singpost":
        title = link["headline"]
        match = re.search(r"(\d{1,2} [A-Za-z]+ 20\d{2})\s*$", link["before"])
        fmt = "%d %B %Y"
    elif layout == "posti":
        match = re.search(r"(\d{1,2}\.\d{1,2}\.20\d{2})$", title)
        title = next(iter(link["parts"]), "")
        fmt = "%d.%m.%Y"
    elif layout == "month_name":
        match = re.match(r"\s*([A-Za-z]+ \d{1,2}, 20\d{2})\b", link["after"])
        fmt = "%B %d, %Y"
    else:
        match = re.match(r"\s*(\d{1,2}/\d{1,2}/20\d{2})\b", link["after"])
        fmt = "%d/%m/%Y"
    if match and title:
        try:
            return title, datetime.strptime(match[1], fmt).date().isoformat()
        except ValueError:
            pass
    return "", ""


COLLECTOR_TOPIC = re.compile(
    r"\b(?:stamps?|postmarks?|handstamps?|special cancellations?|post office cancel|"
    r"first[ -]day(?: covers?)?|postal stationery|franking labels?|philatel\w*|SEPAC|EUROPA|"
    r"joint issues?|polar mail|postal history|souvenir sheets?|miniature sheets?)\b", re.I)
PROMOTION = re.compile(
    r"\b(?:discounts?|special offers?|clearance|sale ends|packaging rates|vote|"
    r"most beautiful|favourite|giveaway|gift guide|opening hours)\b", re.I)


def parse_official_news_links(page, source):
    """Read dated or thematic official press links; do not infer special-cancel availability."""
    scanner = NewsLinkScanner()
    scanner.feed(page)
    url_pattern = re.compile(source["url_pattern"], re.I)
    title_pattern = re.compile(source.get("title_pattern", r".+"), re.I)
    origin = urllib.parse.urlsplit(source["url"]).netloc
    items, seen = [], set()
    layout = source.get("news_layout")
    dated_links = 0
    for link in scanner.links:
        url = normalize_url(urllib.parse.urljoin(source["url"], unescape(link["href"])))
        if (not url or url in seen or
                urllib.parse.urlsplit(url).netloc != origin or
                not url_pattern.search(url)):
            continue
        if layout:
            title, published = dated_headline(link, layout)
            if not published:
                continue
            dated_links += 1
            if not COLLECTOR_TOPIC.search(title) or PROMOTION.search(title):
                continue
        else:
            title = re.sub(r"(?:Read More|Continue Reading)\s*$", "", re.sub(r"\s+", " ", link["text"]).strip(), flags=re.I).strip()
            published = ""
        if not title_pattern.search(title):
            continue
        item = make_item(source, title, url, source.get(
            "summary", "Official philatelic announcement; verify details and postmarks in the original."), published)
        if item:
            items.append(item)
            seen.add(url)
    if not items and not dated_links:
        raise ValueError("No matching official news links; check page structure and patterns")
    return sorted(items, key=lambda x: x["published"], reverse=True)[:source.get("max_entries", 3)]


def pdf_digest(url, max_bytes=25_000_000):
    """PDF-Prüfsumme erkennt auch Änderungen unter einer konstanten Dokument-URL."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf"})
    with urllib.request.urlopen(req, timeout=24) as response:
        digest = hashlib.sha256()
        total = 0
        first = True
        while True:
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            if first:
                if not chunk.lstrip().startswith(b"%PDF-"):
                    raise ValueError("Erwartetes PDF fehlt (keine PDF-Signatur)")
                first = False
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("PDF zu groß (Limit 25 MB)")
            digest.update(chunk)
    return digest.hexdigest()[:20]


def check_usps_issues(source):
    """Prüft fortlaufende USPS-Ausgaben über ihre offiziellen PDF-URLs.

    Das ist ein URL-Verfügbarkeitscheck, KEINE Auswertung einzelner Sonderstempel.
    """
    result = []
    start = int(source.get("start_issue", 22713))
    max_checks = int(source.get("max_probes", 8))
    for num in range(start, start + max_checks):
        year = int(source.get("year", datetime.now(timezone.utc).year))
        url = f"https://about.usps.com/postal-bulletin/{year}/pb{num}/pb{num}.pdf"
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                if resp.status != 200:
                    break
                content_type = (resp.headers.get("Content-Type") or "").lower()
                if "html" in content_type:
                    break
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                break
            raise
        item = make_item(source, f"USPS Postal Bulletin {num} ({year})", url,
                         "Offizielle Ausgabe: Kapitel 'Pictorial Postmarks' und Ersttagsstempel prüfen. Einzeltermine nicht automatisch extrahiert.")
        if item:
            result.append(item)
    if not result:
        raise ValueError("Keine USPS-Ausgabe erreichbar; URL-Prüfung möglicherweise blockiert")
    return result

def parse_deutschepost_page(page, source):
    plain = clean_html(page)
    # Beispiele: 'Ausgabe 24-2026| 04. November 2026' / 'Ausgabe 24–2026'
    match = re.search(r"Ausgabe\s+(\d{1,2})\s*[-–]\s*(20\d{2})", plain, re.I)
    if not match:
        raise ValueError("Keine Ausgabennummer gefunden; HTML möglicherweise geändert")
    issue = f"{match.group(1)}-{match.group(2)}"
    title = f"Neue Ausgabe 'Stempel und Informationen': {issue}"
    item = make_item(source, title, source["url"] + "?ausgabe=" + issue,
                     "Offizielle Deutsche-Post-Übersicht. Konkrete Stempeltermine bitte im verlinkten Heft prüfen.")
    # Datensatz enthält einen Abruflink zur offiziellen Übersichtsseite, keine erfundenen PDFs.
    item["url"] = source["url"]
    item["id"] = stable_id(source["id"], source["url"] + "?ausgabe=" + issue)
    item["published"] = "Ausgabe " + issue
    return [item]


def is_relevant(item, source, keywords):
    if source["kind"] in ("edition_page", "official_bulletins", "official_pdf_links", "official_news_table", "official_news_links", "usps_issues"):
        return True
    haystack = (item["title"] + " " + item["summary"]).casefold()
    return any(word.casefold() in haystack for word in keywords)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/html;q=0.9, */*;q=0.5"})
    with urllib.request.urlopen(req, timeout=18) as resp:
        content = resp.read(2_000_000 + 1)
        if len(content) > 2_000_000:
            raise ValueError("Quelle zu groß (>2 MB)")
        return content


def load_json(path, default):
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def atomic_json(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def write_js(items):
    # JSON is safe inside an external JS file; escape to avoid accidental HTML tag parsing in other contexts.
    JS.write_text("window.WCM_DATA = " + json.dumps(items, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + ";\n", encoding="utf-8")


def write_sources_js(sources):
    catalog = [{k: s.get(k) for k in ("id", "name", "country", "category", "url", "enabled", "note") if k in s} for s in sources]
    SOURCE_JS.write_text("window.WCM_SOURCES = " + json.dumps(catalog, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + ";\n", encoding="utf-8")


def notify_zulip(items):
    if not items:
        return
    vars = ["ZULIP_SITE", "ZULIP_BOT_EMAIL", "ZULIP_API_KEY", "ZULIP_CHANNEL"]
    if not all(os.environ.get(x) for x in vars):
        return
    base = os.environ["ZULIP_SITE"].rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("ZULIP_SITE muss mit https:// beginnen")
    import base64
    credentials = f"{os.environ['ZULIP_BOT_EMAIL']}:{os.environ['ZULIP_API_KEY']}".encode()
    headers = {"Authorization": "Basic " + base64.b64encode(credentials).decode(), "User-Agent": USER_AGENT}
    for item in items[:15]:
        content = f"**{item['title']}**\n\nQuelle: [{item['source']}]({item['url']})\n\nStatus: automatisch gefunden – noch nicht redaktionell geprüft."
        fields = urllib.parse.urlencode({"type": "stream", "to": os.environ["ZULIP_CHANNEL"], "topic": os.environ.get("ZULIP_TOPIC", "Neue Fundstücke"), "content": content}).encode()
        req = urllib.request.Request(base + "/api/v1/messages", data=fields, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=15) as r:
            if r.status not in (200, 201):
                raise RuntimeError(f"Zulip HTTP {r.status}")


def added_at(item):
    """Use the monitor timestamp, not cancellation or issue dates, for retention."""
    try:
        added = datetime.fromisoformat(item["first_seen"].replace("Z", "+00:00"))
        if added.tzinfo is None:
            added = added.replace(tzinfo=timezone.utc)
        return added.astimezone(timezone.utc)
    except (AttributeError, KeyError, TypeError, ValueError):
        # An unknown date alone is not evidence that a record has expired.
        return datetime.max.replace(tzinfo=timezone.utc)


def current_notice(item, source, today):
    """Do not introduce stale stories when a feed adds old material or goes live."""
    value = item.get("published", "")
    if not value:
        return True
    try:
        if source["kind"] == "official_news_table":
            day = datetime.strptime(value, "News published: %d/%m/%Y").date()
        elif source["kind"] in ("rss", "official_news_links"):
            try:
                day = datetime.fromisoformat(value.replace("Z", "+00:00")).date()
            except ValueError:
                day = parsedate_to_datetime(value).date()
        else:
            return True
    except (ValueError, TypeError, OverflowError):
        return True
    return today - timedelta(days=ARCHIVE_DAYS) <= day <= today


def select_news(candidates, existing, selected_sources, now):
    """Limit only the extra press sources, across runs and week boundaries."""
    start = now - timedelta(days=7)
    used = sum(i["source_id"] in selected_sources and added_at(i) > start for i in existing)
    candidates.sort(key=lambda i: i["published"], reverse=True)
    return candidates[:max(0, SELECTED_NEWS_PER_WEEK - used)]


def rolling_archive(records, retired, now):
    cutoff = now.date() - timedelta(days=ARCHIVE_DAYS)
    active = [r for r in records if added_at(r).date() >= cutoff]
    active.sort(key=lambda r: r.get("first_seen", ""), reverse=True)
    kept = active[:MAX_ITEMS]
    # Keep only opaque IDs outside the site. Evergreen links must not resurface.
    live_ids = {r["id"] for r in kept}
    retired.update(r["id"] for r in records if r["id"] not in live_ids)
    return kept


def run(config_path, offline_fixture=None):
    config = load_json(config_path, {})
    write_sources_js(config.get("sources", []))
    sources = [s for s in config.get("sources", []) if s.get("enabled")]
    keywords = config.get("filters", {}).get("keywords", [])
    now = datetime.now(timezone.utc)
    retired = set(load_json(RETIRED_IDS, []))
    existing = rolling_archive(load_json(DATA, []), retired, now)
    existing_ids = retired | {x["id"] for x in existing}
    selected_sources = {s["id"] for s in sources if s.get("selected_news")}
    candidates = []
    new = []
    pdf_parents = []
    errors = {}
    for s in sources:
        try:
            if s["kind"] == "usps_issues":
                parsed = check_usps_issues(s)
            else:
                raw = Path(offline_fixture).read_bytes() if offline_fixture and s["kind"] == "rss" else fetch(s["url"])
                if s["kind"] == "rss":
                    parsed = parse_feed(raw, s)
                elif s["kind"] == "official_pdf_links":
                    parsed = parse_official_pdf_links(raw.decode("utf-8", "replace"), s)
                elif s["kind"] == "official_news_table":
                    parsed = parse_official_news_table(raw.decode("utf-8", "replace"), s)
                elif s["kind"] == "official_news_links":
                    parsed = parse_official_news_links(raw.decode("utf-8", "replace"), s)
                elif s["kind"] == "official_bulletins":
                    parsed = parse_official_bulletins(raw.decode("utf-8", "replace"), s)
                    if s.get("track_pdf_changes"):
                        # Ein neues PDF unter derselben URL bekommt eine neue ID.
                        # Das verhindert übersehene Änderungen an Jahresübersichten.
                        for entry in parsed:
                            if entry["url"].lower().split("?")[0].endswith(".pdf"):
                                digest = pdf_digest(entry["url"])
                                entry["id"] = stable_id(s["id"], entry["url"] + "#sha256=" + digest)
                                entry["summary"] = "Offizielles PDF neu oder inhaltlich geändert; einzelne Termine und Einsendefristen im Dokument prüfen."
                else:
                    parsed = parse_deutschepost_page(raw.decode("utf-8", "replace"), s)
                    # Discover actual PDF links, never guess a download URL.
                    if s["id"] == "deutsche-post-stempel":
                        scanner = OfficialLinkScanner()
                        scanner.feed(raw.decode("utf-8", "replace"))
                        for link in scanner.links:
                            url = normalize_url(urllib.parse.urljoin(s["url"], unescape(link["href"])))
                            path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
                            if url and re.search(r"stempel[_ -]+und[_ -]+(?:info|information).*\.pdf$", path, re.I):
                                pdf_parents.append(dict(parsed[0], url=url))
                                break
            useful = [x for x in parsed if is_relevant(x, s, keywords) and current_notice(x, s, now.date())]
            pdf_parents.extend(i for i in useful if i["id"] not in retired)
            for i in useful:
                if i["id"] not in existing_ids:
                    existing_ids.add(i["id"])
                    if s["id"] in selected_sources:
                        candidates.append(i)
                    else:
                        new.append(i)
            print(f"OK {s['name']}: {len(parsed)} Einträge, {len(useful)} passend")
        except Exception as e:
            errors[s["id"]] = str(e)
            print(f"WARNUNG {s['name']}: {e}", file=sys.stderr)
    new.extend(select_news(candidates, existing, selected_sources, now))
    # Also backfill previously collected direct PDF links, independent of source failures.
    if not offline_fixture:
        try:
            from pdf_reader import scan_documents
            parents = pdf_parents + [i for i in existing if not i.get("pdf_page")]
            pdf_hits, pdf_cache = scan_documents(parents, load_json(PDF_STATE, {}), USER_AGENT)
            atomic_json(PDF_STATE, pdf_cache)
            for i in pdf_hits:
                if i["id"] not in existing_ids:
                    existing_ids.add(i["id"])
                    new.append(i)
        except Exception as e:
            print(f"WARNUNG PDF reader: {e}", file=sys.stderr)
    first_run = not load_json(STATE, {}).get("last_attempt")
    result = rolling_archive(new + existing, retired, now)
    new = [i for i in new if i["id"] not in retired]
    atomic_json(RETIRED_IDS, sorted(retired))
    atomic_json(DATA, result)
    write_js(result)
    atomic_json(STATE, {"last_attempt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "active_sources": len(sources), "new_items": len(new), "source_errors": errors})
    # Kein Benachrichtigungssturm bei der allerersten Bestandsaufnahme.
    if not first_run:
        try:
            notify_zulip(new)
        except Exception as e:
            print(f"WARNUNG Zulip: {e}", file=sys.stderr)
    print(f"Fertig: {len(result)} Archivmeldungen, {len(new)} neue Einträge, {len(errors)} Quellenfehler")
    return 0 if len(errors) < len(sources) else 2


def main():
    p = argparse.ArgumentParser(description="Worldwide Covers Monitor")
    p.add_argument("--config", type=Path, default=ROOT / "sources.json")
    p.add_argument("--offline-fixture", type=str, help="RSS-Beispiel lokal statt Internet abrufen (Test)")
    args = p.parse_args()
    return run(args.config, args.offline_fixture)


if __name__ == "__main__":
    sys.exit(main())
