import unittest
from core.graph import TransactionGraph
from core.models import to_cents, from_cents

class TestTransactionGraph(unittest.TestCase):
    def setUp(self):
        self.graph = TransactionGraph()

    def test_add_vertex(self):
        self.assertTrue(self.graph.add_vertex("Alice"))
        self.assertFalse(self.graph.add_vertex("Alice"))  # Duplicate
        self.assertIn("Alice", self.graph.vertices)

    def test_empty_vertex_validation(self):
        with self.assertRaises(ValueError):
            self.graph.add_vertex("   ")

    def test_add_transaction_and_balances(self):
        # Alice paid $60 for Bob -> Alice +60, Bob -60
        self.graph.add_transaction("tx-1", "Alice", "Bob", 60.00)
        balances = self.graph.get_net_balances()
        self.assertEqual(balances["Alice"], 6000)
        self.assertEqual(balances["Bob"], -6000)
        # Sum of net balances must be 0
        self.assertEqual(sum(balances.values()), 0)

    def test_multiple_transactions_same_pair(self):
        # Alice paid $100 for Bob, then Bob paid $40 for Alice
        self.graph.add_transaction("tx-1", "Alice", "Bob", 100.0)
        self.graph.add_transaction("tx-2", "Bob", "Alice", 40.0)
        balances = self.graph.get_net_balances()
        self.assertEqual(balances["Alice"], 6000)
        self.assertEqual(balances["Bob"], -6000)

        direct = self.graph.get_simplified_direct_debts()
        self.assertEqual(len(direct), 1)
        self.assertEqual(direct[0]["from"], "Bob")
        self.assertEqual(direct[0]["to"], "Alice")
        self.assertEqual(direct[0]["amount"], 60.0)

    def test_remove_transaction(self):
        self.graph.add_transaction("tx-1", "Alice", "Bob", 50.0)
        self.graph.add_transaction("tx-2", "Bob", "Charlie", 30.0)
        self.assertTrue(self.graph.remove_transaction("tx-1"))
        self.assertFalse(self.graph.remove_transaction("tx-nonexistent"))
        self.assertEqual(len(self.graph.transactions), 1)
        balances = self.graph.get_net_balances()
        self.assertEqual(balances["Alice"], 0)
        self.assertEqual(balances["Bob"], 3000)
        self.assertEqual(balances["Charlie"], -3000)

    def test_remove_vertex(self):
        self.graph.add_transaction("tx-1", "Alice", "Bob", 50.0)
        self.graph.add_transaction("tx-2", "Bob", "Charlie", 30.0)
        self.assertTrue(self.graph.remove_vertex("Bob"))
        self.assertNotIn("Bob", self.graph.vertices)
        # All transactions involving Bob should be deleted
        self.assertEqual(len(self.graph.transactions), 0)

    def test_self_transaction_rejection(self):
        with self.assertRaises(ValueError):
            self.graph.add_transaction("tx-bad", "Alice", "Alice", 10.0)

    def test_negative_or_zero_amount_rejection(self):
        with self.assertRaises(ValueError):
            self.graph.add_transaction("tx-zero", "Alice", "Bob", 0.0)
        with self.assertRaises(ValueError):
            self.graph.add_transaction("tx-neg", "Alice", "Bob", -15.0)

if __name__ == '__main__':
    unittest.main()

