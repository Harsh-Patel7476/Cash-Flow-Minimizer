"""
Algorithm Benchmark & Performance Analysis Suite.
Executes all 3 algorithms (Greedy Heap, Ordered Multiset, and Exact Bitmask DP)
on the exact same inputs and measures runtime, transaction count, and complexity.
"""

import time
from typing import Dict, List, Any
from .minimizer_greedy import GreedyCashFlowMinimizer
from .minimizer_multiset import OrderedMultisetMinimizer
from .minimizer_optimal import OptimalCashFlowMinimizer


class AlgorithmBenchmarkSuite:
    """Runs all 3 cash flow minimization algorithms and benchmarks their performance."""

    def __init__(self):
        self.greedy_solver = GreedyCashFlowMinimizer()
        self.multiset_solver = OrderedMultisetMinimizer()
        self.optimal_solver = OptimalCashFlowMinimizer()

    def run_benchmark(
        self,
        vertices: List[str],
        net_balances: Dict[str, int],
        original_transactions: List[Any]
    ) -> Dict[str, Any]:
        """
        Execute and compare all three algorithms.
        """
        results = []

        # 1. Greedy Max-Heap
        t0 = time.perf_counter_ns()
        res_greedy = self.greedy_solver.optimize(vertices, net_balances, original_transactions)
        t_greedy = round((time.perf_counter_ns() - t0) / 1000.0, 2)  # microseconds

        results.append({
            "id": "greedy_heap",
            "name": "Algorithm 1: Greedy Max-Heap",
            "data_structures": "Binary Max-Heaps (Priority Queues)",
            "transactions_count": res_greedy.optimized_transactions_count,
            "cash_flow_moved": res_greedy.total_optimized_cash_flow,
            "execution_time_us": t_greedy,
            "execution_time_ms": round(t_greedy / 1000.0, 3),
            "is_guaranteed_optimal": False,
            "optimality_label": "Heuristic (Upper Bound <= V - 1)",
            "time_complexity": "O(E + V log V)",
            "space_complexity": "O(V)",
            "settlement_plan": res_greedy.settlement_plan,
            "description": "Pairs the largest creditor and largest debtor iteratively using custom binary max-heaps."
        })

        # 2. Ordered Multiset
        t0 = time.perf_counter_ns()
        res_multiset = self.multiset_solver.optimize(vertices, net_balances, original_transactions)
        t_multiset = round((time.perf_counter_ns() - t0) / 1000.0, 2)

        results.append({
            "id": "ordered_multiset",
            "name": "Algorithm 2: Ordered Multiset",
            "data_structures": "Sorted Balance Multiset + Frequency Map",
            "transactions_count": res_multiset.optimized_transactions_count,
            "cash_flow_moved": res_multiset.total_optimized_cash_flow,
            "execution_time_us": t_multiset,
            "execution_time_ms": round(t_multiset / 1000.0, 3),
            "is_guaranteed_optimal": False,
            "optimality_label": "Heuristic with Symmetric Matching",
            "time_complexity": "O(E + V log V)",
            "space_complexity": "O(V)",
            "settlement_plan": res_multiset.settlement_plan,
            "description": "First eliminates symmetric pairs (|C| = |D|) in O(1), then sifts remaining balances in sorted multiset."
        })

        # 3. Exact Bitmask DP
        t0 = time.perf_counter_ns()
        res_optimal = self.optimal_solver.optimize(vertices, net_balances, original_transactions)
        t_optimal = round((time.perf_counter_ns() - t0) / 1000.0, 2)

        results.append({
            "id": "exact_dp",
            "name": "Algorithm 3: Exact Bitmask DP",
            "data_structures": "Bitmask Dynamic Programming Table",
            "transactions_count": res_optimal.optimized_transactions_count,
            "cash_flow_moved": res_optimal.total_optimized_cash_flow,
            "execution_time_us": t_optimal,
            "execution_time_ms": round(t_optimal / 1000.0, 3),
            "is_guaranteed_optimal": True,
            "optimality_label": "Globally Minimal (Provably Minimum)",
            "time_complexity": "O(V * 2^V)",
            "space_complexity": "O(2^V)",
            "settlement_plan": res_optimal.settlement_plan,
            "description": "Partitions participants into the maximum number of zero-sum subsets K to achieve the global theoretical minimum V - K."
        })

        # Comparative Insights
        tx_counts = [r["transactions_count"] for r in results]
        min_tx = min(tx_counts)
        greedy_tx = res_greedy.optimized_transactions_count
        diff_exists = greedy_tx > min_tx

        if diff_exists:
            insight = (
                f"Notice: The Greedy Heuristic generated {greedy_tx} transactions, while the Exact Bitmask DP "
                f"identified disjoint zero-sum subsets and achieved the global minimum of {min_tx} transactions "
                f"(saving 1 additional transaction)!"
            )
        else:
            insight = (
                f"Both the Greedy Heuristic and the Exact Bitmask DP achieved {min_tx} transactions. "
                "For this financial ledger, the greedy choice was globally optimal!"
            )

        return {
            "comparison": results,
            "minimum_transactions_possible": min_tx,
            "difference_detected": diff_exists,
            "insight": insight,
            "active_participants_count": len([v for v in vertices if net_balances.get(v, 0) != 0])
        }

