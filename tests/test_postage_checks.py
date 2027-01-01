"""Offline regression tests for Worldwide Covers' monthly price checks."""
import base64
import copy
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from postage import check_postage as watcher
from postage.price_rules import RULES, DATED_RULES


def entry(key, amount, **more):
    item = dict(id=key, country=key, status='verified', standard=amount,
                source_url='https://post.example/prices', watch_token=None)
    item.update(more)
    return item


class MonthlyChecks(unittest.TestCase):
    def result(self, item, text, day='2027-01-01'):
        _, rule = watcher.target(item, day)
        return watcher.matches(item, rule, text, day)

    def test_changeover_and_wrong_product(self):
        item = entry('germany', '1.25 EUR', watch_token='1,25', scheduled_from='2027-01-01',
                     scheduled_standard='1.45 EUR', scheduled_source_url='https://post.example/news')
        self.assertTrue(self.result(item, 'Standard 1,25 €', '2026-12-31'))
        self.assertFalse(self.result(item, 'Postkarte 1,45 € Standard 1,25 €'))
        self.assertTrue(self.result(item, 'Standard 1,45 €'))
        self.assertEqual(watcher.target(item, '2027-01-01')[0][0], item['source_url'])
        item['scheduled_status'] = 'pending_approval'
        self.assertTrue(self.result(item, 'Standard 1,25 €'))

    def test_two_fields_and_zone_position(self):
        item = entry('bulgaria-eu', None, status='unverified', scheduled_verified_at='2026-12-30',
                     scheduled_status='announced', scheduled_from='2027-01-01',
                     scheduled_source_url='https://post.example/new',
                     scheduled_economy='1.35 EUR', scheduled_priority='1.90 EUR')
        self.assertIsNone(watcher.target(item, '2026-12-31'))
        row = 'документи до 20 1,10 евро 1,35 евро 1,65 евро 1,55 евро 1,90 евро 2,20 евро'
        self.assertTrue(self.result(item, row))
        self.assertFalse(self.result(item, row.replace('1,90', '1,95') + ' 1,90 евро'))
        self.assertFalse(self.result(item, row.replace('1,35', '1,36')))

    def test_scheduled_document_and_page(self):
        item = entry('japan', '140 JPY', scheduled_from='2027-02-01',
                     scheduled_standard='190 JPY', scheduled_source_url='https://post.example/new.pdf#page=1')
        self.assertTrue(self.result(item, 'Letters (Standard-sized mail) Up to 25g 140yen'))
        self.assertEqual(watcher.target(item, '2027-02-01')[0], ('https://post.example/new.pdf', 1))
        self.assertTrue(self.result(item, '25gまで 120円 160円 120円 160円 140円 190円', '2027-02-01'))
        self.assertFalse(self.result(item, '25gまで 120円 160円 120円 160円 140円 200円 190円', '2027-02-01'))

    def test_pence_and_partial_matches(self):
        item = entry('tristan-da-cunha', '0.75 GBP')
        self.assertTrue(self.result(item, 'Airmail Letters: over 10g up to 20g 75p'))
        self.assertFalse(self.result(item, 'Airmail Letters: over 10g up to 20g 175p'))
        self.assertFalse(self.result(entry('belgium','3.36 EUR'), 'zendingen naar Europa: € 3,365 per stuk'))

    def test_legacy_and_pending(self):
        legacy = entry('old', '2.30 EUR', watch_token='2,30')
        self.assertTrue(self.result(legacy, 'EUR 2,30'))
        self.assertFalse(self.result(legacy, 'EUR 12,30'))
        self.assertIsNone(watcher.target(entry('draft', None), '2027-01-01'))
        self.assertIsNone(watcher.target(entry('germany','1.45 EUR',status='unverified'), '2027-01-01'))

    def test_poppler_page_and_unreadable_pdf(self):
        raw = b'%PDF-1.6 test'
        with patch.object(watcher.subprocess, 'run') as run:
            run.return_value.stdout = b'20 g     2,45\n'
            self.assertEqual(watcher.extract_text(base64.b64encode(raw), 2), '20 g 2,45')
            self.assertEqual(run.call_args.args[0][2:6], ['-f','2','-l','2'])
            self.assertEqual(run.call_args.kwargs['input'], raw)
            run.return_value.stdout = b'\x0c'
            with self.assertRaises(ValueError):
                watcher.extract_text(raw)
        with self.assertRaises(ValueError):
            watcher.extract_text(b'<html>Access denied</html>', 2)

    def test_shared_download_failures_and_no_price_edits(self):
        items = [entry('poland-europe', '10.00 PLN'), entry('poland-oceania', '13.00 PLN'),
                 entry('germany', '1.45 EUR', source_url='https://post.example/error'),
                 entry('draft', None)]
        before = copy.deepcopy(items)
        def download(url, page):
            if url.endswith('error'):
                raise TimeoutError()
            return '9. do 50 g 10,00 11,00 12,00 14,00'
        with patch.object(watcher,'get_text',side_effect=download) as get, redirect_stdout(io.StringIO()):
            counts = watcher.scan({'rates':items},'2027-01-01')
        self.assertEqual(get.call_count,2)
        self.assertEqual(dict(counts),dict(seen=1, review=1, unavailable=1))
        for item in items:
            item.pop('check',None)
        self.assertEqual(items,before)

    def test_repository_configuration(self):
        items = json.loads(watcher.DB.read_text(encoding='utf-8'))['rates']
        self.assertTrue(set(RULES).issubset({r['id'] for r in items}))
        for rule in [*RULES.values(), *DATED_RULES.values()]:
            self.assertRegex(rule.pattern, r'\{(standard|economy|priority)\}')
            sample = entry('synthetic', '1.00 EUR', priority='1.00 EUR', economy='1.00 EUR')
            self.assertFalse(watcher.matches(sample,rule,'','2027-01-01'))

    def test_kosovo_ground_and_air_mail(self):
        item = entry('kosovo', '1.30 EUR', priority='1.80 EUR')
        label = 'SHTETET E EVROPËS Njësia Çmimi € (me TVSH) Deri 50 gr copë '
        self.assertTrue(self.result(item, label + '1.30 € Grupi II ' + label + '1.80 €'))
        self.assertFalse(self.result(item, label + '1.30 € Grupi II ' + label + '2.30 €'))

    def test_denmark_does_not_count_domestic_amount(self):
        item = entry('denmark', '46 DKK', scheduled_standard='48 DKK', scheduled_from='2027-01-01')
        self.assertFalse(self.result(item, 'Indland 250g 48,00 Udland alm. 100g 46,00'))
        self.assertTrue(self.result(item, 'Udland alm. 100g 48,00'))

    def test_unavailable_run_does_not_replace_scan_date(self):
        data = dict(last_scan_at='2026-12-01',rates=[entry('germany','1.45 EUR')])
        with patch.object(watcher,'get_text',side_effect=TimeoutError), redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError):
                watcher.scan(data,'2027-01-01')
        self.assertEqual(data['last_scan_at'],'2026-12-01')
