import unittest
from ai_reader import validated_items
PARENT={"url":"https://example.com/a.pdf","title":"Bulletin","source":"Post","source_id":"test"}
class AIReaderTests(unittest.TestCase):
    def test_source_checks(self):
        pages=["New stamps will be issued on 12 December 2026 in Bern."]
        row={"page":1,"category":"New stamps","title":"New stamps in Bern","summary":"A new issue is announced.","evidence":"issued on 12 December 2026 in Bern.","event_date":"12 December 2026","location":"Bern","deadline":"30 December 2026"}
        items=validated_items(PARENT,pages,[row,row])
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]["event_date"],"12 December 2026")
        self.assertNotIn("deadline",items[0])
        self.assertEqual(items[0]["pdf_method"],"ai")
        self.assertEqual(items[0]["url"],PARENT["url"]+"#page=1")
        self.assertEqual(validated_items(PARENT,pages,[dict(row,page=2)]),[])
        self.assertEqual(validated_items(PARENT,pages,[dict(row,evidence="fabricated text that is not present")]),[])

    def test_external_key_does_not_activate_ai(self):
        import os
        from unittest.mock import patch
        from ai_reader import enabled
        with patch.dict(os.environ, {"GEMINI_API_KEY":"unused","WCM_LOCAL_AI":"0"}, clear=True):
            self.assertFalse(enabled())
        with patch.dict(os.environ, {"WCM_LOCAL_AI":"1"}, clear=True):
            self.assertTrue(enabled())
