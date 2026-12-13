"""Conservative text-layer extraction from official philatelic PDFs."""
from datetime import datetime, timezone, timedelta
from io import BytesIO
import hashlib
import re
import urllib.parse
import urllib.request

MAX_BYTES = 25_000_000
MAX_PAGES = 80
MAX_DOCUMENTS = 8
MAX_FINDINGS = 12
READER_VERSION = 3

TOPICS = {
    "Sonderstempel": re.compile(r"\b(?:special\s+(?:postmarks?|handstamps?|cancellations?)|pictorial\s+postmarks?|first[- ]day\s+(?:postmarks?|cancellations?)|sonderstempel\w*|ersttagsstempel\w*|erstverwendungsstempel\w*|werbestempel\w*|cachets?\s+(?:spéciaux|spécial|premier\s+jour)|timbres?\s+à\s+date|oblitérations?\s+(?:spéciales?|temporaires?|premier\s+jour))\b", re.I),
    "New stamps": re.compile(r"\b(?:new\s+(?:postage\s+|commemorative\s+)?stamps?|stamp\s+(?:issues?|releases?)|(?:stamp\s+)?issue\s+date|briefmarkenneuausgaben?|neue[nr]?\s+(?:briefmarken?|sondermarken?)|sonderpostwertzeichen|erst(ausgabe|tag)|ausgabetag|nouveaux\s+timbres?|émissions?\s+de\s+timbres?|date\s+d['’]émission|mise\s+en\s+vente)\b", re.I),
    "Poststellen": re.compile(r"\b(?:temporary\s+post\s+offices?|special\s+post\s+offices?|sonderpostämter|sonderpostamt|sonderpoststelle\w*|temporäre\s+poststelle\w*|bureaux?\s+de\s+poste\s+temporaires?)\b", re.I),
}
# Keep dates verbatim; without a local label their meaning is not known.
MONTH = r"(?:Jan(?:uary|uar|vier)?|Feb(?:ruary|ruar)?|février|März|March|mars|Apr(?:il)?|avril|May|Mai|Jun(?:e|i)?|juin|Jul(?:y|i)?|juillet|Aug(?:ust)?|août|Sep(?:t(?:ember|embre)?)?|Okt(?:ober)?|Oct(?:ober|obre)?|Nov(?:ember|embre)?|Dez(?:ember)?|Dec(?:ember)?|décembre)"
DATE = re.compile(r"\b(?:20\d{2}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-](?:20\d{2}|\d{2})|\d{1,2}\.?\s+" + MONTH + r"\.?(?:\s+20\d{2})?|" + MONTH + r"\.?\s+\d{1,2}(?:,\s*20\d{2}|\s+20\d{2})?)\b", re.I)
DEADLINE = re.compile(r"\b(?:deadline|closing date|submission date|submit by|send by|einsendefrist|einsendeschluss|einlieferungsfrist|letzt(?:er|es)\s+einsendetag|date limite)\b", re.I)
ISSUE_DATE = re.compile(r"\b(?:issue date|date of issue|release date|ausgabetag|erstausgabetag|erstverwendungstag|date d['’]émission|mise en vente)\b", re.I)

def is_pdf(url):
    parts = urllib.parse.urlsplit(url)
    if parts.path.lower().endswith(".pdf"):
        return True
    # Swiss Post serves Die Lupe through extensionless Censhare download URLs.
    return parts.hostname == "www.post.ch" and bool(re.fullmatch(
        r"/api/censhare/asset/(\d+)/master/pdf/0/\1_master/?", parts.path))

def download_pdf(url, user_agent):
    request = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "application/pdf"})
    with urllib.request.urlopen(request, timeout=18) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("PDF exceeds 25 MB")
    if not data.lstrip().startswith(b"%PDF-"):
        raise ValueError("Response is not a PDF")
    return data

def extract_pages(data):
    from pypdf import PdfReader
    reader = PdfReader(BytesIO(data), strict=False)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("Encrypted PDF")
    pages = []
    for page in reader.pages[:MAX_PAGES]:
        # Layout mode can preserve columns but does not guarantee their reading order.
        pages.append(page.extract_text() or "")
    return pages, len(reader.pages)

def excerpt(text, limit=22):
    words = text.split()
    return " ".join(words[:limit]) + (" …" if len(words) > limit else "")

def findings_from_pages(parent, pages, now=None):
    """Emit dated candidate passages, never claim to extract verified event dates."""
    now = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    findings, seen = [], set()
    url = parent["url"].split("#", 1)[0]
    for page_no, page in enumerate(pages, 1):
        lines = [re.sub(r"\s+", " ", s).strip() for s in page.splitlines() if s.strip()]
        for n, line in enumerate(lines):
            # Require the topic and date on one line or in its immediate neighborhood.
            if len(line) > 500:
                continue
            for category, pattern in TOPICS.items():
                hit = pattern.search(line)
                if not hit:
                    continue
                context = " ".join(lines[max(0, n-1):n+2])
                date_hits = list(dict.fromkeys(m.group(0) for m in DATE.finditer(context)))
                if not date_hits:
                    continue
                date_label = "Date mentioned (verify)"
                if DATE.search(line):
                    if DEADLINE.search(line) and not ISSUE_DATE.search(line):
                        date_label = "Possible submission deadline"
                    elif ISSUE_DATE.search(line) and not DEADLINE.search(line):
                        date_label = "Possible issue date"
                key = (page_no, category, tuple(d.casefold() for d in date_hits))
                if key in seen:
                    continue
                seen.add(key)
                # The label and date are searchable; the original PDF remains authoritative.
                identity = hashlib.sha256((url + "|" + str(page_no) + "|" + category + "|" + "|".join(key[2])).encode()).hexdigest()[:20]
                findings.append({
                    "id": "pdf-" + identity,
                    "title": hit.group(0) + " — " + " / ".join(date_hits[:2]),
                    "url": url + "#page=" + str(page_no),
                    "source": parent["source"], "source_id": parent["source_id"],
                    "category": category, "summary": excerpt(line),
                    "published": "", "first_seen": now,
                    "review_status": "ungeprüft", "priority": parent.get("priority", "normal"),
                    "pdf_page": page_no, "pdf_bulletin": parent["title"],
                    "pdf_dates": date_hits[:4], "pdf_date_label": date_label,
                })
                if len(findings) >= MAX_FINDINGS:
                    return findings
    return findings

def scan_documents(parents, cache, user_agent):
    """Bound downloads per run; remember completed reads, retry failures later."""
    from ai_reader import enabled, analyze, model_name
    ai_mode = model_name() if enabled() else ''
    now = datetime.now(timezone.utc)
    unique = {}
    for parent in parents:
        url = parent.get("url", "")
        if is_pdf(url) and url not in unique:
            unique[url] = parent
    candidates = []
    for url, parent in unique.items():
        state = cache.get(url, {})
        try:
            checked = datetime.fromisoformat(state.get("checked", ""))
        except (ValueError, TypeError):
            checked = datetime.min.replace(tzinfo=timezone.utc)
        due = (state.get("version") != READER_VERSION or state.get("ai_model", "") != ai_mode
               or now - checked >= timedelta(days=7 if state.get("status") == "error" or state.get("ai_status") == "error" else 30))
        if due:
            candidates.append((checked, url, parent))
    # Never-processed documents precede periodic rechecks.
    candidates.sort(key=lambda entry: entry[0])
    findings = []
    for _, url, parent in candidates[:2 if ai_mode else MAX_DOCUMENTS]:
        previous = cache.get(url, {})
        state = {"checked": now.isoformat(timespec="seconds"), "version": READER_VERSION, "ai_model": ai_mode}
        try:
            data = download_pdf(url, user_agent)
            digest = hashlib.sha256(data).hexdigest()
            if (previous.get("digest") == digest and previous.get("version") == READER_VERSION
                    and previous.get("ai_model", "") == ai_mode and previous.get("ai_status") != "error"
                    and previous.get("status") in ("ok", "no_text")):
                cache[url] = dict(previous, checked=state["checked"])
                continue
            pages, total = extract_pages(data)
            hits = findings_from_pages(parent, pages)
            if ai_mode and any(p.strip() for p in pages):
                try:
                    ai_hits = analyze(parent, pages)
                    if ai_hits:
                        hits = ai_hits
                    state['ai_status'] = 'ok'
                except Exception as exc:
                    # No credentials or response payloads in the public cache or logs.
                    state['ai_status'] = 'error'
                    print('AI reader failed; using keyword findings:', type(exc).__name__)
            findings.extend(hits)
            state.update(digest=digest, status="ok" if any(p.strip() for p in pages) else "no_text", pages_read=len(pages), total_pages=total, findings=len(hits))
        except Exception as exc:
            state.update(status="error", error=str(exc)[:180])
        cache[url] = state
        print("PDF reader:", url, state["status"], state.get("findings", 0))
    return findings, cache
