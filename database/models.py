"""
Database Models for Cash Flow Minimizer Platform.
Built with Flask-SQLAlchemy, using integer-cent precision for all financial values.
"""

from datetime import datetime, timezone
import secrets
from typing import Any, TYPE_CHECKING
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def utc_now() -> datetime:
    """Return current UTC timestamp (naive UTC for SQLite compatibility)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_invite_code() -> str:
    """Generate a short, shareable group invite code."""
    return f"CFM-{secrets.token_hex(3).upper()}"


def to_cents(amount: float) -> int:
    """Convert float currency to integer cents."""
    return int(round(float(amount) * 100))


def from_cents(cents: int) -> float:
    """Convert integer cents to float currency."""
    return round(cents / 100.0, 2)


class _TypedModel:
    """Provides static type-checkers (Pylance/Pyright) with SQLAlchemy declarative kwargs support."""
    if TYPE_CHECKING:
        def __init__(self, **kwargs: Any) -> None: ...


class User(_TypedModel, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    currency_code = db.Column(db.String(10), default="USD", nullable=False)
    avatar_url = db.Column(db.String(255), default="")
    is_guest = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utc_now)

    # Relationships
    group_memberships = db.relationship("GroupMember", back_populates="user", cascade="all, delete-orphan")
    expenses_created = db.relationship("Expense", back_populates="creator")
    payments_made = db.relationship("ExpensePayer", back_populates="user")
    expense_splits = db.relationship("ExpenseSplit", back_populates="user")
    notifications = db.relationship("Notification", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "currency_code": self.currency_code,
            "avatar_url": self.avatar_url,
            "is_guest": bool(self.is_guest),
            "created_at": self.created_at.isoformat()
        }


class Group(_TypedModel, db.Model):
    __tablename__ = "groups"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), default="")
    category = db.Column(db.String(50), default="Trip")  # Trip, Home, Office, Friends
    currency_code = db.Column(db.String(10), default="USD")
    invite_code = db.Column(db.String(20), unique=True, default=generate_invite_code, index=True)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    # Relationships
    members = db.relationship("GroupMember", back_populates="group", cascade="all, delete-orphan")
    expenses = db.relationship("Expense", back_populates="group", cascade="all, delete-orphan")
    settlements = db.relationship("Settlement", back_populates="group", cascade="all, delete-orphan")
    activity_logs = db.relationship("ActivityLog", back_populates="group", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "currency_code": self.currency_code,
            "invite_code": self.invite_code or "",
            "created_by_user_id": self.created_by_user_id,
            "members_count": len(self.members),
            "created_at": self.created_at.isoformat()
        }


class GroupMember(_TypedModel, db.Model):
    __tablename__ = "group_members"

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    role = db.Column(db.String(20), default="member")  # admin, member
    joined_at = db.Column(db.DateTime, default=utc_now)

    group = db.relationship("Group", back_populates="members")
    user = db.relationship("User", back_populates="group_memberships")

    __table_args__ = (db.UniqueConstraint("group_id", "user_id", name="_group_user_uc"),)

    def to_dict(self):
        return {
            "id": self.id,
            "group_id": self.group_id,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else "Unknown",
            "user_email": self.user.email if self.user else "",
            "role": self.role,
            "joined_at": self.joined_at.isoformat()
        }


class Category(_TypedModel, db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    icon = db.Column(db.String(50), default="tag")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "icon": self.icon
        }


class Expense(_TypedModel, db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(10), default="USD")
    category = db.Column(db.String(50), default="Other")
    date = db.Column(db.DateTime, default=utc_now, nullable=False)
    notes = db.Column(db.Text, default="")
    receipt_url = db.Column(db.String(255), default="")
    split_type = db.Column(db.String(20), default="equal")  # equal, exact, percentage, shares
    is_recurring = db.Column(db.Boolean, default=False)
    recurrence_interval = db.Column(db.String(20), default="none")  # none, weekly, monthly
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)

    # Relationships
    group = db.relationship("Group", back_populates="expenses")
    creator = db.relationship("User", back_populates="expenses_created")
    payers = db.relationship("ExpensePayer", back_populates="expense", cascade="all, delete-orphan")
    splits = db.relationship("ExpenseSplit", back_populates="expense", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "group_id": self.group_id,
            "title": self.title,
            "amount": from_cents(self.amount_cents),
            "amount_cents": self.amount_cents,
            "currency": self.currency,
            "category": self.category,
            "date": self.date.strftime("%Y-%m-%d"),
            "notes": self.notes,
            "receipt_url": self.receipt_url,
            "split_type": self.split_type,
            "is_recurring": self.is_recurring,
            "recurrence_interval": self.recurrence_interval,
            "created_by": self.creator.name if self.creator else "Unknown",
            "created_by_user_id": self.created_by_user_id,
            "payers": [p.to_dict() for p in self.payers],
            "splits": [s.to_dict() for s in self.splits],
            "created_at": self.created_at.isoformat()
        }


class ExpensePayer(_TypedModel, db.Model):
    """Tracks which user paid what amount for an expense (supports multi-payer)."""
    __tablename__ = "expense_payers"

    id = db.Column(db.Integer, primary_key=True)
    expense_id = db.Column(db.Integer, db.ForeignKey("expenses.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    amount_paid_cents = db.Column(db.Integer, nullable=False)

    expense = db.relationship("Expense", back_populates="payers")
    user = db.relationship("User", back_populates="payments_made")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else "Unknown",
            "amount_paid": from_cents(self.amount_paid_cents),
            "amount_paid_cents": self.amount_paid_cents
        }


class ExpenseSplit(_TypedModel, db.Model):
    """Tracks how much each participant owes for an expense."""
    __tablename__ = "expense_splits"

    id = db.Column(db.Integer, primary_key=True)
    expense_id = db.Column(db.Integer, db.ForeignKey("expenses.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    owed_amount_cents = db.Column(db.Integer, nullable=False)
    percentage = db.Column(db.Float, default=0.0)
    shares = db.Column(db.Float, default=1.0)

    expense = db.relationship("Expense", back_populates="splits")
    user = db.relationship("User", back_populates="expense_splits")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else "Unknown",
            "owed_amount": from_cents(self.owed_amount_cents),
            "owed_amount_cents": self.owed_amount_cents,
            "percentage": self.percentage,
            "shares": self.shares
        }


class Settlement(_TypedModel, db.Model):
    """
    Tracks settlements between group members.
    status = 'suggested' (proposed by algorithm) or 'completed' (actually paid).
    """
    __tablename__ = "settlements"

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False, index=True)
    payer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    algorithm_used = db.Column(db.String(50), default="greedy_heap")  # greedy_heap, multiset, exact_dp, manual
    status = db.Column(db.String(20), default="suggested")  # suggested, completed
    settled_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, default=utc_now)

    group = db.relationship("Group", back_populates="settlements")
    payer = db.relationship("User", foreign_keys=[payer_id])
    receiver = db.relationship("User", foreign_keys=[receiver_id])

    def to_dict(self):
        return {
            "id": self.id,
            "group_id": self.group_id,
            "payer_id": self.payer_id,
            "payer_name": self.payer.name if self.payer else "Unknown",
            "receiver_id": self.receiver_id,
            "receiver_name": self.receiver.name if self.receiver else "Unknown",
            "amount": from_cents(self.amount_cents),
            "amount_cents": self.amount_cents,
            "algorithm_used": self.algorithm_used,
            "status": self.status,
            "settled_at": self.settled_at.strftime("%Y-%m-%d %H:%M") if self.settled_at else None,
            "notes": self.notes,
            "created_at": self.created_at.isoformat()
        }


class ActivityLog(_TypedModel, db.Model):
    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    action = db.Column(db.String(50), nullable=False)
    details = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)

    group = db.relationship("Group", back_populates="activity_logs")
    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "group_id": self.group_id,
            "user_name": self.user.name if self.user else "System",
            "action": self.action,
            "details": self.details,
            "created_at": self.created_at.strftime("%b %d, %Y %I:%M %p")
        }


class Notification(_TypedModel, db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(100), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utc_now)

    user = db.relationship("User", back_populates="notifications")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "is_read": self.is_read,
            "created_at": self.created_at.strftime("%b %d, %I:%M %p")
        }


def ensure_schema_columns():
    """Safely add new columns to existing SQLite tables and backfill invite codes."""
    user_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(users)")).fetchall()}
    if "is_guest" not in user_cols:
        db.session.execute(text("ALTER TABLE users ADD COLUMN is_guest BOOLEAN DEFAULT 0"))
        db.session.commit()

    group_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(groups)")).fetchall()}
    if "invite_code" not in group_cols:
        db.session.execute(text("ALTER TABLE groups ADD COLUMN invite_code VARCHAR(20)"))
        db.session.commit()

    # Backfill invite codes for any existing groups without one
    groups_missing_code = Group.query.filter((Group.invite_code == None) | (Group.invite_code == "")).all()
    if groups_missing_code:
        for g in groups_missing_code:
            g.invite_code = generate_invite_code()
        db.session.commit()

