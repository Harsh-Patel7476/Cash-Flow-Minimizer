"""
Data models and typed structures for the Cash Flow Minimizer.
Includes cent-precision arithmetic to prevent floating-point inaccuracies.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional

def to_cents(amount: float) -> int:
    """Convert a dollar/currency amount float to integer cents."""
    return int(round(float(amount) * 100))

def from_cents(cents: int) -> float:
    """Convert integer cents back to dollar/currency float."""
    return round(cents / 100.0, 2)


@dataclass
class Transaction:
    """A financial transaction from sender to receiver."""
    id: str
    sender: str
    receiver: str
    amount: float  # Currency value
    description: str = ""
    cents: int = 0

    def __post_init__(self):
        if not self.cents:
            self.cents = to_cents(self.amount)
        self.amount = from_cents(self.cents)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "sender": self.sender,
            "receiver": self.receiver,
            "amount": self.amount,
            "description": self.description
        }


@dataclass
class ParticipantBalance:
    """Net balance information for a single participant."""
    name: str
    total_paid: float
    total_received: float
    net_balance: float
    status: str  # 'creditor', 'debtor', 'settled'

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SettlementTransaction:
    """A single optimized settlement payment."""
    sender: str  # Debtor who pays
    receiver: str  # Creditor who receives
    amount: float
    cents: int
    step_number: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sender": self.sender,
            "receiver": self.receiver,
            "amount": self.amount,
            "step_number": self.step_number
        }


@dataclass
class HeapNodeView:
    """Snapshot of a node in a heap for visual tree rendering."""
    name: str
    amount: float
    cents: int
    index: int


@dataclass
class StepSnapshot:
    """
    Detailed trace snapshot for a single step in the algorithm playback.
    Enables interactive visual animation of the heaps, matched pairs,
    and the evolving settlement graph.
    """
    step_number: int
    action_type: str  # 'select_max', 'settle', 'reinsert', 'complete'
    description: str
    debtor: Optional[str] = None
    creditor: Optional[str] = None
    settled_amount: float = 0.0
    debtor_remaining: float = 0.0
    creditor_remaining: float = 0.0
    creditors_heap: List[Dict[str, Any]] = field(default_factory=list)
    debtors_heap: List[Dict[str, Any]] = field(default_factory=list)
    current_settlements: List[Dict[str, Any]] = field(default_factory=list)
    active_balances: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MinimizerResult:
    """Complete result returned by the Cash Flow Minimizer algorithms."""
    algorithm_name: str
    original_transactions_count: int
    optimized_transactions_count: int
    transactions_saved: int
    reduction_percentage: float
    total_original_cash_flow: float
    total_optimized_cash_flow: float
    cash_flow_saved: float
    settlement_plan: List[Dict[str, Any]]
    steps: List[Dict[str, Any]]
    participant_balances: List[Dict[str, Any]]
    is_globally_optimal: bool = False
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

