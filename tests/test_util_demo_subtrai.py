import unittest

from scripts.util_demo import subtrai


class SubtraiTests(unittest.TestCase):
    def test_subtrai_positivos(self):
        self.assertEqual(subtrai(5, 3), 2)

    def test_subtrai_resultado_negativo(self):
        self.assertEqual(subtrai(0, 4), -4)
