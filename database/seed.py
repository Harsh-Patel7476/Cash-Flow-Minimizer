"""
Seed script to initialize and populate the SQLite database with realistic fintech demo data.
"""

from datetime import datetime, timedelta
from database.models import (
    db, User, Group, GroupMember, Category, Expense,
    ExpensePayer, ExpenseSplit, Settlement, ActivityLog, to_cents
)

CATEGORIES = [
    {"name": "Food", "icon": "utensils"},
    {"name": "Travel", "icon": "plane"},
    {"name": "Accommodation", "icon": "hotel"},
    {"name": "Shopping", "icon": "shopping-bag"},
    {"name": "Entertainment", "icon": "film"},
    {"name": "Utilities", "icon": "bolt"},
    {"name": "Transportation", "icon": "car"},
    {"name": "Other", "icon": "tag"}
]

USERS = [
    {"name": "Alice Johnson", "email": "alice@example.com", "currency": "USD"},
    {"name": "Bob Smith", "email": "bob@example.com", "currency": "USD"},
    {"name": "Charlie Brown", "email": "charlie@example.com", "currency": "USD"},
    {"name": "Diana Prince", "email": "diana@example.com", "currency": "USD"},
    {"name": "Ethan Hunt", "email": "ethan@example.com", "currency": "USD"}
]


def seed_database(app):
    with app.app_context():
        db.create_all()

        # Check if already seeded
        if User.query.first():
            print("Database already contains data. Skipping seed.")
            return

        print("Seeding initial database...")

        # 1. Categories
        for cat in CATEGORIES:
            db.session.add(Category(name=cat["name"], icon=cat["icon"]))

        # 2. Users
        created_users = {}
        for u in USERS:
            user = User(
                name=u["name"],
                email=u["email"],
                currency_code=u["currency"],
                avatar_url=f"https://api.dicebear.com/7.x/initials/svg?seed={u['name']}"
            )
            user.set_password("password123")
            db.session.add(user)
            created_users[u["name"]] = user

        db.session.commit()

        # 3. Group 1: Goa Vacation Trip (5 members)
        u_alice = created_users["Alice Johnson"]
        u_bob = created_users["Bob Smith"]
        u_charlie = created_users["Charlie Brown"]
        u_diana = created_users["Diana Prince"]
        u_ethan = created_users["Ethan Hunt"]

        group_goa = Group(
            name="Goa Vacation Trip",
            description="5 friends sharing flights, Airbnb, beach dinners, and water sports.",
            category="Trip",
            currency_code="USD",
            created_by_user_id=u_alice.id
        )
        db.session.add(group_goa)
        db.session.commit()

        # Add Members
        for idx, u in enumerate([u_alice, u_bob, u_charlie, u_diana, u_ethan]):
            role = "admin" if idx == 0 else "member"
            db.session.add(GroupMember(group_id=group_goa.id, user_id=u.id, role=role))

        db.session.commit()

        # Expenses for Goa Trip
        now = datetime.utcnow()

        # Expense 1: Airbnb Villa ($500.00) - Multi-Payer (Alice paid $300, Bob paid $200), split equally among all 5 ($100 each)
        exp1 = Expense(
            group_id=group_goa.id,
            title="Beach Villa Airbnb Rental",
            amount_cents=to_cents(500.00),
            currency="USD",
            category="Accommodation",
            date=now - timedelta(days=4),
            notes="3-night stay at Candolim Villa with pool",
            split_type="equal",
            created_by_user_id=u_alice.id
        )
        db.session.add(exp1)
        db.session.commit()

        # Payers
        db.session.add(ExpensePayer(expense_id=exp1.id, user_id=u_alice.id, amount_paid_cents=to_cents(300.00)))
        db.session.add(ExpensePayer(expense_id=exp1.id, user_id=u_bob.id, amount_paid_cents=to_cents(200.00)))

        # Splits ($100 each for all 5)
        for u in [u_alice, u_bob, u_charlie, u_diana, u_ethan]:
            db.session.add(ExpenseSplit(expense_id=exp1.id, user_id=u.id, owed_amount_cents=to_cents(100.00)))

        # Expense 2: Seafood Dinner & Drinks ($180.00) - Paid by Charlie, split among Alice, Bob, Charlie, Diana ($45 each)
        exp2 = Expense(
            group_id=group_goa.id,
            title="Fisherman's Wharf Seafood Dinner",
            amount_cents=to_cents(180.00),
            currency="USD",
            category="Food",
            date=now - timedelta(days=3),
            notes="Prawns, grilled fish, cocktails",
            split_type="equal",
            created_by_user_id=u_charlie.id
        )
        db.session.add(exp2)
        db.session.commit()

        db.session.add(ExpensePayer(expense_id=exp2.id, user_id=u_charlie.id, amount_paid_cents=to_cents(180.00)))
        for u in [u_alice, u_bob, u_charlie, u_diana]:
            db.session.add(ExpenseSplit(expense_id=exp2.id, user_id=u.id, owed_amount_cents=to_cents(45.00)))

        # Expense 3: Scuba Diving & Water Sports ($240.00) - Paid by Diana, split between Bob, Diana, Ethan ($80 each)
        exp3 = Expense(
            group_id=group_goa.id,
            title="Scuba Diving & Jet Ski",
            amount_cents=to_cents(240.00),
            currency="USD",
            category="Entertainment",
            date=now - timedelta(days=2),
            notes="Grand Island scuba package",
            split_type="equal",
            created_by_user_id=u_diana.id
        )
        db.session.add(exp3)
        db.session.commit()

        db.session.add(ExpensePayer(expense_id=exp3.id, user_id=u_diana.id, amount_paid_cents=to_cents(240.00)))
        for u in [u_bob, u_diana, u_ethan]:
            db.session.add(ExpenseSplit(expense_id=exp3.id, user_id=u.id, owed_amount_cents=to_cents(80.00)))

        # Expense 4: Car Rental & Fuel ($150.00) - Paid by Ethan, split among all 5 ($30 each)
        exp4 = Expense(
            group_id=group_goa.id,
            title="SUV Rental & Diesel",
            amount_cents=to_cents(150.00),
            currency="USD",
            category="Transportation",
            date=now - timedelta(days=1),
            notes="Self-drive SUV for 4 days",
            split_type="equal",
            created_by_user_id=u_ethan.id
        )
        db.session.add(exp4)
        db.session.commit()

        db.session.add(ExpensePayer(expense_id=exp4.id, user_id=u_ethan.id, amount_paid_cents=to_cents(150.00)))
        for u in [u_alice, u_bob, u_charlie, u_diana, u_ethan]:
            db.session.add(ExpenseSplit(expense_id=exp4.id, user_id=u.id, owed_amount_cents=to_cents(30.00)))

        # Activity Logs
        db.session.add(ActivityLog(group_id=group_goa.id, user_id=u_alice.id, action="created_expense", details="Added 'Beach Villa Airbnb Rental' ($500.00)"))
        db.session.add(ActivityLog(group_id=group_goa.id, user_id=u_charlie.id, action="created_expense", details="Added 'Fisherman's Wharf Seafood Dinner' ($180.00)"))
        db.session.add(ActivityLog(group_id=group_goa.id, user_id=u_diana.id, action="created_expense", details="Added 'Scuba Diving & Jet Ski' ($240.00)"))
        db.session.add(ActivityLog(group_id=group_goa.id, user_id=u_ethan.id, action="created_expense", details="Added 'SUV Rental & Diesel' ($150.00)"))

        # 4. Group 2: Flat 402 Roommates
        group_flat = Group(
            name="Flat 402 Roommates",
            description="Monthly shared utility bills, groceries, and domestic supplies.",
            category="Home",
            currency_code="USD",
            created_by_user_id=u_alice.id
        )
        db.session.add(group_flat)
        db.session.commit()

        for u in [u_alice, u_bob, u_charlie, u_diana]:
            db.session.add(GroupMember(group_id=group_flat.id, user_id=u.id, role="member"))

        # Recurring Expense: Gigabit Wi-Fi ($80.00) - Paid by Bob, split equally among all 4 ($20 each)
        exp_wifi = Expense(
            group_id=group_flat.id,
            title="Gigabit Fiber Internet",
            amount_cents=to_cents(80.00),
            currency="USD",
            category="Utilities",
            date=now - timedelta(days=10),
            split_type="equal",
            is_recurring=True,
            recurrence_interval="monthly",
            created_by_user_id=u_bob.id
        )
        db.session.add(exp_wifi)
        db.session.commit()

        db.session.add(ExpensePayer(expense_id=exp_wifi.id, user_id=u_bob.id, amount_paid_cents=to_cents(80.00)))
        for u in [u_alice, u_bob, u_charlie, u_diana]:
            db.session.add(ExpenseSplit(expense_id=exp_wifi.id, user_id=u.id, owed_amount_cents=to_cents(20.00)))

        db.session.commit()
        print("Database successfully seeded with realistic groups, users, and multi-payer expenses!")

