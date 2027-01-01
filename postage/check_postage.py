#!/usr/bin/env python3
"""Conservative monthly source watcher: NEVER automatically changes postal prices.
Matching a price token is only a weak signal, not verification of tariff class.
"""
from __future__ import annotations
import argparse
import base64
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import re
from datetime import datetime, timezone
from decimal import Decimal
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urldefrag

if __package__:
    from .price_rules import RULES, DATED_RULES
else:
    from price_rules import RULES, DATED_RULES

MAX_BYTES = 16_000_000
FIELDS = ('standard', 'economy', 'priority')

DB = Path(__file__).with_name('rates.json')
USER_AGENT = 'Mozilla/5.0 (compatible; WorldwideCoversPostageWatcher/1.0; +https://www.worldwidecovers.com/)'

class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ('script','style','noscript'):
            self.skip += 1
        if tag in ('td','th','p','li','div'):
            self.parts.append(' ')
    def handle_endtag(self, tag):
        if tag in ('script','style','noscript'):
            self.skip = max(0,self.skip-1)
        self.parts.append(' ')
    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def get_text(url, page=None):
    if not url.startswith(('https://', 'http://')):
        raise ValueError('Invalid source URL')
    req = Request(url, headers={'User-Agent': USER_AGENT, 'Accept-Language': 'en,fr;q=.8,pt;q=.7'})
    with urlopen(req, timeout=18) as response:
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError('Source exceeds size limit')
        encoding = response.headers.get_content_charset() or 'utf-8'
        content_type = response.headers.get_content_type()
    return extract_text(body, page, encoding, content_type)


def extract_text(body, page=None, encoding='utf-8', content_type=''):
    # PostNord returns its PDF as a base64 string without a file extension.
    if body.startswith(b'JVBERi0'):
        body = base64.b64decode(body.strip(), validate=True)
    if body.lstrip().startswith(b'%PDF-'):
        # Poppler layout mode keeps adjacent tariff columns in their published order.
        result = subprocess.run(
            ['pdftotext', '-layout', '-f', str(page or 1), '-l', str(page or 4), '-', '-'],
            input=body, capture_output=True, timeout=12, check=True)
        text = result.stdout.decode('utf-8')
    else:
        if page or content_type == 'application/pdf':
            raise ValueError('Expected PDF data')
        parser = PlainText()
        parser.feed(body.decode(encoding, errors='replace'))
        text = ' '.join(parser.parts)
    text = ' '.join(text.split())
    if not text:
        raise ValueError('No readable text')
    return text


def scheduled(item, today):
    # Match the effective-date gate in postage/index.html.
    return bool(item.get('scheduled_from') and item['scheduled_from'] <= today
                and item.get('scheduled_status') != 'pending_approval'
                and any(item.get('scheduled_' + field) for field in FIELDS))


def target(item, today):
    active = scheduled(item, today)
    key = item['id']
    rule = RULES.get(key)
    if active:
        rule = DATED_RULES.get((key, item['scheduled_from']), rule)
    if not rule and not item.get('watch_token'):
        return None
    reviewed = item.get('status') == 'verified' or (
        active and item.get('scheduled_verified_at') and item.get('scheduled_status') == 'announced'
        and item.get('scheduled_source_url'))
    if not reviewed:
        return None
    url = item.get('source_url')
    if active and rule and not rule.live:
        url = item.get('scheduled_source_url') or url
    if not url:
        return None
    return (urldefrag(url).url, rule.page if rule else None), rule


def price_pattern(amount):
    # Database amounts use English grouping. Only accept whole price tokens.
    number = amount.split()[0].replace(',', '')
    if not re.fullmatch(r'\d+(?:\.\d{1,2})?', number):
        raise ValueError('Unsupported price format')
    whole, _, fraction = number.partition('.')
    pattern = re.sub(r'(?<=\d)(?=(?:\d{3})+$)', '[ .,]?', whole)
    decimal = fraction.rstrip('0')
    if decimal:
        pattern += '[.,]' + decimal + ('0?' if len(decimal) == 1 else '')
    else:
        pattern += r'(?:[.,]00)?'
    return r'(?<![\d.,])' + pattern + r'(?!\d|[.,]\d)'


def matches(item, rule, text, today):
    active = scheduled(item, today)
    if not rule:
        if active:
            # Never keep looking for last year's token once the rate switches.
            changes = [item['scheduled_' + k] for k in FIELDS if item.get('scheduled_' + k)]
            return all(re.search(price_pattern(v), text) for v in changes)
        return bool(re.search(r'(?<![\d.,])' + re.escape(item['watch_token']) + r'(?![\d.,])', text))

    pattern = rule.pattern
    for field in FIELDS:
        slot = '{' + field + '}'
        if slot in pattern:
            value = (active and item.get('scheduled_' + field)) or item.get(field)
            if not value:
                return False
            if rule.pence:
                value = str(int(Decimal(value.split()[0]) * 100))
            pattern = pattern.replace(slot, price_pattern(value))
    return bool(re.search(pattern, text, re.IGNORECASE))


def check_source(pair):
    (url, page), entries = pair
    try:
        text = get_text(url, page)
    except (HTTPException, OSError, ValueError, LookupError, subprocess.SubprocessError) as err:
        return [(item, 'unavailable', 'Source could not be read (' + type(err).__name__ +
                 '); review manually.') for item, _, _ in entries]
    results = []
    for item, rule, today in entries:
        found = matches(item, rule, text, today)
        state = 'seen' if found else 'review'
        detail = ('Listed number found on official page (not full tariff confirmation).' if found
                  else 'Expected price or tariff layout not found; manual review needed.')
        results.append((item, state, detail))
    return results


def scan(data, today):
    groups = defaultdict(list)
    for item in data['rates']:
        plan = target(item, today)
        if plan:
            source, rule = plan
            groups[source].append((item, rule, today))
    if not groups:
        raise RuntimeError('No configured checks')
    counts = Counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(check_source, groups.items()):
            for item, state, detail in batch:
                item['check'] = {'state': state, 'checked_at': today, 'detail': detail}
                counts[state] += 1
                print(item['country'] + ': ' + state)
    if not counts['seen'] and not counts['review']:
        raise RuntimeError('All sources unreadable; refusing to publish an empty scan')
    data['last_scan_at'] = today
    print(f"{sum(counts.values())}/{len(data['rates'])} entries; {len(groups)} sources; "
          f"{counts['seen']} seen, {counts['review']} review, {counts['unavailable']} unavailable. No prices changed.")
    return counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    data = json.loads(DB.read_text(encoding='utf-8'))
    scan(data, datetime.now(timezone.utc).date().isoformat())
    if not args.dry_run:
        DB.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
