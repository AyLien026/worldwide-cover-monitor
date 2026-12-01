import unittest
from io import BytesIO
from unittest.mock import patch
from pdf_reader import findings_from_pages, extract_pages, scan_documents

PARENT = {"url":"https://example.com/bulletin.pdf","title":"Test Bulletin","source":"Test Post","source_id":"test"}

class PDFReaderTests(unittest.TestCase):
    def test_categories_and_page_links(self):
        items = findings_from_pages(PARENT, [
            "Special postmark 03 December 2026\nSpecial postmark 03 December 2026",
            "New stamps\nIssue date: 12.12.2026",
            "Sonderpostamt 18.12.2026",
            "General postal news 15.12.2026",
            "Special postmark without a date",
        ])
        self.assertEqual(len(items), 3)
        self.assertEqual([x["category"] for x in items], ["Sonderstempel","New stamps","Poststellen"])
        self.assertEqual(items[1]["url"], PARENT["url"]+"#page=2")
        self.assertEqual(items[1]["published"], "")
        self.assertEqual(items[1]["pdf_dates"], ["12.12.2026"])
        self.assertEqual(items[1]["review_status"], "ungeprüft")

    def test_deadline_and_stable_id(self):
        page = ["Special postmark — submission deadline 14.12.2026"]
        first = findings_from_pages(PARENT,page,"2026-12-01T10:00:00+00:00")[0]
        second = findings_from_pages(PARENT,page,"2026-12-02T10:00:00+00:00")[0]
        self.assertEqual(first["id"],second["id"])
        self.assertEqual(first["pdf_date_label"],"Possible submission deadline")

    def test_read_real_pdf_text_layer(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
        writer = PdfWriter()
        page = writer.add_blank_page(width=400,height=400)
        font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):writer._add_object(font)})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 30 350 Td (New stamps 12.12.2026) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
        out = BytesIO()
        writer.write(out)
        pages,total = extract_pages(out.getvalue())
        self.assertEqual(total,1)
        self.assertEqual(findings_from_pages(PARENT,pages)[0]["category"],"New stamps")

    @patch("pdf_reader.extract_pages", return_value=(["New stamps 12.12.2026"],1))
    @patch("pdf_reader.download_pdf", return_value=b"%PDF-test")
    def test_cache(self, download, extract):
        hits,cache = scan_documents([PARENT],{},"test")
        self.assertEqual(len(hits),1)
        hits,cache = scan_documents([PARENT],cache,"test")
        self.assertEqual(hits,[])
        self.assertEqual(download.call_count,1)
