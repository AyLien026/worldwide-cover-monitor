#!/usr/bin/env python3
"""Weekly, read-only postage announcement discovery. No price changes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urldefrag, urlsplit
from urllib.request import Request, urlopen
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pdf_reader import extract_pages, MAX_BYTES

BASE = Path(__file__).parent
AGENT = "WorldwideCoversPostageWatcher/2.0 (+https://www.worldwidecovers.com/)"
PRICE = re.compile(r"preis|porto|tarif|entgelt|postage|prices?|rates?|timbre|affranchissement|franqueo|tarifa|pre[cç]o|tariff[ae]|francoboll|portotakst|postavgift|portoänder|verdskr[aá]|cenn[ií]k|cenik|邮资|郵便料金|우편요금", re.I)
CHANGE = re.compile(r"anpass|änder|erhöh|neu[e nrs]*|gültig|ab\s+\d|effective|chang|increas|revis|new\b|from\s+\d|nouve|nuev|hausse|augmentation|modific|vig[eo]r|ajust|aument|actualiz|nuov|aggiorn|ændr|ändr|ny[a e]?\b|från|fra\s+\d|zmian|改定|変更|调整|변경|tarife?\s+noi|noil[eo]r?\s+tarif|valabil|[îi]ncep[âa]nd|[îi]n\s+vigoare|major[aă]|scumpir", re.I)
MAIL = re.compile(r"brief|post|letter|mail|courrier|lettre|timbre|carta|correspond|document|stamp|franqueo|francoboll|brev|listovn|邮|郵便|우편|po[șşs]t|coresponden|scrisor|plicur", re.I)

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self.anchor = [], [], None
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"): self.skip += 1
        if tag in ("p","li","div","h1","h2","h3","tr"): self.parts.append("\n")
        if tag == "a": self.anchor = [dict(attrs).get("href",""), []]
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"): self.skip = max(0,self.skip-1)
        if tag == "a" and self.anchor:
            self.links.append((self.anchor[0], " ".join(self.anchor[1])))
            self.anchor = None
    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)
            if self.anchor: self.anchor[1].append(data)

def contains_year(text, year):
    # Dates in PDF filenames often use underscores, not word boundaries.
    return bool(re.search(r"(?<!\d)" + str(year) + r"(?!\d)", text))

def candidate(text, year):
    return bool(PRICE.search(text) and CHANGE.search(text) and MAIL.search(text)
                and (contains_year(text, year) or contains_year(text, year + 1)))

def fetch(url):
    request = Request(url, headers={"User-Agent": AGENT, "Accept-Language":"de,en,fr,it,es,pt,ro"})
    with urlopen(request, timeout=15) as response:
        body = response.read(MAX_BYTES + 1)
        kind = response.headers.get("Content-Type","").lower()
        final = response.geturl()
    if len(body) > MAX_BYTES: raise ValueError("size limit")
    if body.lstrip().startswith(b"%PDF-") or "application/pdf" in kind:
        pages, total = extract_pages(body)
        if not any(p.strip() for p in pages): raise ValueError("PDF without extractable text")
        return pages, [], final
    if "html" not in kind and "text" not in kind: raise ValueError("unsupported content")
    parser = Page()
    parser.feed(body.decode("utf-8", errors="replace"))
    return [" ".join(parser.parts)], parser.links, final

def normalize(s):
    return re.sub(r"\s+", " ", s).strip()

def scan(entry, year, hosts, follow=True):
    url, countries = entry
    findings, links = [], []
    try:
        pages, anchors, final = fetch(url)
        for i, page in enumerate(pages, 1):
            # Overlapping windows preserve nearby dates, headings and prices.
            plain = normalize(page)
            for pos in range(0, len(plain), 350):
                part = plain[pos:pos+700]
                if candidate(part, year):
                    findings.append({"url": final + ("#page="+str(i) if not anchors and len(pages)>1 else ""),
                                     "countries": sorted(countries), "excerpt": part[:500],
                                     "status":"needs_review"})
                    if len(findings)>=3: break
            if len(findings)>=3: break
        if follow:
            ranked_links = {}
            for href, label in anchors:
                dest = urldefrag(urljoin(final, href))[0]
                parsed = urlsplit(dest)
                if parsed.scheme not in ("http","https") or parsed.hostname not in hosts or dest==url: continue
                context = label + " " + dest
                if candidate(context, year) or (PRICE.search(context) and
                     (CHANGE.search(context) or ".pdf" in context.lower())):
                    # Prefer forthcoming tariff sheets over older links/navigation,
                    # keeping the existing per-source limit to bound network work.
                    rank = (contains_year(context, year + 1), candidate(context, year),
                            contains_year(context, year), ".pdf" in context.lower())
                    if dest not in ranked_links or rank > ranked_links[dest]:
                        ranked_links[dest] = rank
            links = [(dest, countries) for dest in
                     sorted(ranked_links, key=ranked_links.get, reverse=True)[:6]]
        return findings, links, None
    except Exception as exc:
        return [], [], {"url":url,"countries":sorted(countries),"error":type(exc).__name__+": "+str(exc)[:150]}

def run(entries, year, hosts, follow):
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lambda entry: scan(entry, year, hosts, follow), entries))

def main():
    data=json.loads((BASE/"rates.json").read_text(encoding="utf-8"))
    hubs=json.loads((BASE/"announcement_sources.json").read_text(encoding="utf-8"))
    sources={}
    def add(url,country):
        if url and url.startswith(("https://","http://")):
            sources.setdefault(urldefrag(url)[0],set()).add(country)
    for r in data["rates"]:
        for key in ("source_url","scheduled_source_url"):
            add(r.get(key),r["country"].split(" – ")[0])
    for h in hubs:
        add(h["url"],h["country"])
    hosts={urlsplit(url).hostname for url in sources}
    hosts.update(["media.post.ch","www.philatelie.li","philatelie.li","post.li",
                  "www.post.ch","site.post.ch","www.preisueberwacher.admin.ch",
                  "www.arcep.fr","www.bipt.be","data.bundesnetzagentur.de"])
    now=datetime.now(timezone.utc)
    first=run(list(sources.items()),now.year,hosts,True)
    children={}
    for _, links, _ in first:
        for url,countries in links:
            if url not in sources: children.setdefault(url,set()).update(countries)
    # Keep one-hop scanning bounded. Explicit hubs and rate pages are always scanned.
    selected=list(children.items())[:120]
    second=run(selected,now.year,hosts,False)
    found, errors=[],[]
    seen=set()
    for results, _, error in first+second:
        if error: errors.append(error)
        for f in results:
            key=(f["url"],f["excerpt"])
            if key not in seen:
                found.append(f); seen.add(key)
    scheduled={urldefrag(r["scheduled_source_url"])[0] for r in data["rates"] if r.get("scheduled_source_url")}
    for f in found:
        f["already_linked"]=urldefrag(f["url"])[0] in scheduled
    report={"checked_at":now.isoformat(timespec="seconds"),"seed_sources":len(sources),
            "linked_sources_checked":len(selected),"linked_sources_deferred":max(0,len(children)-len(selected)),
            "findings":found,"unavailable":errors,
            "disclaimer":"Keyword candidates only; not verified tariffs. No prices were changed."}
    (BASE/"announcement_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"{len(sources)} seed sources, {len(selected)} linked sources, {len(found)} candidates, {len(errors)} unavailable. No prices changed.")

if __name__=="__main__":
    main()
