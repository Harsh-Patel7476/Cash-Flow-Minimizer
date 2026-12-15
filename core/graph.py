"""
Graph Data Structure for Cash Flow Minimizer.
Represents participants as vertices and financial transactions as directed edges.
"""

from typing import Dict, List, Set, Tuple, Optional, Any
from .models import Transaction, ParticipantBalance, to_cents, from_cents


class TransactionGraph:
    """
    A directed graph where:
    - Vertices (Nodes): Participants in the group.
    - Edges: Financial transactions between participants.
      Edge (payer -> beneficiary, amount) means 'payer paid amount on behalf of beneficiary',
      or 'beneficiary owes payer'.
    """

    def __init__(self):
        self.vertices: Set[str] = set()
        self.transactions: List[Transaction] = []
        # Adjacency structures for fast traversal
        # outgoing[u]: list of (v, cents, tx_id)
        self.outgoing: Dict[str, List[Tuple[str, int, str]]] = {}
        # incoming[v]: list of (u, cents, tx_id)
        self.incoming: Dict[str, List[Tuple[str, int, str]]] = {}

    def add_vertex(self, name: str) -> bool:
        """Add a participant to the graph. Returns True if newly added."""
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Participant name cannot be empty.")
        if clean_name in self.vertices:
            return False
        
        self.vertices.add(clean_name)
        if clean_name not in self.outgoing:
            self.outgoing[clean_name] = []
        if clean_name not in self.incoming:
            self.incoming[clean_name] = []
        return True

    def remove_vertex(self, name: str) -> bool:
        """Remove a participant and all associated transactions."""
        clean_name = name.strip()
        if clean_name not in self.vertices:
            return False

        # Remove from vertices set
        self.vertices.remove(clean_name)

        # Remove transactions involving this vertex
        self.transactions = [
            tx for tx in self.transactions 
            if tx.sender != clean_name and tx.receiver != clean_name
        ]

        # Rebuild adjacency
        self._rebuild_adjacency()
        return True

    def add_transaction(self, tx_id: str, sender: str, receiver: str, amount: float, description: str = "") -> Transaction:
        """
        Record a transaction:
        sender (payer) paid amount for receiver (beneficiary).
        Payer gets +amount credit (they are owed this amount).
        Beneficiary gets -amount debt (they owe this amount).
        """
        sender = sender.strip()
        receiver = receiver.strip()

        if not sender or not receiver:
            raise ValueError("Sender and Receiver must be non-empty.")
        if sender == receiver:
            raise ValueError("Self-transactions (payer same as receiver) are not allowed.")
        if amount <= 0:
            raise ValueError("Transaction amount must be strictly greater than 0.")

        # Ensure both participants exist
        self.add_vertex(sender)
        self.add_vertex(receiver)

        cents = to_cents(amount)
        tx = Transaction(
            id=tx_id,
            sender=sender,
            receiver=receiver,
            amount=from_cents(cents),
            description=description.strip(),
            cents=cents
        )

        self.transactions.append(tx)
        self.outgoing[sender].append((receiver, cents, tx.id))
        self.incoming[receiver].append((sender, cents, tx.id))
        return tx

    def remove_transaction(self, tx_id: str) -> bool:
        """Remove a transaction by ID."""
        initial_count = len(self.transactions)
        self.transactions = [tx for tx in self.transactions if tx.id != tx_id]
        if len(self.transactions) < initial_count:
            self._rebuild_adjacency()
            return True
        return False

    def clear(self):
        """Reset the entire graph."""
        self.vertices.clear()
        self.transactions.clear()
        self.outgoing.clear()
        self.incoming.clear()

    def _rebuild_adjacency(self):
        """Reconstruct outgoing and incoming adjacency lists from transactions."""
        self.outgoing = {v: [] for v in self.vertices}
        self.incoming = {v: [] for v in self.vertices}
        for tx in self.transactions:
            if tx.sender in self.outgoing and tx.receiver in self.incoming:
                self.outgoing[tx.sender].append((tx.receiver, tx.cents, tx.id))
                self.incoming[tx.receiver].append((tx.sender, tx.cents, tx.id))

    def get_net_balances(self) -> Dict[str, int]:
        """
        Calculate net balance in integer cents for each participant.
        Net Balance = Total Amount Paid (Credit) - Total Amount Benefited/Received (Debt).
        - Net > 0: Creditor (should receive money)
        - Net < 0: Debtor (owes money)
        - Net = 0: Settled
        
        Conservation law: Sum of all net balances in a closed group must be 0.
        """
        balances = {v: 0 for v in self.vertices}
        for tx in self.transactions:
            balances[tx.sender] += tx.cents
            balances[tx.receiver] -= tx.cents
        return balances

    def get_participant_balances(self) -> List[ParticipantBalance]:
        """Return rich balance information for all participants."""
        paid_map = {v: 0 for v in self.vertices}
        benefited_map = {v: 0 for v in self.vertices}

        for tx in self.transactions:
            paid_map[tx.sender] += tx.cents
            benefited_map[tx.receiver] += tx.cents

        result = []
        for v in sorted(self.vertices):
            paid = paid_map[v]
            benefited = benefited_map[v]
            net_cents = paid - benefited
            
            if net_cents > 0:
                status = "creditor"
            elif net_cents < 0:
                status = "debtor"
            else:
                status = "settled"

            result.append(ParticipantBalance(
                name=v,
                total_paid=from_cents(paid),
                total_received=from_cents(benefited),
                net_balance=from_cents(net_cents),
                status=status
            ))
        return result

    def get_simplified_direct_debts(self) -> List[Dict[str, Any]]:
        """
        Condense multiple transactions between the same pair of people
        into a single net direct edge.
        For example:
        If Alice paid Bob $100 and Bob paid Alice $40, net debt is Bob owes Alice $60.
        """
        pair_balance: Dict[Tuple[str, str], int] = {}
        for tx in self.transactions:
            u, v = tx.sender, tx.receiver
            pair_balance[(u, v)] = pair_balance.get((u, v), 0) + tx.cents

        # Cancel opposite pairs
        visited_pairs = set()
        simplified = []

        for (u, v), amount_uv in list(pair_balance.items()):
            canonical = tuple(sorted([u, v]))
            if canonical in visited_pairs:
                continue
            visited_pairs.add(canonical)

            amount_vu = pair_balance.get((v, u), 0)
            net_diff = amount_uv - amount_vu

            if net_diff > 0:
                # u is net creditor over v: v owes u net_diff
                simplified.append({
                    "from": v,  # debtor
                    "to": u,    # creditor
                    "amount": from_cents(net_diff),
                    "cents": net_diff
                })
            elif net_diff < 0:
                # v is net creditor over u: u owes v -net_diff
                simplified.append({
                    "from": u,  # debtor
                    "to": v,    # creditor
                    "amount": from_cents(-net_diff),
                    "cents": -net_diff
                })

        return simplified

    def to_graph_data(self) -> Dict[str, Any]:
        """
        Export graph in nodes & links format for front-end rendering
        (SVG/Canvas interactive visualizer).
        """
        balances = self.get_net_balances()
        nodes = []
        for name in sorted(self.vertices):
            cents = balances.get(name, 0)
            if cents > 0:
                group = "creditor"
            elif cents < 0:
                group = "debtor"
            else:
                group = "settled"
            nodes.append({
                "id": name,
                "label": name,
                "net_balance": from_cents(cents),
                "cents": cents,
                "group": group
            })

        # Aggregated direct links for visual clarity
        direct_debts = self.get_simplified_direct_debts()
        links = []
        for idx, debt in enumerate(direct_debts):
            links.append({
                "id": f"link-{idx}",
                "source": debt["from"],
                "target": debt["to"],
                "amount": debt["amount"],
                "cents": debt["cents"]
            })

        return {
            "nodes": nodes,
            "links": links,
            "total_nodes": len(nodes),
            "total_links": len(links)
        }

