"""
Expense Splitting Engine for Cash Flow Minimizer.
Computes and verifies exact cent allocations for Equal, Percentage, Exact, and Shares splitting,
with guaranteed penny conservation (sum of splits == total expense cents).
"""

from typing import List, Dict, Any, Tuple
from database.models import to_cents, from_cents


class ExpenseSplittingEngine:
    """
    Financial calculation engine for expense allocations.
    Operates strictly in integer cents to eliminate floating-point drift.
    """

    @staticmethod
    def calculate_equal_split(total_cents: int, user_ids: List[int]) -> List[Dict[str, Any]]:
        """
        Split total_cents equally among N users.
        Distributes any non-divisible remainder cents to ensure sum(splits) == total_cents.
        """
        n = len(user_ids)
        if n == 0:
            raise ValueError("At least one participant is required for an expense split.")
        if total_cents <= 0:
            raise ValueError("Expense amount must be strictly positive.")

        base_share = total_cents // n
        remainder = total_cents % n

        splits = []
        for i, uid in enumerate(user_ids):
            cents = base_share + (1 if i < remainder else 0)
            splits.append({
                "user_id": uid,
                "owed_amount_cents": cents,
                "owed_amount": from_cents(cents),
                "percentage": round((cents / total_cents) * 100.0, 2),
                "shares": 1.0
            })

        return splits

    @staticmethod
    def calculate_percentage_split(total_cents: int, user_percentages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Split total_cents based on percentages.
        user_percentages is a list of {'user_id': int, 'percentage': float}.
        Validates sum(percentage) == 100.0% and adjusts minor cent rounding differences.
        """
        if not user_percentages:
            raise ValueError("At least one participant percentage is required.")

        total_pct = sum(float(item.get("percentage", 0)) for item in user_percentages)
        if abs(total_pct - 100.0) > 0.01:
            raise ValueError(f"Percentages must sum to exactly 100.0%. Current total: {total_pct:.2f}%")

        splits = []
        accumulated_cents = 0

        for item in user_percentages:
            uid = item["user_id"]
            pct = float(item["percentage"])
            cents = int(round((total_cents * pct) / 100.0))
            splits.append({
                "user_id": uid,
                "owed_amount_cents": cents,
                "owed_amount": from_cents(cents),
                "percentage": pct,
                "shares": 0.0
            })
            accumulated_cents += cents

        # Adjust any rounding discrepancy to the largest share
        diff = total_cents - accumulated_cents
        if diff != 0 and splits:
            # Add difference to first participant
            splits[0]["owed_amount_cents"] += diff
            splits[0]["owed_amount"] = from_cents(splits[0]["owed_amount_cents"])

        return splits

    @staticmethod
    def calculate_exact_split(total_cents: int, user_amounts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Split total_cents using exact amounts.
        user_amounts is a list of {'user_id': int, 'amount': float or 'amount_cents': int}.
        Validates sum(amounts) == total_cents strictly.
        """
        if not user_amounts:
            raise ValueError("At least one participant exact amount is required.")

        splits = []
        accumulated_cents = 0

        for item in user_amounts:
            uid = item["user_id"]
            if "amount_cents" in item:
                cents = int(item["amount_cents"])
            else:
                cents = to_cents(float(item.get("amount", 0)))

            if cents < 0:
                raise ValueError(f"Exact amount for user {uid} cannot be negative.")

            splits.append({
                "user_id": uid,
                "owed_amount_cents": cents,
                "owed_amount": from_cents(cents),
                "percentage": round((cents / total_cents * 100.0), 2) if total_cents > 0 else 0.0,
                "shares": 0.0
            })
            accumulated_cents += cents

        if accumulated_cents != total_cents:
            raise ValueError(
                f"Sum of exact split amounts (${from_cents(accumulated_cents):.2f}) "
                f"does not match total expense amount (${from_cents(total_cents):.2f})."
            )

        return splits

    @staticmethod
    def calculate_shares_split(total_cents: int, user_shares: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Split total_cents proportionally by shares/weights.
        user_shares is a list of {'user_id': int, 'shares': float}.
        """
        if not user_shares:
            raise ValueError("At least one participant share is required.")

        total_shares = sum(float(item.get("shares", 0)) for item in user_shares)
        if total_shares <= 0:
            raise ValueError("Total shares must be strictly positive.")

        splits = []
        accumulated_cents = 0

        for item in user_shares:
            uid = item["user_id"]
            s = float(item["shares"])
            cents = int(round((total_cents * s) / total_shares))
            splits.append({
                "user_id": uid,
                "owed_amount_cents": cents,
                "owed_amount": from_cents(cents),
                "percentage": round((cents / total_cents * 100.0), 2) if total_cents > 0 else 0.0,
                "shares": s
            })
            accumulated_cents += cents

        # Adjust rounding difference
        diff = total_cents - accumulated_cents
        if diff != 0 and splits:
            splits[0]["owed_amount_cents"] += diff
            splits[0]["owed_amount"] = from_cents(splits[0]["owed_amount_cents"])

        return splits

    @staticmethod
    def validate_payers(total_cents: int, payers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Validate multi-payer payments.
        payers is a list of {'user_id': int, 'amount': float or 'amount_cents': int}.
        Ensures sum(paid) == total_cents strictly.
        """
        if not payers:
            raise ValueError("At least one payer is required.")

        valid_payers = []
        total_paid_cents = 0

        for p in payers:
            uid = p["user_id"]
            if "amount_paid_cents" in p:
                cents = int(p["amount_paid_cents"])
            elif "amount" in p:
                cents = to_cents(float(p["amount"]))
            else:
                cents = to_cents(float(p.get("amount_paid", 0)))

            if cents <= 0:
                continue

            valid_payers.append({
                "user_id": uid,
                "amount_paid_cents": cents,
                "amount_paid": from_cents(cents)
            })
            total_paid_cents += cents

        if total_paid_cents != total_cents:
            raise ValueError(
                f"Sum of amounts paid (${from_cents(total_paid_cents):.2f}) "
                f"does not match total expense amount (${from_cents(total_cents):.2f})."
            )

        return valid_payers

