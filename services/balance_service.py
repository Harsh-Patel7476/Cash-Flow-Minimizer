"""
Group Balance & Financial Calculation Service.
Aggregates all group expenses, multi-payer contributions, splits, and completed settlements
to compute exact member net balances and peer-to-peer debt graphs.
"""

from typing import Dict, List, Any, Tuple
from database.models import db, Group, GroupMember, Expense, ExpensePayer, ExpenseSplit, Settlement, from_cents, to_cents
from core.graph import TransactionGraph


class BalanceService:
    """Service for computing group financial balances and debt ledgers."""

    @staticmethod
    def get_group_balances(group_id: int) -> Dict[str, Any]:
        """
        Calculate total paid, total owed/benefited, and net balance for each member in a group.
        Also factors in all 'completed' settlements.
        """
        group = db.session.get(Group, group_id)
        if not group:
            raise ValueError(f"Group {group_id} not found.")

        members = GroupMember.query.filter_by(group_id=group_id).all()
        user_ids = [m.user_id for m in members]
        user_name_map = {m.user_id: m.user.name for m in members if m.user}

        paid_cents_map = {uid: 0 for uid in user_ids}
        owed_cents_map = {uid: 0 for uid in user_ids}

        # 1. Aggregate Expenses
        expenses = Expense.query.filter_by(group_id=group_id).all()
        for exp in expenses:
            # Payers
            for p in exp.payers:
                if p.user_id in paid_cents_map:
                    paid_cents_map[p.user_id] += p.amount_paid_cents
            # Splits
            for s in exp.splits:
                if s.user_id in owed_cents_map:
                    owed_cents_map[s.user_id] += s.owed_amount_cents

        # 2. Factor in COMPLETED settlements
        # If Payer settled Amount to Receiver:
        # Payer paid extra money out of pocket -> paid_cents_map increases
        # Receiver received money -> owed_cents_map or adjustment to balance
        completed_settlements = Settlement.query.filter_by(group_id=group_id, status="completed").all()
        for st in completed_settlements:
            if st.payer_id in paid_cents_map:
                paid_cents_map[st.payer_id] += st.amount_cents
            if st.receiver_id in owed_cents_map:
                owed_cents_map[st.receiver_id] += st.amount_cents

        # 3. Calculate Net Balances
        member_balances = []
        creditors = []
        debtors = []
        settled = []

        net_balances_cents = {}

        for uid in user_ids:
            paid = paid_cents_map[uid]
            owed = owed_cents_map[uid]
            net = paid - owed
            net_balances_cents[uid] = net

            name = user_name_map.get(uid, f"User {uid}")
            status = "creditor" if net > 0 else ("debtor" if net < 0 else "settled")

            info = {
                "user_id": uid,
                "name": name,
                "total_paid": from_cents(paid),
                "total_owed": from_cents(owed),
                "net_balance": from_cents(net),
                "net_balance_cents": net,
                "status": status
            }
            member_balances.append(info)

            if status == "creditor":
                creditors.append(info)
            elif status == "debtor":
                debtors.append(info)
            else:
                settled.append(info)

        # 4. Construct Transaction Graph for Original Debt Relationships
        graph = TransactionGraph()
        for uid in user_ids:
            graph.add_vertex(user_name_map.get(uid, f"User {uid}"))

        # For each expense, model pairwise debt:
        # If P paid for S: S owes P their split
        for exp in expenses:
            total_exp = exp.amount_cents
            if total_exp <= 0:
                continue

            for payer in exp.payers:
                p_name = user_name_map.get(payer.user_id, f"User {payer.user_id}")
                payer_share = payer.amount_paid_cents / total_exp

                for split in exp.splits:
                    if split.user_id != payer.user_id:
                        s_name = user_name_map.get(split.user_id, f"User {split.user_id}")
                        # Portion of split covered by this payer
                        debt_cents = int(round(split.owed_amount_cents * payer_share))
                        if debt_cents > 0:
                            # Payer paid for Beneficiary
                            graph.add_transaction(
                                tx_id=f"exp-{exp.id}-p{payer.user_id}-s{split.user_id}",
                                sender=p_name,
                                receiver=s_name,
                                amount=from_cents(debt_cents),
                                description=exp.title
                            )

        # Also add completed settlements as offset edges
        for idx, st in enumerate(completed_settlements):
            p_name = user_name_map.get(st.payer_id, f"User {st.payer_id}")
            r_name = user_name_map.get(st.receiver_id, f"User {st.receiver_id}")
            graph.add_transaction(
                tx_id=f"settle-comp-{st.id}-{idx}",
                sender=p_name,
                receiver=r_name,
                amount=from_cents(st.amount_cents),
                description="Completed Settlement Payment"
            )

        original_graph_data = graph.to_graph_data()

        # Money conservation verification
        total_net_cents = sum(net_balances_cents.values())

        return {
            "group_id": group_id,
            "group_name": group.name,
            "currency": group.currency_code,
            "member_balances": member_balances,
            "creditors": creditors,
            "debtors": debtors,
            "settled": settled,
            "net_balances_cents": net_balances_cents,
            "user_name_map": user_name_map,
            "total_expenses_cents": sum(e.amount_cents for e in expenses),
            "total_expenses": from_cents(sum(e.amount_cents for e in expenses)),
            "is_balanced": total_net_cents == 0,
            "original_graph_data": original_graph_data
        }

