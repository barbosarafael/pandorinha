import unittest

from scripts.util_demo import divide_inteiro


class DivideInteiroTests(unittest.TestCase):
    def test_divide_inteiro(self):
        self.assertEqual(divide_inteiro(7, 2), 3)

    def test_divide_inteiro_por_zero(self):
        with self.assertRaises(ValueError):
            divide_inteiro(1, 0)
