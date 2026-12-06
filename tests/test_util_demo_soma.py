import unittest

from scripts.util_demo import soma


class SomaTests(unittest.TestCase):
    def test_soma_positivos(self):
        self.assertEqual(soma(2, 3), 5)

    def test_soma_opostos(self):
        self.assertEqual(soma(-1, 1), 0)
