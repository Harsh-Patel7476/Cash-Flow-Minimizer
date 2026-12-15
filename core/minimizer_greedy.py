"""
Greedy Cash Flow Minimizer using Max-Heaps and Priority Queues.
Matches the maximum debtor with the maximum creditor at each iteration,
reducing at least one participant's balance to zero per step.
Records step-by-step traces for interactive visualization.
"""

from typing import Dict, List, Tuple, Any
from .heap import MaxHeap
from .multiset import BalanceMultiset
from .models import (
    StepSnapshot, 
    MinimizerResult, 
    SettlementTransaction, 
    ParticipantBalance,
    from_cents, 
    to_cents
)


class GreedyCashFlowMinimizer:
    """
    Greedy Cash Flow Minimizer.
    
    Algorithm:
    1. Calculate net balance for each participant.
    2. Filter out participants whose net balance is 0.
    3. Separate remaining participants into:
       - Creditors (net balance > 0)
       - Debtors (net balance < 0)
    4. Insert creditors into a MaxHeap ordered by credit amount.
    5. Insert debtors into a MaxHeap ordered by absolute debt amount.
    6. While both heaps are non-empty:
       a. Extract max creditor (C_amt, C_name).
       b. Extract max debtor (D_amt, D_name).
       c. Settle min(C_amt, D_amt).
       d. Record settlement: D_name pays C_name min(C_amt, D_amt).
       e. Update remaining amounts.
       f. Re-insert any participant with remaining balance > 0 back into heap.
    7. All balances are guaranteed to be zero at completion.
    
    Guarantees:
    - Terminate in at most V - 1 transactions.
    - Zero net money created or destroyed.
    - Time Complexity: O(V log V + E)
    - Space Complexity: O(V)
    """

    def __init__(self):
        self.creditors_heap = MaxHeap()
        self.debtors_heap = MaxHeap()
        self.balance_multiset = BalanceMultiset()

    def optimize(
        self, 
        vertices: List[str], 
        net_balances: Dict[str, int], 
        original_transactions: List[Any]
    ) -> MinimizerResult:
        """
        Run the Greedy Cash Flow Minimization algorithm.
        
        Args:
            vertices: List of all participant names.
            net_balances: Dict mapping participant name to net balance in integer cents.
            original_transactions: Original list of Transaction objects.
            
        Returns:
            MinimizerResult with settlements, step traces, and metrics.
        """
        self.creditors_heap = MaxHeap()
        self.debtors_heap = MaxHeap()
        self.balance_multiset = BalanceMultiset()

        # Step 0: Populate multiset and initial heaps
        active_balances = dict(net_balances)
        for name in vertices:
            cents = net_balances.get(name, 0)
            self.balance_multiset.add(cents, name)
            if cents > 0:
                self.creditors_heap.push(cents, name)
            elif cents < 0:
                self.debtors_heap.push(abs(cents), name)

        settlements: List[SettlementTransaction] = []
        steps: List[StepSnapshot] = []
        step_counter = 0

        # Initial baseline snapshot
        step_counter += 1
        steps.append(StepSnapshot(
            step_number=step_counter,
            action_type="initialize",
            description=f"Initialized heaps: {len(self.creditors_heap)} creditors and {len(self.debtors_heap)} debtors identified.",
            creditors_heap=self.creditors_heap.to_list(),
            debtors_heap=self.debtors_heap.to_list(),
            current_settlements=[],
            active_balances={k: from_cents(v) for k, v in active_balances.items()}
        ))

        # Main Greedy Loop
        while not self.creditors_heap.is_empty() and not self.debtors_heap.is_empty():
            # 1. Extract largest creditor and largest debtor
            credit_cents, creditor_name = self.creditors_heap.pop()
            debt_cents, debtor_name = self.debtors_heap.pop()

            # 2. Amount to settle is min(credit, debt)
            settle_cents = min(credit_cents, debt_cents)
            settle_amount = from_cents(settle_cents)

            # 3. Create settlement transaction
            tx = SettlementTransaction(
                sender=debtor_name,
                receiver=creditor_name,
                amount=settle_amount,
                cents=settle_cents,
                step_number=len(settlements) + 1
            )
            settlements.append(tx)

            # 4. Update balances
            credit_rem = credit_cents - settle_cents
            debt_rem = debt_cents - settle_cents

            active_balances[creditor_name] -= settle_cents
            active_balances[debtor_name] += settle_cents

            # 5. Determine reinsertion
            reinsert_creditor = credit_rem > 0
            reinsert_debtor = debt_rem > 0

            if reinsert_creditor:
                self.creditors_heap.push(credit_rem, creditor_name)
            if reinsert_debtor:
                self.debtors_heap.push(debt_rem, debtor_name)

            # Build narrative explanation
            step_counter += 1
            desc_parts = [
                f"Selected Max Creditor '{creditor_name}' (+{from_cents(credit_cents)}) ",
                f"and Max Debtor '{debtor_name}' (-{from_cents(debt_cents)}). ",
                f"Settled {settle_amount}. "
            ]
            if not reinsert_creditor and not reinsert_debtor:
                desc_parts.append(f"Both '{creditor_name}' and '{debtor_name}' are now fully settled.")
            elif not reinsert_debtor:
                desc_parts.append(f"'{debtor_name}' is fully settled. '{creditor_name}' still has +{from_cents(credit_rem)} remaining and was re-inserted into Creditors Heap.")
            else:
                desc_parts.append(f"'{creditor_name}' is fully settled. '{debtor_name}' still owes -{from_cents(debt_rem)} remaining and was re-inserted into Debtors Heap.")

            steps.append(StepSnapshot(
                step_number=step_counter,
                action_type="settle",
                description="".join(desc_parts),
                debtor=debtor_name,
                creditor=creditor_name,
                settled_amount=settle_amount,
                debtor_remaining=from_cents(debt_rem),
                creditor_remaining=from_cents(credit_rem),
                creditors_heap=self.creditors_heap.to_list(),
                debtors_heap=self.debtors_heap.to_list(),
                current_settlements=[s.to_dict() for s in settlements],
                active_balances={k: from_cents(v) for k, v in active_balances.items()}
            ))

        # Final Completion Snapshot
        step_counter += 1
        steps.append(StepSnapshot(
            step_number=step_counter,
            action_type="complete",
            description=f"All debts successfully settled in {len(settlements)} transactions! All participant balances are zero.",
            creditors_heap=[],
            debtors_heap=[],
            current_settlements=[s.to_dict() for s in settlements],
            active_balances={k: 0.0 for k in vertices}
        ))

        # Calculate metrics
        orig_count = len(original_transactions)
        opt_count = len(settlements)
        saved_count = max(0, orig_count - opt_count)
        reduction_pct = round((saved_count / orig_count * 100.0), 1) if orig_count > 0 else 0.0

        orig_cash = sum(tx.amount if hasattr(tx, "amount") else float(tx.get("amount", 0)) for tx in original_transactions)
        opt_cash = sum(s.amount for s in settlements)
        saved_cash = round(orig_cash - opt_cash, 2)

        participant_balances = []
        for name in sorted(vertices):
            c = net_balances.get(name, 0)
            status = "creditor" if c > 0 else ("debtor" if c < 0 else "settled")
            participant_balances.append({
                "name": name,
                "net_balance": from_cents(c),
                "status": status
            })

        return MinimizerResult(
            algorithm_name="Greedy Priority-Queue Minimizer",
            original_transactions_count=orig_count,
            optimized_transactions_count=opt_count,
            transactions_saved=saved_count,
            reduction_percentage=reduction_pct,
            total_original_cash_flow=round(orig_cash, 2),
            total_optimized_cash_flow=round(opt_cash, 2),
            cash_flow_saved=saved_cash,
            settlement_plan=[s.to_dict() for s in settlements],
            steps=[s.to_dict() for s in steps],
            participant_balances=participant_balances,
            is_globally_optimal=False,
            notes="Greedy pairing guarantees <= V-1 transactions in O(V log V) time."
        )

