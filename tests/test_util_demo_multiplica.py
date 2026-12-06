import unittest

from scripts.util_demo import multiplica


class MultiplicaTests(unittest.TestCase):
    def test_multiplica_positivos(self):
        self.assertEqual(multiplica(2, 3), 6)

    def test_multiplica_negativo(self):
        self.assertEqual(multiplica(-2, 4), -8)
