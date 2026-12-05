import unittest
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
