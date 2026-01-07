from flask_sqlalchemy import SQLAlchemy
from datetime import date

db = SQLAlchemy()

# ---------------- USER ----------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)

    # Relationship for expenses the user has added
    expenses_added = db.relationship(
        "Expense",
        backref="added_by_user",
        foreign_keys="Expense.added_by",
        lazy="dynamic"
    )

    # Relationship for expenses the user has paid
    expenses_paid = db.relationship(
        "Expense",
        backref="paid_by_user",
        foreign_keys="Expense.paid_by_id",
        lazy="dynamic"
    )

    # Relationship for investments
    investments = db.relationship("Investment", backref="user", lazy=True)

    # Relationship for inventory contributions
    inventory_items = db.relationship("Inventory", backref="contributor", lazy=True)

    def __repr__(self):
        return f"<User {self.name}>"


# ---------------- PROJECT ----------------
class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text)
    start_date = db.Column(db.Date, default=date.today)

    # Relationships
    expenses = db.relationship("Expense", backref="project", lazy=True)
    incomes = db.relationship("Income", backref="project", lazy=True)

    def __repr__(self):
        return f"<Project {self.name}>"


# ---------------- CATEGORY ----------------
class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)

    expenses = db.relationship("Expense", backref="category", lazy=True)

    def __repr__(self):
        return f"<Category {self.name}>"


# ---------------- EXPENSE ----------------
class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), default="PKR")
    category_id = db.Column(db.Integer, db.ForeignKey("category.id"), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=True)
    payment_mode = db.Column(db.String(50))
    
    paid_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    added_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    expense_date = db.Column(db.Date, default=date.today)
    notes = db.Column(db.Text, nullable=True)
    invoice_file = db.Column(db.String(255))

    def __repr__(self):
        return f"<Expense {self.title} - {self.amount} {self.currency}>"


# ---------------- INCOME ----------------
class Income(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client = db.Column(db.String(100), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=True)
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), default="PKR")
    received_date = db.Column(db.Date, default=date.today)
    notes = db.Column(db.String(255))

    added_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    received_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    def __repr__(self):
        return f"<Income {self.client} - {self.amount} {self.currency}>"


# ---------------- INVESTMENT ----------------
class Investment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), default="PKR")
    invested_date = db.Column(db.Date, default=date.today)
    notes = db.Column(db.String(255))

    def __repr__(self):
        return f"<Investment {self.amount} {self.currency}>"


# ---------------- INVENTORY ----------------
class Inventory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    item_type = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Integer, default=1)
    price_per_unit = db.Column(db.Float, nullable=False)
    total_value = db.Column(db.Float, nullable=False)
    contributed_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    contribution_date = db.Column(db.Date, default=date.today)
    notes = db.Column(db.Text)

    def __repr__(self):
        return f"<Inventory {self.name} - {self.quantity} units>"


# ---------------- SETTLEMENT ----------------
class Settlement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paid_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    received_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.Date, nullable=False)
    notes = db.Column(db.String, nullable=True)

    paid_by = db.relationship("User", foreign_keys=[paid_by_id])
    received_by = db.relationship("User", foreign_keys=[received_by_id])

    def __repr__(self):
        return f"<Settlement {self.amount} from {self.paid_by.name} to {self.received_by.name}>"
