"""
Exact Optimal Cash Flow Minimizer using Bitmask Dynamic Programming.
Finds the maximum number of disjoint zero-sum subsets (K) to achieve the
globally minimum number of transactions (V - K).
"""

import time
from typing import Dict, List, Set, Tuple, Any, Optional
from .models import MinimizerResult, SettlementTransaction, from_cents, to_cents
from .minimizer_greedy import GreedyCashFlowMinimizer


class OptimalCashFlowMinimizer:
    """
    Exact Cash Flow Minimizer using Bitmask DP.
    
    Mathematical Formulation:
    Any valid settlement can be decomposed into disjoint independent groups
    whose net balances sum to 0. A zero-sum group of size S can be settled in
    S - 1 transactions.
    
    If an active group of M people can be partitioned into K disjoint zero-sum
    subsets, the total number of transactions is:
        Total Transactions = sum(S_i - 1) = M - K
        
    Therefore, minimizing transactions is equivalent to MAXIMIZING K
    (the number of disjoint zero-sum subsets).
    
    For M <= 16, this can be solved in O(M * 2^M) time via Bitmask DP.
    """

    MAX_EXACT_PARTICIPANTS = 16

    def optimize(
        self,
        vertices: List[str],
        net_balances: Dict[str, int],
        original_transactions: List[Any]
    ) -> MinimizerResult:
        """
        Compute the globally optimal settlement plan using Bitmask DP.
        """
        start_time = time.perf_counter()

        # Filter out participants with 0 net balance
        active_people = [name for name in sorted(vertices) if net_balances.get(name, 0) != 0]
        M = len(active_people)

        # Base case: Everyone is already settled
        if M == 0:
            return MinimizerResult(
                algorithm_name="Exact Bitmask DP Minimizer",
                original_transactions_count=len(original_transactions),
                optimized_transactions_count=0,
                transactions_saved=len(original_transactions),
                reduction_percentage=100.0 if original_transactions else 0.0,
                total_original_cash_flow=round(sum(tx.amount if hasattr(tx, "amount") else float(tx.get("amount", 0)) for tx in original_transactions), 2),
                total_optimized_cash_flow=0.0,
                cash_flow_saved=round(sum(tx.amount if hasattr(tx, "amount") else float(tx.get("amount", 0)) for tx in original_transactions), 2),
                settlement_plan=[],
                steps=[],
                participant_balances=[],
                is_globally_optimal=True,
                notes="All participants already have zero net balance."
            )

        # Check group size limit for exact DP
        if M > self.MAX_EXACT_PARTICIPANTS:
            # Fallback to greedy if group size is too large for 2^M
            greedy = GreedyCashFlowMinimizer()
            res = greedy.optimize(vertices, net_balances, original_transactions)
            res.notes = f"Group size ({M}) exceeds exact DP threshold ({self.MAX_EXACT_PARTICIPANTS}). Used Greedy heuristic."
            return res

        balances = [net_balances[name] for name in active_people]
        total_masks = 1 << M

        # Step 1: Precompute sum for all bitmasks
        sum_mask = [0] * total_masks
        for i in range(M):
            sum_mask[1 << i] = balances[i]
        for mask in range(1, total_masks):
            low_bit = mask & -mask
            sum_mask[mask] = sum_mask[mask ^ low_bit] + sum_mask[low_bit]

        # Step 2: DP to find maximum zero-sum disjoint subsets
        # dp[mask] = max number of disjoint zero-sum subsets contained in mask
        dp = [0] * total_masks
        parent_choice = [-1] * total_masks

        for mask in range(1, total_masks):
            best = 0
            best_bit = -1
            for i in range(M):
                if (mask >> i) & 1:
                    prev_val = dp[mask ^ (1 << i)]
                    if prev_val > best:
                        best = prev_val
                        best_bit = i

            if sum_mask[mask] == 0:
                best += 1

            dp[mask] = best
            parent_choice[mask] = best_bit

        max_k = dp[total_masks - 1]
        min_transactions_needed = M - max_k

        # Step 3: Decompose the full set of participants into the K zero-sum components
        components = self._decompose_into_components(total_masks - 1, dp, sum_mask, active_people)

        # Step 4: Settle each component independently
        all_settlements: List[SettlementTransaction] = []
        steps: List[Dict[str, Any]] = []
        step_counter = 0

        for comp_idx, comp_people in enumerate(components):
            comp_balances = {name: net_balances[name] for name in comp_people}
            greedy_solver = GreedyCashFlowMinimizer()
            comp_res = greedy_solver.optimize(comp_people, comp_balances, [])

            for s in comp_res.settlement_plan:
                step_counter += 1
                tx = SettlementTransaction(
                    sender=s["sender"],
                    receiver=s["receiver"],
                    amount=s["amount"],
                    cents=to_cents(s["amount"]),
                    step_number=step_counter
                )
                all_settlements.append(tx)

                steps.append({
                    "step_number": step_counter,
                    "action_type": "settle_optimal_component",
                    "description": f"Component {comp_idx + 1}/{len(components)}: '{s['sender']}' pays '{s['receiver']}' {s['amount']}.",
                    "component_id": comp_idx + 1,
                    "component_members": comp_people,
                    "debtor": s["sender"],
                    "creditor": s["receiver"],
                    "settled_amount": s["amount"],
                    "current_settlements": [t.to_dict() for t in all_settlements]
                })

        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

        orig_count = len(original_transactions)
        opt_count = len(all_settlements)
        saved_count = max(0, orig_count - opt_count)
        reduction_pct = round((saved_count / orig_count * 100.0), 1) if orig_count > 0 else 0.0

        orig_cash = sum(tx.amount if hasattr(tx, "amount") else float(tx.get("amount", 0)) for tx in original_transactions)
        opt_cash = sum(s.amount for s in all_settlements)

        return MinimizerResult(
            algorithm_name="Exact Optimal Bitmask DP",
            original_transactions_count=orig_count,
            optimized_transactions_count=opt_count,
            transactions_saved=saved_count,
            reduction_percentage=reduction_pct,
            total_original_cash_flow=round(orig_cash, 2),
            total_optimized_cash_flow=round(opt_cash, 2),
            cash_flow_saved=round(orig_cash - opt_cash, 2),
            settlement_plan=[s.to_dict() for s in all_settlements],
            steps=steps,
            participant_balances=[
                {"name": name, "net_balance": from_cents(net_balances.get(name, 0))}
                for name in sorted(vertices)
            ],
            is_globally_optimal=True,
            notes=(
                f"Globally minimal: partitioned into {len(components)} independent zero-sum subset(s). "
                f"Exact theoretical minimum = {len(all_settlements)} transactions (computed in {elapsed_ms}ms)."
            )
        )

    def _decompose_into_components(
        self,
        full_mask: int,
        dp: List[int],
        sum_mask: List[int],
        active_people: List[str]
    ) -> List[List[str]]:
        """
        Recursively extract zero-sum submasks that achieve the maximal K partition.
        """
        M = len(active_people)
        components = []

        remaining_mask = full_mask

        while remaining_mask > 0:
            # Find a submask of remaining_mask that has sum 0 and dp == 1
            # (or smallest irreducible submask)
            found_sub = None
            sub = remaining_mask
            # Iterate through submasks
            while sub > 0:
                if sum_mask[sub] == 0:
                    # Check if remaining_mask ^ sub has optimal DP value
                    rest = remaining_mask ^ sub
                    if dp[sub] + dp[rest] == dp[remaining_mask]:
                        # Prefer smaller irreducible component
                        if dp[sub] == 1:
                            found_sub = sub
                            break
                        elif found_sub is None:
                            found_sub = sub
                sub = (sub - 1) & remaining_mask

            if found_sub is None:
                found_sub = remaining_mask

            # Extract people in this component
            comp_members = [
                active_people[i] for i in range(M) if (found_sub >> i) & 1
            ]
            components.append(comp_members)
            remaining_mask ^= found_sub

        return components

