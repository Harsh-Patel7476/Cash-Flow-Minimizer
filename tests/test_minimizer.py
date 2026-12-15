import unittest
from core.graph import TransactionGraph
from core.minimizer_greedy import GreedyCashFlowMinimizer
from core.minimizer_optimal import OptimalCashFlowMinimizer
from core.models import to_cents, from_cents


class TestCashFlowMinimizer(unittest.TestCase):
    def setUp(self):
        self.greedy = GreedyCashFlowMinimizer()
        self.optimal = OptimalCashFlowMinimizer()

    def _verify_settlement_validity(self, vertices, net_balances, settlements):
        """
        Verify that after applying all settlements:
        1. All final net balances are exactly 0.
        2. Total money settled equals sum of positive net balances.
        3. No negative transactions.
        """
        simulated = dict(net_balances)
        total_settled_cents = 0

        for s in settlements:
            self.assertGreater(s["amount"], 0)
            cents = to_cents(s["amount"])
            total_settled_cents += cents

            # Debtor pays creditor
            simulated[s["sender"]] += cents  # paying money reduces debt
            simulated[s["receiver"]] -= cents  # receiving money reduces credit

        # Check all balances are 0
        for name in vertices:
            self.assertEqual(
                simulated.get(name, 0), 0,
                f"Participant {name} has remaining balance {simulated.get(name)} cents!"
            )

        # Money conservation: total settled must match sum of all positive credits
        expected_cash = sum(b for b in net_balances.values() if b > 0)
        self.assertEqual(total_settled_cents, expected_cash)

    def test_scenario_1_three_participants_simple(self):
        """
        Alice paid $100 for Bob.
        Bob paid $50 for Charlie.
        Original: 2 transactions ($150 total).
        Net balances:
        Alice: +100
        Bob: -100 + 50 = -50
        Charlie: -50
        Optimized: Charlie pays Alice 50, Bob pays Alice 50 (2 transactions).
        """
        g = TransactionGraph()
        g.add_transaction("t1", "Alice", "Bob", 100.0)
        g.add_transaction("t2", "Bob", "Charlie", 50.0)

        balances = g.get_net_balances()
        res_greedy = self.greedy.optimize(list(g.vertices), balances, g.transactions)

        self._verify_settlement_validity(list(g.vertices), balances, res_greedy.settlement_plan)
        self.assertLessEqual(len(res_greedy.settlement_plan), 2)

    def test_scenario_2_circular_debts(self):
        """
        Circular debt: Alice paid $30 for Bob, Bob paid $30 for Charlie, Charlie paid $30 for Alice.
        All net balances are 0!
        Optimized transactions should be 0!
        """
        g = TransactionGraph()
        g.add_transaction("t1", "Alice", "Bob", 30.0)
        g.add_transaction("t2", "Bob", "Charlie", 30.0)
        g.add_transaction("t3", "Charlie", "Alice", 30.0)

        balances = g.get_net_balances()
        for b in balances.values():
            self.assertEqual(b, 0)

        res_greedy = self.greedy.optimize(list(g.vertices), balances, g.transactions)
        self.assertEqual(len(res_greedy.settlement_plan), 0)
        self.assertEqual(res_greedy.optimized_transactions_count, 0)
        self.assertEqual(res_greedy.transactions_saved, 3)

        res_opt = self.optimal.optimize(list(g.vertices), balances, g.transactions)
        self.assertEqual(len(res_opt.settlement_plan), 0)

    def test_scenario_3_equal_balances(self):
        """
        3 debtors each owe $20, 1 creditor is owed $60.
        Optimized: 3 transactions.
        """
        g = TransactionGraph()
        g.add_transaction("t1", "Creditor", "Debtor1", 20.0)
        g.add_transaction("t2", "Creditor", "Debtor2", 20.0)
        g.add_transaction("t3", "Creditor", "Debtor3", 20.0)

        balances = g.get_net_balances()
        res = self.greedy.optimize(list(g.vertices), balances, g.transactions)
        self._verify_settlement_validity(list(g.vertices), balances, res.settlement_plan)
        self.assertEqual(len(res.settlement_plan), 3)

    def test_scenario_4_decimal_cents_precision(self):
        """
        Test non-trivial decimal values that could cause floating point drift.
        Alice paid $33.33 for Bob.
        Charlie paid $66.67 for Bob.
        Bob owes $100.00.
        """
        g = TransactionGraph()
        g.add_transaction("t1", "Alice", "Bob", 33.33)
        g.add_transaction("t2", "Charlie", "Bob", 66.67)

        balances = g.get_net_balances()
        self.assertEqual(sum(balances.values()), 0)
        self.assertEqual(balances["Alice"], 3333)
        self.assertEqual(balances["Charlie"], 6667)
        self.assertEqual(balances["Bob"], -10000)

        res = self.greedy.optimize(list(g.vertices), balances, g.transactions)
        self._verify_settlement_validity(list(g.vertices), balances, res.settlement_plan)
        self.assertEqual(len(res.settlement_plan), 2)

    def test_scenario_5_complex_seven_participants(self):
        """
        7 participants with a dense web of 12 transactions.
        Verify convergence, conservation, and reduction.
        """
        g = TransactionGraph()
        txs = [
            ("A", "B", 120.0),
            ("B", "C", 85.0),
            ("C", "D", 45.0),
            ("D", "E", 110.0),
            ("E", "F", 75.0),
            ("F", "G", 60.0),
            ("G", "A", 95.0),
            ("A", "C", 30.0),
            ("B", "D", 40.0),
            ("C", "E", 50.0),
            ("D", "F", 25.0),
            ("E", "G", 35.0)
        ]
        for idx, (u, v, amt) in enumerate(txs):
            g.add_transaction(f"tx-{idx}", u, v, amt)

        balances = g.get_net_balances()
        self.assertEqual(sum(balances.values()), 0)

        res_greedy = self.greedy.optimize(list(g.vertices), balances, g.transactions)
        self._verify_settlement_validity(list(g.vertices), balances, res_greedy.settlement_plan)
        
        # Original: 12 transactions. Max possible in optimized is V-1 = 6.
        self.assertLessEqual(len(res_greedy.settlement_plan), 6)
        self.assertGreater(res_greedy.transactions_saved, 0)

        res_opt = self.optimal.optimize(list(g.vertices), balances, g.transactions)
        self._verify_settlement_validity(list(g.vertices), balances, res_opt.settlement_plan)
        self.assertLessEqual(len(res_opt.settlement_plan), len(res_greedy.settlement_plan))

    def test_scenario_6_greedy_vs_optimal_difference(self):
        """
        Test the case [2, 3, 4, -4, -5] where Greedy produces 4 transactions,
        while Bitmask DP finds the optimal partition into 2 zero-sum subsets
        {4, -4} and {2, 3, -5}, producing exactly 3 transactions!
        """
        vertices = ["P1", "P2", "P3", "P4", "P5"]
        # In cents:
        # P1: +200, P2: +300, P3: +400, P4: -400, P5: -500
        net_balances = {
            "P1": 200,
            "P2": 300,
            "P3": 400,
            "P4": -400,
            "P5": -500
        }
        self.assertEqual(sum(net_balances.values()), 0)

        # Create dummy original transactions that lead to these net balances
        g = TransactionGraph()
        g.add_transaction("t1", "P1", "P5", 2.0)
        g.add_transaction("t2", "P2", "P5", 3.0)
        g.add_transaction("t3", "P3", "P4", 4.0)

        res_greedy = self.greedy.optimize(vertices, net_balances, g.transactions)
        self._verify_settlement_validity(vertices, net_balances, res_greedy.settlement_plan)

        res_optimal = self.optimal.optimize(vertices, net_balances, g.transactions)
        self._verify_settlement_validity(vertices, net_balances, res_optimal.settlement_plan)

        # Greedy uses 4 transactions
        self.assertEqual(len(res_greedy.settlement_plan), 4)
        # Optimal uses exactly 3 transactions!
        self.assertEqual(len(res_optimal.settlement_plan), 3)
        self.assertLess(len(res_optimal.settlement_plan), len(res_greedy.settlement_plan))

    def test_scenario_7_zero_net_balance_participant(self):
        """
        A participant involved in transactions whose net balance is exactly 0.
        They should require 0 settlement transactions.
        """
        g = TransactionGraph()
        # Alice paid $50 for Bob, Bob paid $50 for Charlie
        # Bob's net balance is 0.
        g.add_transaction("t1", "Alice", "Bob", 50.0)
        g.add_transaction("t2", "Bob", "Charlie", 50.0)

        balances = g.get_net_balances()
        self.assertEqual(balances["Bob"], 0)

        res = self.greedy.optimize(list(g.vertices), balances, g.transactions)
        self._verify_settlement_validity(list(g.vertices), balances, res.settlement_plan)
        # Only Charlie pays Alice 50. Bob is not involved in any settlement!
        self.assertEqual(len(res.settlement_plan), 1)
        self.assertEqual(res.settlement_plan[0]["sender"], "Charlie")
        self.assertEqual(res.settlement_plan[0]["receiver"], "Alice")
        self.assertEqual(res.settlement_plan[0]["amount"], 50.0)


if __name__ == '__main__':
    unittest.main()

