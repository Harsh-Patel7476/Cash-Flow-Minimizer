"""
Multiset (Bag) Data Structure for Cash Flow Minimizer.
Tracks multiple balance values and their multiplicities, efficiently managing
repeated balance values and supporting exact-match lookups.
"""

from typing import Dict, List, Set, Any, Optional
from collections import defaultdict


class BalanceMultiset:
    """
    A Multiset (Bag) data structure that allows repeated balance values.
    Maintains a mapping from balance value (in integer cents) to a list/set
    of participants holding that exact balance.
    
    Provides:
    - O(1) average-time insertion and lookup
    - Multiplicity tracking for equal balances
    - Fast exact-match detection (debtor balance == -creditor balance)
    - Full distribution statistics
    """

    def __init__(self):
        # Maps balance_cents -> set of participant names
        self._counts: Dict[int, int] = defaultdict(int)
        self._items: Dict[int, List[str]] = defaultdict(list)
        self._total_size: int = 0

    def __len__(self) -> int:
        return self._total_size

    def is_empty(self) -> bool:
        return self._total_size == 0

    def add(self, cents: int, participant: str) -> None:
        """Add a participant with the given balance cents to the multiset."""
        self._counts[cents] += 1
        self._items[cents].append(participant)
        self._total_size += 1

    def remove(self, cents: int, participant: Optional[str] = None) -> Optional[str]:
        """
        Remove one occurrence of balance cents from the multiset.
        If participant is specified, remove that specific participant;
        otherwise remove the most recently added participant with that balance.
        """
        if self._counts.get(cents, 0) <= 0:
            return None

        if participant and participant in self._items[cents]:
            self._items[cents].remove(participant)
            removed = participant
        else:
            removed = self._items[cents].pop()

        self._counts[cents] -= 1
        if self._counts[cents] == 0:
            del self._counts[cents]
            del self._items[cents]

        self._total_size -= 1
        return removed

    def count(self, cents: int) -> int:
        """Return the multiplicity of a balance value in the multiset."""
        return self._counts.get(cents, 0)

    def contains(self, cents: int) -> bool:
        """Check if any participant has the specified balance."""
        return self.count(cents) > 0

    def get_participants(self, cents: int) -> List[str]:
        """Return list of participants who have this exact balance."""
        return list(self._items.get(cents, []))

    def distinct_balances(self) -> List[int]:
        """Return all distinct balance values present in the multiset."""
        return list(self._counts.keys())

    def find_exact_opposite_pairs(self) -> List[Dict[str, Any]]:
        """
        Scan multiset to find exact balance matches:
        A creditor who is owed +X and a debtor who owes -X.
        Settling these pairs immediately eliminates two non-zero balances
        in a single transaction.
        """
        pairs = []
        positive_keys = [k for k in self._counts.keys() if k > 0]
        
        # Temporary copy to avoid mutating during detection
        counts_copy = dict(self._counts)
        items_copy = {k: list(v) for k, v in self._items.items()}

        for pos in positive_keys:
            neg = -pos
            while counts_copy.get(pos, 0) > 0 and counts_copy.get(neg, 0) > 0:
                creditor = items_copy[pos].pop()
                debtor = items_copy[neg].pop()
                counts_copy[pos] -= 1
                counts_copy[neg] -= 1
                pairs.append({
                    "amount": round(pos / 100.0, 2),
                    "cents": pos,
                    "creditor": creditor,
                    "debtor": debtor
                })

        return pairs

    def to_distribution(self) -> List[Dict[str, Any]]:
        """
        Return the multiset balance distribution for UI dashboard and analytics.
        Shows balance, multiplicity, and participants.
        """
        distribution = []
        for cents in sorted(self._counts.keys()):
            distribution.append({
                "cents": cents,
                "amount": round(cents / 100.0, 2),
                "count": self._counts[cents],
                "participants": list(self._items[cents])
            })
        return distribution

