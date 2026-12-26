from unittest import TestCase

from checkout import delivery


class Delivery(TestCase):
    def test_empty(self):
        self.assertEqual(delivery(0), 8)

    def test_small(self):
        self.assertEqual(delivery(65), 8)

    def test_below(self):
        self.assertEqual(delivery(119), 8)

    def test_threshold(self):
        self.assertEqual(delivery(120), 0)

    def test_large(self):
        self.assertEqual(delivery(150), 0)
