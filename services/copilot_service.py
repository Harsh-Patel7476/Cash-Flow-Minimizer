"""
Intelligent Financial & DSA Copilot Service.
Analyzes live group balances, expenses, category analytics, and multi-algorithm
benchmarks to answer user questions accurately in plain language.
Optionally uses GEMINI_API_KEY if set in environment variables, while providing
a complete deterministic local reasoning engine with zero external dependencies.
"""

import json
import os
import urllib.request
import urllib.error
from typing import Dict, List, Any, Optional

from database.models import Group, Expense, Settlement, User, db, from_cents
from services.balance_service import BalanceService
from core.benchmark import AlgorithmBenchmarkSuite

CURRENCY_SYMBOLS = {
    "USD": "$",
    "INR": "₹",
    "EUR": "€",
    "GBP": "£",
    "CAD": "C$",
    "AUD": "A$",
    "JPY": "¥",
}


class FinancialCopilotService:
    """Context-aware AI Copilot for Cash Flow Minimizer."""

    @staticmethod
    def _sym(code: str) -> str:
        return CURRENCY_SYMBOLS.get((code or "USD").upper(), f"{code} ")

    @staticmethod
    def build_group_context(group_id: int, current_user_id: Optional[int] = None) -> Dict[str, Any]:
        """Gather live financial state, settlements, expenses, and algorithm benchmarks."""
        group = db.session.get(Group, group_id)
        if not group:
            raise ValueError(f"Group {group_id} not found.")

        balance_data = BalanceService.get_group_balances(group_id)
        expenses = Expense.query.filter_by(group_id=group_id).order_by(Expense.date.desc()).all()
        completed_settlements = Settlement.query.filter_by(group_id=group_id, status="completed").all()

        member_map = balance_data["user_name_map"]
        vertices = [member_map[uid] for uid in sorted(member_map.keys())]
        name_to_cents = {member_map[uid]: balance_data["net_balances_cents"][uid] for uid in member_map}
        orig_txs = balance_data["original_graph_data"].get("links", [])

        suite = AlgorithmBenchmarkSuite()
        benchmark = suite.run_benchmark(vertices, name_to_cents, orig_txs)

        # Pick optimal plan (Exact Bitmask DP) as primary recommendation
        optimal_algo = next((a for a in benchmark["comparison"] if a["id"] == "exact_dp"), benchmark["comparison"][0])
        recommended_plan = optimal_algo.get("settlement_plan", [])

        # Category totals
        cat_totals: Dict[str, int] = {}
        for e in expenses:
            cat_totals[e.category] = cat_totals.get(e.category, 0) + e.amount_cents
        categories_sorted = [
            {"category": k, "amount": from_cents(v)}
            for k, v in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)
        ]

        # Active user profile
        active_user = db.session.get(User, current_user_id) if current_user_id else None
        active_balance = None
        if active_user:
            active_balance = next(
                (m for m in balance_data["member_balances"] if m["user_id"] == active_user.id),
                None
            )

        return {
            "group": group.to_dict(),
            "sym": FinancialCopilotService._sym(group.currency_code),
            "balance_data": balance_data,
            "expenses_count": len(expenses),
            "recent_expenses": [e.to_dict() for e in expenses[:5]],
            "completed_settlements_count": len(completed_settlements),
            "categories": categories_sorted,
            "benchmark": benchmark,
            "recommended_plan": recommended_plan,
            "active_user": active_user.to_dict() if active_user else None,
            "active_balance": active_balance,
        }

    @staticmethod
    def answer_question(group_id: int, question: str, current_user_id: Optional[int] = None) -> Dict[str, Any]:
        """Generate an accurate, actionable response backed by live group data."""
        ctx = FinancialCopilotService.build_group_context(group_id, current_user_id)
        q = (question or "").strip()
        ql = q.lower()
        sym = ctx["sym"]
        group = ctx["group"]
        bal_data = ctx["balance_data"]
        plan = ctx["recommended_plan"]
        active_user = ctx["active_user"]
        active_bal = ctx["active_balance"]
        benchmark = ctx["benchmark"]

        # Optional LLM enhancement when GEMINI_API_KEY is configured
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if api_key:
            llm_reply = FinancialCopilotService._try_gemini_reply(api_key, q, ctx)
            if llm_reply:
                return {
                    "reply": llm_reply,
                    "actions": FinancialCopilotService._infer_actions(ql),
                    "source": "gemini+live_ledger"
                }

        # Deterministic Context-Aware Reasoning Engine
        actions: List[Dict[str, str]] = []

        # 1. Personal action / "What am I supposed to do?" / "Who do I owe?"
        if any(kw in ql for kw in ["supposed to do", "what should i do", "my balance", "do i owe", "who do i", "pay", "owe", "next step", "what do i"]):
            if not active_user or not active_bal:
                reply = (
                    f"You're currently viewing **{group['name']}** ({group['members_count']} members, "
                    f"total spend {sym}{bal_data['total_expenses']:.2f}). "
                    "Select your name under **Viewing As** in the sidebar to get personalized payment instructions, "
                    "or add a new expense using **+ Add Expense**."
                )
                actions = [{"label": "Go to Settlements", "tab": "tab-settlements"}]
            else:
                uname = active_bal["name"]
                net = active_bal["net_balance"]
                my_pays = [s for s in plan if s["sender"] == uname]
                my_receives = [s for s in plan if s["receiver"] == uname]

                if net == 0:
                    reply = (
                        f"Hi **{uname}**, you're completely squared up in **{group['name']}**! "
                        f"You paid {sym}{active_bal['total_paid']:.2f} and your share is {sym}{active_bal['total_owed']:.2f}, "
                        f"so your net balance is **{sym}0.00**. You don't owe anyone anything right now."
                    )
                    actions = [{"label": "Add New Expense", "action": "add_expense"}]
                elif net < 0:
                    pay_lines = "\n".join(
                        f"- Pay **{s['receiver']}** **{sym}{s['amount']:.2f}**"
                        for s in my_pays
                    )
                    reply = (
                        f"Hi **{uname}**, in **{group['name']}** you paid {sym}{active_bal['total_paid']:.2f} "
                        f"against your share of {sym}{active_bal['total_owed']:.2f}, so you owe **{sym}{abs(net):.2f}** overall.\n\n"
                        f"**What you should do to settle up (minimized plan):**\n{pay_lines}\n\n"
                        f"Once you transfer the money, open **Settlements** and click **Mark Paid** so balances update."
                    )
                    actions = [
                        {"label": "Open Settlements", "tab": "tab-settlements"},
                        {"label": "View Debt Graph", "tab": "tab-visualizer"}
                    ]
                else:
                    rec_lines = "\n".join(
                        f"- Receive **{sym}{s['amount']:.2f}** from **{s['sender']}**"
                        for s in my_receives
                    )
                    reply = (
                        f"Hi **{uname}**, in **{group['name']}** you paid {sym}{active_bal['total_paid']:.2f} "
                        f"while your share is {sym}{active_bal['total_owed']:.2f}, so you are owed **+{sym}{net:.2f}**.\n\n"
                        f"**Who is supposed to pay you:**\n{rec_lines}\n\n"
                        f"When they pay you, record it under **Settlements** to update the ledger."
                    )
                    actions = [
                        {"label": "Open Settlements", "tab": "tab-settlements"},
                        {"label": "Copy Report", "action": "export_report"}
                    ]
            return {"reply": reply, "actions": actions, "source": "copilot_engine"}

        # 2. Algorithm / DSA / Benchmark Questions
        if any(kw in ql for kw in ["algorithm", "dsa", "heap", "multiset", "dp", "bitmask", "greedy", "optimal", "benchmark", "complexity", "how does it minimize"]):
            comp = benchmark["comparison"]
            lines = "\n".join(
                f"- **{a['name']}**: **{a['transactions_count']}** txs in {a['execution_time_us']} µs (`{a['time_complexity']}`)"
                for a in comp
            )
            orig_cnt = len(bal_data["original_graph_data"].get("links", []))
            reply = (
                f"Here is how the 3 DSA algorithms perform right now on **{group['name']}** "
                f"(reducing from **{orig_cnt}** raw peer-to-peer debt edges):\n\n{lines}\n\n"
                f"**Insight:** {benchmark['insight']}\n\n"
                f"You can watch the Max-Heaps extract the largest creditor and debtor step-by-step in **Algorithm Studio**."
            )
            actions = [
                {"label": "Open Algorithm Studio", "tab": "tab-studio"},
                {"label": "View Benchmarks", "tab": "tab-benchmark"}
            ]
            return {"reply": reply, "actions": actions, "source": "copilot_engine"}

        # 3. Spending / Category / Who Paid Most Analytics
        if any(kw in ql for kw in ["spend", "spent", "category", "most", "expense", "analytics", "summary", "overview"]):
            if ctx["expenses_count"] == 0:
                reply = (
                    f"**{group['name']}** doesn't have any expenses yet. "
                    "Click **+ Add Expense** to record your first shared bill (equal, percentage, exact, or shares)."
                )
                actions = [{"label": "+ Add First Expense", "action": "add_expense"}]
            else:
                top_cat = ctx["categories"][0] if ctx["categories"] else None
                top_payer = max(bal_data["member_balances"], key=lambda m: m["total_paid"], default=None)
                cat_text = f"**{top_cat['category']}** ({sym}{top_cat['amount']:.2f})" if top_cat else "N/A"
                payer_text = f"**{top_payer['name']}** ({sym}{top_payer['total_paid']:.2f})" if top_payer else "N/A"
                reply = (
                    f"Here is the spending summary for **{group['name']}**:\n"
                    f"- **Total Group Spend:** {sym}{bal_data['total_expenses']:.2f} across **{ctx['expenses_count']}** expenses\n"
                    f"- **Top Spending Category:** {cat_text}\n"
                    f"- **Highest Contributor:** {payer_text}\n"
                    f"- **Optimized Payments Needed:** {len(plan)} (down from {len(bal_data['original_graph_data'].get('links', []))} peer debts)"
                )
                actions = [
                    {"label": "View Expenses", "tab": "tab-expenses"},
                    {"label": "View Debt Graph", "tab": "tab-visualizer"}
                ]
            return {"reply": reply, "actions": actions, "source": "copilot_engine"}

        # 4. Settlement Plan for Whole Group
        if any(kw in ql for kw in ["settle", "settlement", "plan", "everyone", "all balances", "clear"]):
            if not plan:
                reply = f"Everyone in **{group['name']}** is already settled! All net balances equal **{sym}0.00**."
            else:
                plan_lines = "\n".join(
                    f"{i}. **{s['sender']}** pays **{s['receiver']}** → **{sym}{s['amount']:.2f}**"
                    for i, s in enumerate(plan, 1)
                )
                reply = (
                    f"**Optimal Settlement Plan for {group['name']}** ({len(plan)} transactions total):\n\n"
                    f"{plan_lines}\n\n"
                    "Completing these transfers brings every member's balance strictly to **$0.00**."
                )
            actions = [{"label": "Go to Settlements", "tab": "tab-settlements"}]
            return {"reply": reply, "actions": actions, "source": "copilot_engine"}

        # 5. How-To / Onboarding / Help ("how to use", "invite", "add member", "split")
        if any(kw in ql for kw in ["how", "help", "use", "invite", "start", "guide", "split", "add"]):
            reply = (
                f"Here's a quick guide to using **Cash Flow Minimizer** for **{group['name']}**:\n"
                f"1. **Add People:** Add members in Overview → Group Participants or share invite code **`{group['invite_code']}`**.\n"
                "2. **Record Bills:** Click **+ Add Expense** — supports multiple payers and Equal, Percentage, Exact, or Share splits.\n"
                "3. **Inspect & Minimize:** Check **Debt Graph** to click nodes/edges, or **Algorithm Studio** to watch Max-Heaps run.\n"
                "4. **Settle Up:** Open **Settlements** and click **Mark Paid** once transfers happen."
            )
            actions = [
                {"label": "+ Add Expense", "action": "add_expense"},
                {"label": "Open Debt Graph", "tab": "tab-visualizer"}
            ]
            return {"reply": reply, "actions": actions, "source": "copilot_engine"}

        # Default Smart Overview Response
        uname = active_bal["name"] if active_bal else "there"
        net_line = ""
        if active_bal:
            nb = active_bal["net_balance"]
            if nb > 0:
                net_line = f"Your net standing is **+{sym}{nb:.2f}** (you are owed money)."
            elif nb < 0:
                net_line = f"Your net standing is **-{sym}{abs(nb):.2f}** (you owe money)."
            else:
                net_line = f"Your net standing is **{sym}0.00** (settled)."

        reply = (
            f"Hi **{uname}**! You're looking at **{group['name']}** ({group['members_count']} members, "
            f"{ctx['expenses_count']} expenses totaling {sym}{bal_data['total_expenses']:.2f}). {net_line}\n\n"
            "Ask me things like:\n"
            "- *\"What am I supposed to do?\"*\n"
            "- *\"Explain the settlement plan\"*\n"
            "- *\"Compare Greedy vs Exact DP\"*\n"
            "- *\"Where are we spending the most?\"*"
        )
        return {
            "reply": reply,
            "actions": [
                {"label": "View Settlements", "tab": "tab-settlements"},
                {"label": "Algorithm Studio", "tab": "tab-studio"}
            ],
            "source": "copilot_engine"
        }

    @staticmethod
    def _infer_actions(ql: str) -> List[Dict[str, str]]:
        if "settle" in ql or "pay" in ql or "owe" in ql:
            return [{"label": "Open Settlements", "tab": "tab-settlements"}]
        if "algorithm" in ql or "heap" in ql or "dp" in ql:
            return [{"label": "Open Algorithm Studio", "tab": "tab-studio"}]
        return [{"label": "View Debt Graph", "tab": "tab-visualizer"}]

    @staticmethod
    def _try_gemini_reply(api_key: str, question: str, ctx: Dict[str, Any]) -> Optional[str]:
        """Optional Gemini API integration if GEMINI_API_KEY is configured."""
        try:
            prompt = (
                "You are the AI Copilot inside Cash Flow Minimizer (an expense splitting and DSA debt optimization app). "
                "Answer concisely using ONLY the live group data provided below.\n\n"
                f"Group: {ctx['group']['name']} ({ctx['group']['currency_code']})\n"
                f"Active User: {json.dumps(ctx['active_balance'])}\n"
                f"All Balances: {json.dumps(ctx['balance_data']['member_balances'])}\n"
                f"Recommended Optimal Plan: {json.dumps(ctx['recommended_plan'])}\n"
                f"Categories: {json.dumps(ctx['categories'])}\n"
                f"Algorithm Benchmark: {json.dumps(ctx['benchmark']['insight'])}\n\n"
                f"User Question: {question}"
            )
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
            payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=6) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body["candidates"][0]["content"]["parts"][0]["text"]
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError, ValueError):
            return None
