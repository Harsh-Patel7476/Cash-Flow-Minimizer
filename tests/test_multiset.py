import unittest
from core.multiset import BalanceMultiset

class TestBalanceMultiset(unittest.TestCase):
    def setUp(self):
        self.ms = BalanceMultiset()

    def test_add_and_count(self):
        self.ms.add(5000, "Alice")
        self.ms.add(5000, "Bob")
        self.ms.add(3000, "Charlie")
        self.assertEqual(len(self.ms), 3)
        self.assertEqual(self.ms.count(5000), 2)
        self.assertEqual(self.ms.count(3000), 1)
        self.assertEqual(self.ms.count(1000), 0)

    def test_remove(self):
        self.ms.add(5000, "Alice")
        self.ms.add(5000, "Bob")
        removed = self.ms.remove(5000, "Alice")
        self.assertEqual(removed, "Alice")
        self.assertEqual(self.ms.count(5000), 1)
        self.assertEqual(self.ms.get_participants(5000), ["Bob"])

    def test_exact_opposite_pairs(self):
        self.ms.add(5000, "Creditor1")
        self.ms.add(-5000, "Debtor1")
        self.ms.add(2000, "Creditor2")
        self.ms.add(-2000, "Debtor2")
        self.ms.add(7000, "Creditor3")

        pairs = self.ms.find_exact_opposite_pairs()
        self.assertEqual(len(pairs), 2)
        pair_cents = {p["cents"] for p in pairs}
        self.assertIn(5000, pair_cents)
        self.assertIn(2000, pair_cents)

    def test_distribution(self):
        self.ms.add(1000, "A")
        self.ms.add(1000, "B")
        self.ms.add(-2000, "C")
        dist = self.ms.to_distribution()
        self.assertEqual(len(dist), 2)
        self.assertEqual(dist[0]["cents"], -2000)
        self.assertEqual(dist[1]["cents"], 1000)
        self.assertEqual(dist[1]["count"], 2)

if __name__ == '__main__':
    unittest.main()

