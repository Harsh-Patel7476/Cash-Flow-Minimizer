"""
Master Application Server for Cash Flow Minimizer.
Combines Expense Management, Group Management, Flexible Splitting,
Advanced DSA Algorithms (Greedy Heap, Ordered Multiset, Exact Bitmask DP),
Graph & Heap Visualizers, and Financial Analytics.
"""

import os
import io
import csv
import uuid
import socket
from datetime import datetime, timezone
from typing import Any
from flask import Flask, request, jsonify, render_template, session, Response
from werkzeug.utils import secure_filename

from database.models import (
    db, User, Group, GroupMember, Expense, ExpensePayer,
    ExpenseSplit, Settlement, ActivityLog,
    to_cents, from_cents, ensure_schema_columns, generate_invite_code
)
from database.seed import seed_database
from services.splitting_engine import ExpenseSplittingEngine
from services.balance_service import BalanceService
from core.minimizer_greedy import GreedyCashFlowMinimizer
from core.minimizer_multiset import OrderedMultisetMinimizer
from core.minimizer_optimal import OptimalCashFlowMinimizer
from core.benchmark import AlgorithmBenchmarkSuite
from services.copilot_service import FinancialCopilotService

CURRENCY_SYMBOLS = {
    "USD": "$",
    "INR": "₹",
    "EUR": "€",
    "GBP": "£",
    "CAD": "C$",
    "AUD": "A$",
    "JPY": "¥",
}


def utc_now() -> datetime:
    """Return current UTC timestamp (naive UTC for SQLite compatibility without deprecation warnings)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def currency_symbol(code: str) -> str:
    return CURRENCY_SYMBOLS.get((code or "USD").upper(), f"{code} ")


# Initialize Flask App
app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "cash-flow-minimizer-secret-key-2026")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///cash_flow.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB upload limit

# Initialize DB
db.init_app(app)

# Ensure instance folder, schema migrations, and db seed on first launch
with app.app_context():
    db.create_all()
    ensure_schema_columns()
    seed_database(app)


# Enable CORS so frontend works from any local port (e.g. 5000, 5500, or 5501 Live Server)
@app.before_request
def handle_cors_preflight():
    if request.method == "OPTIONS":
        return ("", 204)


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Vary"] = "Origin"
    else:
        response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response


# Curated benchmark presets for sandbox & verification
PRESETS = {
    "trip": {
        "id": "trip",
        "title": "Weekend Road Trip (5 Friends)",
        "description": "5 friends sharing expenses for fuel, Airbnb, food, and activities with overlapping debts.",
        "participants": ["Alice", "Bob", "Charlie", "Diana", "Ethan"],
        "transactions": [
            {"sender": "Alice", "receiver": "Bob", "amount": 120.0, "description": "Airbnb rental deposit"},
            {"sender": "Alice", "receiver": "Charlie", "amount": 60.0, "description": "Gasoline refill"},
            {"sender": "Bob", "receiver": "Diana", "amount": 85.0, "description": "Group dinner and drinks"},
            {"sender": "Charlie", "receiver": "Diana", "amount": 40.0, "description": "Highway toll passes"},
            {"sender": "Diana", "receiver": "Ethan", "amount": 110.0, "description": "Concert tickets"},
            {"sender": "Ethan", "receiver": "Alice", "amount": 75.0, "description": "Rental car booking"},
            {"sender": "Bob", "receiver": "Ethan", "amount": 30.0, "description": "Snacks & groceries"}
        ]
    },
    "circular": {
        "id": "circular",
        "title": "Circular Debt Loop (3 Friends)",
        "description": "A paid for B, B paid for C, and C paid for A equal amounts. Net balances are 0: 0 transactions needed!",
        "participants": ["Alice", "Bob", "Charlie"],
        "transactions": [
            {"sender": "Alice", "receiver": "Bob", "amount": 50.0, "description": "Lunch"},
            {"sender": "Bob", "receiver": "Charlie", "amount": 50.0, "description": "Movie tickets"},
            {"sender": "Charlie", "receiver": "Alice", "amount": 50.0, "description": "Cab fare"}
        ]
    },
    "roommates": {
        "id": "roommates",
        "title": "Apartment Roommates (4 People)",
        "description": "Common household bills: Wi-Fi, electricity, groceries, and cleaning supplies.",
        "participants": ["Rahul", "Priya", "Amit", "Sneha"],
        "transactions": [
            {"sender": "Rahul", "receiver": "Priya", "amount": 45.0, "description": "High-speed Wi-Fi"},
            {"sender": "Rahul", "receiver": "Amit", "amount": 45.0, "description": "High-speed Wi-Fi"},
            {"sender": "Rahul", "receiver": "Sneha", "amount": 45.0, "description": "High-speed Wi-Fi"},
            {"sender": "Priya", "receiver": "Rahul", "amount": 80.0, "description": "Electricity & Gas"},
            {"sender": "Amit", "receiver": "Sneha", "amount": 35.0, "description": "Cleaning essentials"},
            {"sender": "Sneha", "receiver": "Rahul", "amount": 20.0, "description": "Water bottles"}
        ]
    },
    "benchmark_dp": {
        "id": "benchmark_dp",
        "title": "Greedy vs Exact DP Benchmark (5 People)",
        "description": "Demonstrates why Greedy needs 4 transactions while Bitmask DP finds 2 zero-sum subsets and solves in only 3!",
        "participants": ["P1", "P2", "P3", "P4", "P5"],
        "transactions": [
            {"sender": "P1", "receiver": "P5", "amount": 200.0, "description": "Shared equipment"},
            {"sender": "P2", "receiver": "P5", "amount": 300.0, "description": "Software license"},
            {"sender": "P3", "receiver": "P4", "amount": 400.0, "description": "Cloud hosting"}
        ]
    }
}


# --------------------------------------------------------------------------
# Helper: Authentication / Session Check
# --------------------------------------------------------------------------
def get_current_user():
    user_id = session.get("user_id")
    if user_id:
        user = db.session.get(User, user_id)
        if user:
            return user
    # Default to first user (Alice) if not explicitly logged in for easy demo
    user = User.query.first()
    if user:
        session["user_id"] = user.id
        return user
    return None


# --------------------------------------------------------------------------
# Core Route: Main Single Page Application
# --------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# --------------------------------------------------------------------------
# Authentication & User Management Endpoints
# --------------------------------------------------------------------------
@app.route("/api/auth/me", methods=["GET"])
def auth_me():
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "authenticated": False}), 401
    return jsonify({
        "success": True,
        "authenticated": True,
        "user": user.to_dict()
    })


@app.route("/api/auth/register", methods=["POST"])
def auth_register():
    data = request.get_json() or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", "")).strip()
    currency = str(data.get("currency", "USD")).strip().upper()

    if not name or not email or not password:
        return jsonify({"success": False, "error": "Name, email, and password are required."}), 400

    existing_user = User.query.filter_by(email=email).first()
    if existing_user:
        if existing_user.is_guest:
            # Allow claiming a pre-invited guest profile
            existing_user.name = name
            existing_user.currency_code = currency
            existing_user.is_guest = False
            existing_user.set_password(password)
            db.session.commit()
            session["user_id"] = existing_user.id
            return jsonify({"success": True, "user": existing_user.to_dict()})
        return jsonify({"success": False, "error": "Email is already registered."}), 400

    user = User(
        name=name,
        email=email,
        currency_code=currency,
        is_guest=False,
        avatar_url=f"https://api.dicebear.com/7.x/initials/svg?seed={name}"
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    session["user_id"] = user.id
    return jsonify({"success": True, "user": user.to_dict()})


@app.route("/api/auth/profile", methods=["PUT"])
def auth_update_profile():
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "error": "Not authenticated."}), 401
    data = request.get_json() or {}
    name = str(data.get("name", "")).strip()
    currency = str(data.get("currency_code", "")).strip().upper()
    if name:
        user.name = name
    if currency:
        user.currency_code = currency
    db.session.commit()
    return jsonify({"success": True, "user": user.to_dict()})


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json() or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", "")).strip()

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"success": False, "error": "Invalid email or password."}), 401

    session["user_id"] = user.id
    return jsonify({"success": True, "user": user.to_dict()})


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.pop("user_id", None)
    return jsonify({"success": True, "message": "Logged out successfully."})


@app.route("/api/auth/switch-demo-user", methods=["POST"])
def switch_demo_user():
    """Allows one-click switching between demo users (Alice, Bob, Charlie, etc.)."""
    data = request.get_json() or {}
    raw_user_id = data.get("user_id")
    if raw_user_id is None:
        return jsonify({"success": False, "error": "Valid user_id is required."}), 400
    try:
        user_id = int(raw_user_id)
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Valid user_id is required."}), 400

    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"success": False, "error": "User not found."}), 404

    session["user_id"] = user.id
    return jsonify({"success": True, "user": user.to_dict()})


@app.route("/api/users", methods=["GET"])
def get_all_users():
    users = User.query.order_by(User.name).all()
    return jsonify({
        "success": True,
        "users": [u.to_dict() for u in users]
    })


# --------------------------------------------------------------------------
# Group Management Endpoints
# --------------------------------------------------------------------------
@app.route("/api/groups", methods=["GET"])
def get_groups():
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "error": "Not authenticated."}), 401

    # Return strictly groups where user is a member (no leaking other groups)
    memberships = GroupMember.query.filter_by(user_id=user.id).all()
    group_ids = [m.group_id for m in memberships]
    groups = Group.query.filter(Group.id.in_(group_ids)).all() if group_ids else []

    return jsonify({
        "success": True,
        "groups": [g.to_dict() for g in groups]
    })


def _create_guest_user(name: str, email: str = "") -> User:
    """Create a lightweight participant profile so anyone can be added without pre-registering."""
    clean_name = name.strip()
    guest_email = email.strip().lower() if email else f"guest-{uuid.uuid4().hex[:8]}@local.cfm"
    user = User(
        name=clean_name,
        email=guest_email,
        currency_code="USD",
        is_guest=True,
        avatar_url=f"https://api.dicebear.com/7.x/initials/svg?seed={clean_name}"
    )
    user.set_password(uuid.uuid4().hex)
    db.session.add(user)
    db.session.flush()
    return user


@app.route("/api/groups", methods=["POST"])
def create_group():
    user = get_current_user()
    data = request.get_json() or {}
    name = str(data.get("name", "")).strip()
    description = str(data.get("description", "")).strip()
    category = str(data.get("category", "Trip")).strip()
    currency = str(data.get("currency", "USD")).strip().upper()
    member_ids = data.get("member_ids", [])
    new_member_names = data.get("new_member_names", [])
    creator_name = str(data.get("creator_name", "")).strip()
    fresh_workspace = bool(data.get("fresh_workspace", False))

    if not name:
        return jsonify({"success": False, "error": "Group name is required."}), 400

    # Parse all new member names (comma-separated or list)
    parsed_new_names = []
    for raw_name in new_member_names:
        for part in str(raw_name).split(","):
            m_name = part.strip()
            if m_name:
                parsed_new_names.append(m_name)

    # If starting a fresh workspace (or custom creator name provided),
    # create a dedicated user so they aren't mixed with Alice/Bob/Charlie demo data.
    if fresh_workspace and not creator_name:
        creator_name = parsed_new_names.pop(0) if parsed_new_names else "Group Admin"

    if creator_name and (fresh_workspace or not user or creator_name.lower() != user.name.lower()):
        user = _create_guest_user(creator_name)
        user.currency_code = currency
        db.session.commit()
        session["user_id"] = user.id

    group = Group(
        name=name,
        description=description,
        category=category,
        currency_code=currency,
        invite_code=generate_invite_code(),
        created_by_user_id=user.id if user else None
    )
    db.session.add(group)
    db.session.commit()

    added_user_ids = set()

    # Add creator as admin
    if user:
        db.session.add(GroupMember(group_id=group.id, user_id=user.id, role="admin"))
        added_user_ids.add(user.id)

    # Add selected existing users (unless starting a completely fresh workspace)
    if not fresh_workspace:
        for uid in member_ids:
            try:
                uid_int = int(uid)
            except (ValueError, TypeError):
                continue
            if uid_int not in added_user_ids and db.session.get(User, uid_int):
                db.session.add(GroupMember(group_id=group.id, user_id=uid_int, role="member"))
                added_user_ids.add(uid_int)

    # Add brand-new participants by name
    for m_name in parsed_new_names:
        if user and m_name.lower() == user.name.lower():
            continue
        guest = _create_guest_user(m_name)
        guest.currency_code = currency
        if guest.id not in added_user_ids:
            db.session.add(GroupMember(group_id=group.id, user_id=guest.id, role="member"))
            added_user_ids.add(guest.id)

    db.session.commit()
    db.session.add(ActivityLog(
        group_id=group.id,
        user_id=user.id if user else None,
        action="created_group",
        details=f"Created group '{name}' ({currency})"
    ))
    db.session.commit()

    return jsonify({
        "success": True,
        "group": group.to_dict(),
        "user": user.to_dict() if user else None
    })


@app.route("/api/groups/<int:group_id>", methods=["DELETE"])
def delete_group(group_id):
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({"success": False, "error": "Group not found."}), 404
    db.session.delete(group)
    db.session.commit()
    return jsonify({"success": True, "message": "Group deleted."})


@app.route("/api/groups/join", methods=["POST"])
def join_group_by_code():
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "error": "Please sign in first to join a group."}), 401

    data = request.get_json() or {}
    code = str(data.get("invite_code", "")).strip().upper()
    if not code:
        return jsonify({"success": False, "error": "Invite code is required."}), 400

    group = Group.query.filter_by(invite_code=code).first()
    if not group:
        return jsonify({"success": False, "error": f"No group found with invite code '{code}'."}), 404

    existing = GroupMember.query.filter_by(group_id=group.id, user_id=user.id).first()
    if not existing:
        db.session.add(GroupMember(group_id=group.id, user_id=user.id, role="member"))
        db.session.add(ActivityLog(
            group_id=group.id,
            user_id=user.id,
            action="member_joined",
            details=f"{user.name} joined via invite code"
        ))
        db.session.commit()

    return jsonify({"success": True, "group": group.to_dict()})


@app.route("/api/groups/<int:group_id>", methods=["GET"])
def get_group_detail(group_id):
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({"success": False, "error": "Group not found."}), 404

    members = GroupMember.query.filter_by(group_id=group_id).all()
    return jsonify({
        "success": True,
        "group": group.to_dict(),
        "members": [m.to_dict() for m in members]
    })


@app.route("/api/groups/<int:group_id>/members", methods=["POST"])
def add_group_member(group_id):
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({"success": False, "error": "Group not found."}), 404

    data = request.get_json() or {}
    user_id = data.get("user_id")
    email = str(data.get("email", "")).strip().lower()
    name = str(data.get("name", "")).strip()

    user = None
    if user_id is not None:
        try:
            user = db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid user_id."}), 400
    elif email:
        user = User.query.filter_by(email=email).first()
        if not user and name:
            user = _create_guest_user(name, email)
        elif not user:
            # Create guest profile from email local part
            inferred_name = email.split("@")[0].replace(".", " ").title()
            user = _create_guest_user(inferred_name, email)
    elif name:
        user = _create_guest_user(name)
    else:
        return jsonify({"success": False, "error": "Please enter a name, email, or select a user."}), 400

    if not user:
        return jsonify({"success": False, "error": "User not found."}), 404

    existing = GroupMember.query.filter_by(group_id=group_id, user_id=user.id).first()
    if existing:
        return jsonify({"success": False, "error": f"{user.name} is already a member of this group."}), 400

    member = GroupMember(group_id=group_id, user_id=user.id, role="member")
    db.session.add(member)
    db.session.commit()

    current_user = get_current_user()
    db.session.add(ActivityLog(
        group_id=group_id,
        user_id=current_user.id if current_user else None,
        action="member_added",
        details=f"Added {user.name} to group"
    ))
    db.session.commit()

    return jsonify({"success": True, "member": member.to_dict()})


@app.route("/api/groups/<int:group_id>/members/<int:user_id>", methods=["DELETE"])
def remove_group_member(group_id, user_id):
    member = GroupMember.query.filter_by(group_id=group_id, user_id=user_id).first()
    if not member:
        return jsonify({"success": False, "error": "Member not found in group."}), 404

    # Prevent removing member with unsettled balance
    bal_data = BalanceService.get_group_balances(group_id)
    net_cents = bal_data["net_balances_cents"].get(user_id, 0)
    if net_cents != 0:
        sym = currency_symbol(bal_data.get("currency", "USD"))
        return jsonify({
            "success": False,
            "error": f"Cannot remove {member.user.name if member.user else 'member'} while their balance is {sym}{abs(from_cents(net_cents)):.2f}. Settle up first."
        }), 400

    user_name = member.user.name if member.user else "Member"
    db.session.delete(member)
    db.session.commit()

    current_user = get_current_user()
    db.session.add(ActivityLog(
        group_id=group_id,
        user_id=current_user.id if current_user else None,
        action="member_removed",
        details=f"Removed {user_name} from group"
    ))
    db.session.commit()

    return jsonify({"success": True, "message": "Member removed."})


# --------------------------------------------------------------------------
# Expense Management Endpoints (Multi-Payer & 4 Splitting Methods)
# --------------------------------------------------------------------------
@app.route("/api/groups/<int:group_id>/expenses", methods=["GET"])
def get_group_expenses(group_id):
    # Query parameters for search & filtering
    category = request.args.get("category")
    search_q = request.args.get("q")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    query = Expense.query.filter_by(group_id=group_id)

    if category:
        query = query.filter_by(category=category)
    if search_q:
        query = query.filter(Expense.title.ilike(f"%{search_q}%"))
    if start_date:
        try:
            d = datetime.strptime(start_date, "%Y-%m-%d")
            query = query.filter(Expense.date >= d)
        except ValueError:
            pass
    if end_date:
        try:
            d = datetime.strptime(end_date, "%Y-%m-%d")
            query = query.filter(Expense.date <= d)
        except ValueError:
            pass

    expenses = query.order_by(Expense.date.desc(), Expense.id.desc()).all()
    return jsonify({
        "success": True,
        "expenses": [e.to_dict() for e in expenses]
    })


def _calculate_splits(split_type: str, total_cents: int, raw_splits: list, group: Group):
    """Compute and validate splits for equal, percentage, exact, or share-based modes."""
    if split_type == "equal":
        user_ids = [int(s["user_id"]) for s in raw_splits] if raw_splits else [m.user_id for m in group.members]
        return ExpenseSplittingEngine.calculate_equal_split(total_cents, user_ids)
    if split_type == "percentage":
        return ExpenseSplittingEngine.calculate_percentage_split(total_cents, raw_splits)
    if split_type == "exact":
        return ExpenseSplittingEngine.calculate_exact_split(total_cents, raw_splits)
    if split_type == "shares":
        return ExpenseSplittingEngine.calculate_shares_split(total_cents, raw_splits)
    raise ValueError(f"Invalid split type '{split_type}'.")


@app.route("/api/groups/<int:group_id>/expenses", methods=["POST"])
def create_expense(group_id):
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({"success": False, "error": "Group not found."}), 404

    current_user = get_current_user()
    data = request.get_json() or {}

    title = str(data.get("title", "")).strip()
    try:
        amount = float(data.get("amount", 0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid expense amount."}), 400

    category = str(data.get("category", "Other")).strip()
    date_str = str(data.get("date", "")).strip()
    notes = str(data.get("notes", "")).strip()
    receipt_url = str(data.get("receipt_url", "")).strip()
    split_type = str(data.get("split_type", "equal")).strip().lower()
    is_recurring = bool(data.get("is_recurring", False))
    recurrence_interval = str(data.get("recurrence_interval", "none")).strip()

    if not title:
        return jsonify({"success": False, "error": "Expense title is required."}), 400
    if amount <= 0:
        return jsonify({"success": False, "error": "Amount must be strictly positive."}), 400

    total_cents = to_cents(amount)

    # Parse date
    exp_date = utc_now()
    if date_str:
        try:
            exp_date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            pass

    fallback_uid = current_user.id if current_user else (group.members[0].user_id if group.members else None)
    if not fallback_uid:
        return jsonify({"success": False, "error": "Group has no members to assign payer."}), 400

    # 1. Validate Payers (Support single or multiple payers)
    raw_payers = data.get("payers", [])
    if not raw_payers:
        raw_payers = [{"user_id": fallback_uid, "amount": amount}]

    try:
        valid_payers = ExpenseSplittingEngine.validate_payers(total_cents, raw_payers)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    # 2. Calculate Splits based on split_type
    raw_splits = data.get("splits", [])
    try:
        calculated_splits = _calculate_splits(split_type, total_cents, raw_splits, group)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    # 3. Create Expense Record
    expense = Expense(
        group_id=group_id,
        title=title,
        amount_cents=total_cents,
        currency=group.currency_code,
        category=category,
        date=exp_date,
        notes=notes,
        receipt_url=receipt_url,
        split_type=split_type,
        is_recurring=is_recurring,
        recurrence_interval=recurrence_interval,
        created_by_user_id=fallback_uid
    )
    db.session.add(expense)
    db.session.commit()

    # 4. Insert Payers
    for p in valid_payers:
        db.session.add(ExpensePayer(
            expense_id=expense.id,
            user_id=p["user_id"],
            amount_paid_cents=p["amount_paid_cents"]
        ))

    # 5. Insert Splits
    for s in calculated_splits:
        db.session.add(ExpenseSplit(
            expense_id=expense.id,
            user_id=s["user_id"],
            owed_amount_cents=s["owed_amount_cents"],
            percentage=s.get("percentage", 0.0),
            shares=s.get("shares", 1.0)
        ))

    db.session.commit()

    # Log Activity
    sym = currency_symbol(group.currency_code)
    db.session.add(ActivityLog(
        group_id=group_id,
        user_id=current_user.id if current_user else None,
        action="created_expense",
        details=f"Added '{title}' ({sym}{from_cents(total_cents):.2f})"
    ))
    db.session.commit()

    return jsonify({"success": True, "expense": expense.to_dict()})


@app.route("/api/expenses/<int:expense_id>", methods=["PUT"])
def update_expense(expense_id):
    expense = db.session.get(Expense, expense_id)
    if not expense:
        return jsonify({"success": False, "error": "Expense not found."}), 404

    group = db.session.get(Group, expense.group_id)
    if not group:
        return jsonify({"success": False, "error": "Group not found."}), 404

    data = request.get_json() or {}
    title = str(data.get("title", expense.title)).strip()
    try:
        amount = float(data.get("amount", from_cents(expense.amount_cents)))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid expense amount."}), 400

    category = str(data.get("category", expense.category)).strip()
    date_str = str(data.get("date", "")).strip()
    notes = str(data.get("notes", expense.notes)).strip()
    split_type = str(data.get("split_type", expense.split_type)).strip().lower()
    is_recurring = bool(data.get("is_recurring", expense.is_recurring))
    recurrence_interval = str(data.get("recurrence_interval", expense.recurrence_interval)).strip()

    if not title:
        return jsonify({"success": False, "error": "Expense title is required."}), 400
    if amount <= 0:
        return jsonify({"success": False, "error": "Amount must be strictly positive."}), 400

    total_cents = to_cents(amount)
    raw_payers = data.get("payers", [])
    if not raw_payers:
        raw_payers = [{"user_id": p.user_id, "amount_paid_cents": p.amount_paid_cents} for p in expense.payers]

    try:
        valid_payers = ExpenseSplittingEngine.validate_payers(total_cents, raw_payers)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    raw_splits = data.get("splits", [])
    try:
        calculated_splits = _calculate_splits(split_type, total_cents, raw_splits, group)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    if date_str:
        try:
            expense.date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            pass

    expense.title = title
    expense.amount_cents = total_cents
    expense.category = category
    expense.notes = notes
    expense.split_type = split_type
    expense.is_recurring = is_recurring
    expense.recurrence_interval = recurrence_interval

    ExpensePayer.query.filter_by(expense_id=expense.id).delete()
    ExpenseSplit.query.filter_by(expense_id=expense.id).delete()

    for p in valid_payers:
        db.session.add(ExpensePayer(
            expense_id=expense.id,
            user_id=p["user_id"],
            amount_paid_cents=p["amount_paid_cents"]
        ))

    for s in calculated_splits:
        db.session.add(ExpenseSplit(
            expense_id=expense.id,
            user_id=s["user_id"],
            owed_amount_cents=s["owed_amount_cents"],
            percentage=s.get("percentage", 0.0),
            shares=s.get("shares", 1.0)
        ))

    current_user = get_current_user()
    sym = currency_symbol(group.currency_code)
    db.session.add(ActivityLog(
        group_id=expense.group_id,
        user_id=current_user.id if current_user else None,
        action="updated_expense",
        details=f"Updated '{title}' ({sym}{from_cents(total_cents):.2f})"
    ))
    db.session.commit()

    return jsonify({"success": True, "expense": expense.to_dict()})


@app.route("/api/expenses/<int:expense_id>", methods=["DELETE"])
def delete_expense(expense_id):
    expense = db.session.get(Expense, expense_id)
    if not expense:
        return jsonify({"success": False, "error": "Expense not found."}), 404

    group_id = expense.group_id
    title = expense.title
    db.session.delete(expense)
    db.session.commit()

    current_user = get_current_user()
    db.session.add(ActivityLog(
        group_id=group_id,
        user_id=current_user.id if current_user else None,
        action="deleted_expense",
        details=f"Deleted expense '{title}'"
    ))
    db.session.commit()

    return jsonify({"success": True, "message": "Expense deleted."})


# --------------------------------------------------------------------------
# Group Balance & DSA Optimization Endpoints
# --------------------------------------------------------------------------
@app.route("/api/groups/<int:group_id>/balances", methods=["GET"])
def get_group_balances(group_id):
    try:
        balance_data = BalanceService.get_group_balances(group_id)
        return jsonify({"success": True, "data": balance_data})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/groups/<int:group_id>/optimize", methods=["POST"])
def optimize_group_settlement(group_id):
    """
    Executes the selected algorithm ('greedy_heap', 'ordered_multiset', or 'exact_dp')
    and returns complete graph layouts, step-by-step traces, and metrics.
    """
    data = request.get_json() or {}
    algorithm = str(data.get("algorithm", "greedy_heap")).strip().lower()

    try:
        balance_data = BalanceService.get_group_balances(group_id)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    member_map = balance_data["user_name_map"]
    vertices = [member_map[uid] for uid in sorted(member_map.keys())]

    # Map name -> net cents
    name_to_cents = {
        member_map[uid]: balance_data["net_balances_cents"][uid]
        for uid in member_map
    }

    # Original transactions from balance service graph
    orig_txs = balance_data["original_graph_data"].get("links", [])

    # Select Solver
    solver: Any
    if algorithm == "exact_dp":
        solver = OptimalCashFlowMinimizer()
    elif algorithm == "ordered_multiset":
        solver = OrderedMultisetMinimizer()
    else:
        solver = GreedyCashFlowMinimizer()

    result = solver.optimize(vertices, name_to_cents, orig_txs)

    # Build Optimized Graph Layout
    opt_nodes = []
    for name in vertices:
        cents = name_to_cents.get(name, 0)
        group_type = "creditor" if cents > 0 else ("debtor" if cents < 0 else "settled")
        opt_nodes.append({
            "id": name,
            "label": name,
            "net_balance": from_cents(cents),
            "cents": cents,
            "group": group_type
        })

    opt_links = []
    for idx, s in enumerate(result.settlement_plan):
        opt_links.append({
            "id": f"opt-link-{idx}",
            "source": s["sender"],
            "target": s["receiver"],
            "amount": s["amount"],
            "cents": to_cents(s["amount"]),
            "step_number": s.get("step_number", idx + 1)
        })

    optimized_graph_data = {
        "nodes": opt_nodes,
        "links": opt_links,
        "total_nodes": len(opt_nodes),
        "total_links": len(opt_links)
    }

    return jsonify({
        "success": True,
        "algorithm_used": algorithm,
        "result": result.to_dict(),
        "graphs": {
            "original": balance_data["original_graph_data"],
            "optimized": optimized_graph_data
        },
        "balance_data": balance_data
    })


@app.route("/api/groups/<int:group_id>/benchmark", methods=["GET"])
def benchmark_group_algorithms(group_id):
    """
    Executes all three algorithms (Greedy Heap, Ordered Multiset, and Exact Bitmask DP)
    and returns microsecond runtimes, transaction counts, and algorithmic proofs.
    """
    try:
        balance_data = BalanceService.get_group_balances(group_id)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    member_map = balance_data["user_name_map"]
    vertices = [member_map[uid] for uid in sorted(member_map.keys())]
    name_to_cents = {member_map[uid]: balance_data["net_balances_cents"][uid] for uid in member_map}
    orig_txs = balance_data["original_graph_data"].get("links", [])

    suite = AlgorithmBenchmarkSuite()
    benchmark_res = suite.run_benchmark(vertices, name_to_cents, orig_txs)

    return jsonify({
        "success": True,
        "benchmark": benchmark_res
    })


@app.route("/api/groups/<int:group_id>/copilot", methods=["POST"])
def ask_group_copilot(group_id):
    """
    Context-aware AI Financial Copilot endpoint.
    Reads live balances, expense ledgers, categories, and all 3 DSA benchmarks
    to answer user questions ("What am I supposed to do?", "Compare algorithms", etc.).
    """
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    requested_user_id = data.get("user_id")
    current_user = get_current_user()
    active_uid = int(requested_user_id) if requested_user_id else (current_user.id if current_user else None)

    try:
        result = FinancialCopilotService.answer_question(group_id, question, active_uid)
        return jsonify({
            "success": True,
            "reply": result["reply"],
            "actions": result.get("actions", []),
            "source": result.get("source", "local-copilot")
        })
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": f"Copilot failed: {e}"}), 500


# --------------------------------------------------------------------------
# Standalone Preset & Sandbox Endpoints
# --------------------------------------------------------------------------
@app.route("/api/presets", methods=["GET"])
def get_presets():
    return jsonify({
        "success": True,
        "presets": [
            {
                "id": k,
                "title": v["title"],
                "description": v["description"],
                "participants_count": len(v["participants"]),
                "transactions_count": len(v["transactions"])
            }
            for k, v in PRESETS.items()
        ]
    })


@app.route("/api/presets/<preset_id>", methods=["GET"])
def get_preset_detail(preset_id):
    if preset_id not in PRESETS:
        return jsonify({"success": False, "error": "Preset not found"}), 404
    return jsonify({"success": True, "preset": PRESETS[preset_id]})


@app.route("/api/optimize", methods=["POST"])
def optimize_standalone():
    """Endpoint for direct payload optimization (used in sandbox and test suites)."""
    from core.graph import TransactionGraph
    from core.multiset import BalanceMultiset

    data = request.get_json() or {}
    participants = data.get("participants", [])
    raw_txs = data.get("transactions", [])

    if not participants or len(participants) < 2:
        return jsonify({"success": False, "error": "At least 2 participants required."}), 400

    graph = TransactionGraph()
    for p in participants:
        p_clean = str(p).strip()
        if p_clean:
            graph.add_vertex(p_clean)

    for idx, tx in enumerate(raw_txs):
        sender = str(tx.get("sender", "")).strip()
        receiver = str(tx.get("receiver", "")).strip()
        try:
            amt = float(tx.get("amount", 0))
        except (ValueError, TypeError):
            continue
        desc = str(tx.get("description", "")).strip()
        tx_id = str(tx.get("id", f"tx-{idx}-{uuid.uuid4().hex[:6]}"))
        if sender and receiver and sender != receiver and amt > 0:
            graph.add_transaction(tx_id, sender, receiver, amt, desc)

    vertices = sorted(list(graph.vertices))
    net_balances = graph.get_net_balances()

    multiset = BalanceMultiset()
    for name in vertices:
        multiset.add(net_balances[name], name)

    greedy_solver = GreedyCashFlowMinimizer()
    greedy_res = greedy_solver.optimize(vertices, net_balances, graph.transactions)

    optimal_solver = OptimalCashFlowMinimizer()
    optimal_res = optimal_solver.optimize(vertices, net_balances, graph.transactions)

    total_orig_cash = sum(tx.amount for tx in graph.transactions)

    return jsonify({
        "success": True,
        "dashboard": {
            "total_participants": len(vertices),
            "total_original_transactions": len(graph.transactions),
            "total_original_cash_flow": round(total_orig_cash, 2),
            "greedy_optimized_transactions": greedy_res.optimized_transactions_count,
            "exact_optimal_transactions": optimal_res.optimized_transactions_count,
            "transactions_saved": greedy_res.transactions_saved,
            "reduction_percentage": greedy_res.reduction_percentage,
            "cash_flow_saved": greedy_res.cash_flow_saved,
            "is_difference_present": greedy_res.optimized_transactions_count != optimal_res.optimized_transactions_count
        },
        "participant_balances": [
            {"name": name, "net_balance": from_cents(net_balances.get(name, 0))}
            for name in vertices
        ],
        "multiset": {
            "distribution": multiset.to_distribution(),
            "exact_opposite_pairs": multiset.find_exact_opposite_pairs()
        },
        "graphs": {
            "original": graph.to_graph_data(),
            "optimized": {
                "nodes": [
                    {
                        "id": n,
                        "label": n,
                        "net_balance": from_cents(net_balances.get(n, 0)),
                        "group": "creditor" if net_balances.get(n, 0) > 0 else ("debtor" if net_balances.get(n, 0) < 0 else "settled")
                    }
                    for n in vertices
                ],
                "links": [
                    {
                        "id": f"opt-{i}",
                        "source": s["sender"],
                        "target": s["receiver"],
                        "amount": s["amount"],
                        "step_number": s["step_number"]
                    }
                    for i, s in enumerate(greedy_res.settlement_plan)
                ]
            }
        },
        "greedy_result": greedy_res.to_dict(),
        "optimal_result": optimal_res.to_dict()
    })


# --------------------------------------------------------------------------
# Settlement Management Endpoints (Record Payments & History)
# --------------------------------------------------------------------------
@app.route("/api/groups/<int:group_id>/settlements", methods=["GET"])
def get_group_settlements(group_id):
    settlements = Settlement.query.filter_by(group_id=group_id).order_by(Settlement.id.desc()).all()
    return jsonify({
        "success": True,
        "settlements": [s.to_dict() for s in settlements]
    })


@app.route("/api/groups/<int:group_id>/settlements/record", methods=["POST"])
def record_settlement_payment(group_id):
    """
    Explicitly records that a payment has been executed between two members.
    Recalculates group balances immediately.
    """
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({"success": False, "error": "Group not found."}), 404

    data = request.get_json() or {}
    payer_id = data.get("payer_id")
    receiver_id = data.get("receiver_id")
    try:
        amount = float(data.get("amount", 0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid settlement amount."}), 400
    notes = str(data.get("notes", "Settlement Payment")).strip()
    algorithm = str(data.get("algorithm_used", "manual")).strip()

    # Handle payer/receiver identified by name or id
    if not payer_id and data.get("payer_name"):
        p_user = User.query.filter_by(name=data["payer_name"]).first()
        if p_user:
            payer_id = p_user.id
    if not receiver_id and data.get("receiver_name"):
        r_user = User.query.filter_by(name=data["receiver_name"]).first()
        if r_user:
            receiver_id = r_user.id

    if not payer_id or not receiver_id:
        return jsonify({"success": False, "error": "Payer and Receiver are required."}), 400

    try:
        payer_id = int(payer_id)
        receiver_id = int(receiver_id)
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid Payer or Receiver ID."}), 400

    if payer_id == receiver_id:
        return jsonify({"success": False, "error": "Payer and Receiver cannot be the same person."}), 400
    if amount <= 0:
        return jsonify({"success": False, "error": "Amount must be greater than zero."}), 400

    settlement = Settlement(
        group_id=group_id,
        payer_id=payer_id,
        receiver_id=receiver_id,
        amount_cents=to_cents(amount),
        algorithm_used=algorithm,
        status="completed",
        settled_at=utc_now(),
        notes=notes
    )
    db.session.add(settlement)
    db.session.commit()

    payer_name = settlement.payer.name if settlement.payer else f"User {payer_id}"
    receiver_name = settlement.receiver.name if settlement.receiver else f"User {receiver_id}"
    sym = currency_symbol(group.currency_code)

    db.session.add(ActivityLog(
        group_id=group_id,
        user_id=payer_id,
        action="settlement_completed",
        details=f"{payer_name} paid {receiver_name} {sym}{amount:.2f} ({notes})"
    ))
    db.session.commit()

    return jsonify({
        "success": True,
        "settlement": settlement.to_dict(),
        "message": f"Settlement of {sym}{amount:.2f} recorded successfully."
    })


# --------------------------------------------------------------------------
# Analytics, Activity Logs & Export Endpoints
# --------------------------------------------------------------------------
@app.route("/api/groups/<int:group_id>/analytics", methods=["GET"])
def get_group_analytics(group_id):
    expenses = Expense.query.filter_by(group_id=group_id).all()

    # 1. Category Breakdown
    cat_totals = {}
    for e in expenses:
        cat_totals[e.category] = cat_totals.get(e.category, 0) + e.amount_cents

    total_cat_cents = sum(cat_totals.values())
    category_data = [
        {"category": k, "amount": from_cents(v), "percentage": round(v / total_cat_cents * 100, 1) if total_cat_cents else 0}
        for k, v in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)
    ]

    # 2. Monthly Timeline
    monthly_map = {}
    for e in expenses:
        m_key = e.date.strftime("%b %Y")
        monthly_map[m_key] = monthly_map.get(m_key, 0) + e.amount_cents

    monthly_data = [{"month": k, "amount": from_cents(v)} for k, v in monthly_map.items()]

    # 3. Member Contributions
    members = GroupMember.query.filter_by(group_id=group_id).all()
    user_names = {m.user_id: m.user.name for m in members if m.user}
    payer_totals = {uid: 0 for uid in user_names}

    for e in expenses:
        for p in e.payers:
            if p.user_id in payer_totals:
                payer_totals[p.user_id] += p.amount_paid_cents

    contribution_data = [
        {"name": user_names[uid], "paid": from_cents(cents)}
        for uid, cents in payer_totals.items()
    ]

    return jsonify({
        "success": True,
        "category_data": category_data,
        "monthly_data": monthly_data,
        "contribution_data": contribution_data
    })


@app.route("/api/groups/<int:group_id>/activity", methods=["GET"])
def get_group_activity(group_id):
    logs = ActivityLog.query.filter_by(group_id=group_id).order_by(ActivityLog.id.desc()).limit(30).all()
    return jsonify({
        "success": True,
        "activity": [l.to_dict() for l in logs]
    })


@app.route("/api/groups/<int:group_id>/export-csv", methods=["GET"])
def export_group_csv(group_id):
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({"success": False, "error": "Group not found."}), 404

    expenses = Expense.query.filter_by(group_id=group_id).order_by(Expense.date.desc()).all()
    sym = currency_symbol(group.currency_code)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Expense ID", "Date", "Title", "Category", f"Amount ({group.currency_code})", "Split Type", "Created By", "Payers", "Notes"])

    for e in expenses:
        payers_str = "; ".join([f"{p.user.name if p.user else 'User'}: {sym}{from_cents(p.amount_paid_cents):.2f}" for p in e.payers])
        writer.writerow([
            e.id,
            e.date.strftime("%Y-%m-%d"),
            e.title,
            e.category,
            f"{from_cents(e.amount_cents):.2f}",
            e.split_type,
            e.creator.name if e.creator else "Unknown",
            payers_str,
            e.notes
        ])

    csv_data = output.getvalue()
    filename = f"{secure_filename(group.name)}_expenses.csv"

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@app.route("/api/groups/<int:group_id>/export-report", methods=["GET"])
def export_group_report(group_id):
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({"success": False, "error": "Group not found."}), 404

    balance_data = BalanceService.get_group_balances(group_id)
    expenses = Expense.query.filter_by(group_id=group_id).all()

    # Run greedy optimizer for report
    member_map = balance_data["user_name_map"]
    vertices = [member_map[uid] for uid in sorted(member_map.keys())]
    name_to_cents = {member_map[uid]: balance_data["net_balances_cents"][uid] for uid in member_map}
    orig_txs = balance_data["original_graph_data"].get("links", [])

    solver = GreedyCashFlowMinimizer()
    res = solver.optimize(vertices, name_to_cents, orig_txs)

    sym = currency_symbol(group.currency_code)
    lines = [
        f"# Financial Settlement Report: {group.name}",
        "=" * 60,
        f"Generated: {utc_now().strftime('%Y-%m-%d %H:%M UTC')}",
        f"Category: {group.category} | Currency: {group.currency_code} | Invite Code: {group.invite_code}",
        "",
        "## 1. Executive Summary",
        f"- Total Expenses Recorded: {len(expenses)}",
        f"- Total Group Expenditure: {sym}{balance_data['total_expenses']:.2f}",
        f"- Original Inter-debt Count: {len(orig_txs)}",
        f"- Optimized Settlement Count: {res.optimized_transactions_count}",
        f"- Transactions Eliminated: {res.transactions_saved} ({res.reduction_percentage}%)",
        "",
        "## 2. Participant Balances",
        "| Member | Total Paid | Total Owed | Net Balance | Status |",
        "| :--- | :--- | :--- | :--- | :--- |"
    ]

    for mb in balance_data["member_balances"]:
        sign = "+" if mb["net_balance"] > 0 else ("-" if mb["net_balance"] < 0 else "")
        lines.append(f"| {mb['name']} | {sym}{mb['total_paid']:.2f} | {sym}{mb['total_owed']:.2f} | {sign}{sym}{abs(mb['net_balance']):.2f} | {mb['status'].capitalize()} |")

    lines.extend([
        "",
        "## 3. Recommended Minimal Settlement Plan",
        "Follow these exact payments to zero-out all outstanding balances:"
    ])

    if not res.settlement_plan:
        lines.append("🎉 All accounts are completely settled! No payments required.")
    else:
        for idx, s in enumerate(res.settlement_plan, 1):
            lines.append(f"{idx}. **{s['sender']}** pays **{s['receiver']}** -> **{sym}{s['amount']:.2f}**")

    lines.extend([
        "",
        "=" * 60,
        "Algorithm: Greedy Priority-Queue Matching | Guaranteed Net Zero Conservation"
    ])

    return jsonify({
        "success": True,
        "markdown": "\n".join(lines)
    })


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    try:
        local_ip = socket.gethostbyname(socket.gethostname())
    except OSError:
        local_ip = "127.0.0.1"
    print(f"Cash Flow Minimizer running locally at: http://127.0.0.1:{port}")
    print(f"Share on same Wi-Fi/LAN at:           http://{local_ip}:{port}")
    app.run(host=host, port=port, debug=debug)
