"""
Algorithm 2: Ordered Multiset Settlement Algorithm.
Maintains sorted balances with multiplicity tracking.
Features:
1. Phase 1 (Symmetric Matching): Detects exact matching pairs (|C| = |D|) to eliminate
   two non-zero balances in a single transaction.
2. Phase 2 (Ordered Multiset Sifting): Traverses sorted positive and negative balance
   multisets, dynamically updating multiplicities after each settlement.
"""

import time
import bisect
from typing import Dict, List, Tuple, Any
from .multiset import BalanceMultiset
from .models import MinimizerResult, SettlementTransaction, StepSnapshot, from_cents, to_cents


class OrderedMultisetMinimizer:
    """
    Settlement minimizer utilizing ordered balance multisets.
    Provides O(V log V) performance while prioritizing exact opposite balance pairs
    to accelerate debt elimination.
    """

    def __init__(self):
        self.multiset = BalanceMultiset()

    def optimize(
        self,
        vertices: List[str],
        net_balances: Dict[str, int],
        original_transactions: List[Any]
    ) -> MinimizerResult:
        start_time = time.perf_counter()
        self.multiset = BalanceMultiset()

        # Populate multiset
        for name in vertices:
            cents = net_balances.get(name, 0)
            if cents != 0:
                self.multiset.add(cents, name)

        settlements: List[SettlementTransaction] = []
        steps: List[StepSnapshot] = []
        step_counter = 0

        # Step 0: Baseline initialization snapshot
        step_counter += 1
        steps.append(StepSnapshot(
            step_number=step_counter,
            action_type="initialize_multiset",
            description=f"Initialized multiset with {len(self.multiset)} active balances.",
            current_settlements=[],
            active_balances={k: from_cents(net_balances.get(k, 0)) for k in vertices}
        ))

        # Phase 1: Settle exact opposite symmetric pairs (|Creditor| = |Debtor|)
        # This eliminates two non-zero balances in a single payment!
        exact_pairs = self.multiset.find_exact_opposite_pairs()
        simulated_balances = dict(net_balances)

        for pair in exact_pairs:
            creditor = pair["creditor"]
            debtor = pair["debtor"]
            amount_cents = pair["cents"]
            amount = pair["amount"]

            # Remove from multiset
            self.multiset.remove(amount_cents, creditor)
            self.multiset.remove(-amount_cents, debtor)

            simulated_balances[creditor] -= amount_cents
            simulated_balances[debtor] += amount_cents

            step_counter += 1
            tx = SettlementTransaction(
                sender=debtor,
                receiver=creditor,
                amount=amount,
                cents=amount_cents,
                step_number=len(settlements) + 1
            )
            settlements.append(tx)

            steps.append(StepSnapshot(
                step_number=step_counter,
                action_type="symmetric_match",
                description=(
                    f"Multiset Phase 1 (Exact Match): '{debtor}' owes -${amount:.2f} and "
                    f"'{creditor}' is owed +${amount:.2f}. Direct 1-to-1 settlement eliminates both balances."
                ),
                debtor=debtor,
                creditor=creditor,
                settled_amount=amount,
                debtor_remaining=0.0,
                creditor_remaining=0.0,
                current_settlements=[s.to_dict() for s in settlements],
                active_balances={k: from_cents(v) for k, v in simulated_balances.items()}
            ))

        # Phase 2: Ordered multiset traversal for remaining balances
        # Maintain sorted lists: positive_balances and negative_balances
        # List of tuples: (cents, name)
        pos_list = []
        neg_list = []

        for name, cents in simulated_balances.items():
            if cents > 0:
                pos_list.append((cents, name))
            elif cents < 0:
                neg_list.append((abs(cents), name))

        pos_list.sort()  # Ascending
        neg_list.sort()  # Ascending

        while pos_list and neg_list:
            # Extract largest from both sorted arrays
            credit_cents, creditor = pos_list.pop()
            debt_cents, debtor = neg_list.pop()

            settle_cents = min(credit_cents, debt_cents)
            settle_amount = from_cents(settle_cents)

            simulated_balances[creditor] -= settle_cents
            simulated_balances[debtor] += settle_cents

            step_counter += 1
            tx = SettlementTransaction(
                sender=debtor,
                receiver=creditor,
                amount=settle_amount,
                cents=settle_cents,
                step_number=len(settlements) + 1
            )
            settlements.append(tx)

            rem_credit = credit_cents - settle_cents
            rem_debt = debt_cents - settle_cents

            if rem_credit > 0:
                # Re-insert into sorted array maintaining order
                bisect.insort(pos_list, (rem_credit, creditor))
            if rem_debt > 0:
                bisect.insort(neg_list, (rem_debt, debtor))

            desc = f"Multiset Phase 2 (Ordered Balance): '{debtor}' pays '{creditor}' ${settle_amount:.2f}."
            if rem_credit == 0 and rem_debt == 0:
                desc += " Both participants are fully settled."
            elif rem_debt == 0:
                desc += f" '{debtor}' settled. '{creditor}' remaining: +${from_cents(rem_credit):.2f} re-inserted into multiset."
            else:
                desc += f" '{creditor}' settled. '{debtor}' remaining: -${from_cents(rem_debt):.2f} re-inserted into multiset."

            steps.append(StepSnapshot(
                step_number=step_counter,
                action_type="multiset_sift",
                description=desc,
                debtor=debtor,
                creditor=creditor,
                settled_amount=settle_amount,
                debtor_remaining=from_cents(rem_debt),
                creditor_remaining=from_cents(rem_credit),
                current_settlements=[s.to_dict() for s in settlements],
                active_balances={k: from_cents(v) for k, v in simulated_balances.items()}
            ))

        # Completion Snapshot
        step_counter += 1
        steps.append(StepSnapshot(
            step_number=step_counter,
            action_type="complete",
            description=f"All debts resolved in {len(settlements)} transactions via Ordered Multiset Optimization.",
            current_settlements=[s.to_dict() for s in settlements],
            active_balances={k: 0.0 for k in vertices}
        ))

        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 3)

        orig_count = len(original_transactions)
        opt_count = len(settlements)
        saved_count = max(0, orig_count - opt_count)
        reduction_pct = round((saved_count / orig_count * 100.0), 1) if orig_count > 0 else 0.0

        orig_cash = sum(tx.amount if hasattr(tx, 'amount') else tx.get('amount', 0) for tx in original_transactions)
        opt_cash = sum(s.amount for s in settlements)

        return MinimizerResult(
            algorithm_name="Ordered Multiset Settlement",
            original_transactions_count=orig_count,
            optimized_transactions_count=opt_count,
            transactions_saved=saved_count,
            reduction_percentage=reduction_pct,
            total_original_cash_flow=round(orig_cash, 2),
            total_optimized_cash_flow=round(opt_cash, 2),
            cash_flow_saved=round(orig_cash - opt_cash, 2),
            settlement_plan=[s.to_dict() for s in settlements],
            steps=[s.to_dict() for s in steps],
            participant_balances=[
                {"name": name, "net_balance": from_cents(net_balances.get(name, 0))}
                for name in sorted(vertices)
            ],
            is_globally_optimal=False,
            notes=f"Processed in {elapsed_ms}ms with O(1) symmetric pair detection."
        )

