from decimal import Decimal

from django.test import SimpleTestCase

from apps.core.arabic_numbers import amount_to_arabic_words as w
from apps.core.arabic_numbers import integer_to_words
from apps.core.templatetags.money import money, money_html


class ArabicWordsTests(SimpleTestCase):
    def test_small_numbers(self):
        self.assertEqual(w(1), "دينار جزائري واحد")
        self.assertEqual(w(2), "ديناران جزائريان")
        self.assertEqual(w(3), "ثلاثة دنانير جزائرية")
        self.assertEqual(w(10), "عشرة دنانير جزائرية")
        self.assertEqual(w(11), "أحد عشر ديناراً جزائرياً")
        self.assertEqual(w(21), "واحد وعشرون ديناراً جزائرياً")
        self.assertEqual(w(99), "تسعة وتسعون ديناراً جزائرياً")

    def test_hundreds_and_thousands(self):
        self.assertEqual(w(100), "مئة دينار جزائري")
        self.assertEqual(w(250), "مئتان وخمسون ديناراً جزائرياً")
        self.assertEqual(w(1000), "ألف دينار جزائري")
        self.assertEqual(w(1500), "ألف وخمسمئة دينار جزائري")
        self.assertEqual(w(2000), "ألفان دينار جزائري")
        self.assertEqual(w(3000), "ثلاثة آلاف دينار جزائري")
        self.assertEqual(w(11000), "أحد عشر ألف دينار جزائري")
        self.assertEqual(w(25000), "خمسة وعشرون ألف دينار جزائري")
        self.assertEqual(w(100000), "مئة ألف دينار جزائري")

    def test_millions(self):
        self.assertEqual(w(1_000_000), "مليون دينار جزائري")
        self.assertEqual(w(2_500_000), "مليونان وخمسمئة ألف دينار جزائري")
        self.assertEqual(w(1_234_567), "مليون ومئتان وأربعة وثلاثون ألف وخمسمئة وسبعة وستون ديناراً جزائرياً")

    def test_centimes(self):
        self.assertEqual(w(Decimal("1250.50")), "ألف ومئتان وخمسون ديناراً جزائرياً وخمسون سنتيماً")
        self.assertEqual(w(Decimal("0.50")), "خمسون سنتيماً")
        self.assertEqual(w(Decimal("5.01")), "خمسة دنانير جزائرية وسنتيم واحد")
        self.assertEqual(w(Decimal("5.05")), "خمسة دنانير جزائرية وخمسة سنتيمات")

    def test_rounding_to_two_places(self):
        self.assertEqual(w(Decimal("10.005")), w(Decimal("10.01")))

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            w(-1)

    def test_integer_words_zero(self):
        self.assertEqual(integer_to_words(0), "صفر")


class MoneyFilterTests(SimpleTestCase):
    def test_formatting(self):
        self.assertEqual(money(Decimal("1234567.5")), "1\u00a0234\u00a0567.50 د.ج")
        self.assertEqual(money(0), "0.00 د.ج")
        self.assertEqual(money(None), "—")
        self.assertEqual(money(Decimal("-1500")), "-1\u00a0500.00 د.ج")

    def test_money_html_isolates_digits_for_rtl(self):
        self.assertEqual(money_html(Decimal("50000")), '<span dir="ltr">50\u00a0000.00</span> د.ج')
        self.assertEqual(money_html(Decimal("1234567.5")), '<span dir="ltr">1\u00a0234\u00a0567.50</span> د.ج')
        self.assertEqual(money_html(None), "—")
