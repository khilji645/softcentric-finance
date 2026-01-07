import os
from datetime import datetime
import io

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, send_file, flash
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from sqlalchemy import func, extract
import pandas as pd

from config import Config
from models import db, User, Expense, Income, Category, Project, Investment, Settlement, Inventory
from auth import login_required
from functools import wraps
from sqlalchemy.orm import aliased

# --------------------
# APP SETUP
# --------------------
app = Flask(__name__)
app.config.from_object(Config)

# For Vercel, secret key from environment
app.secret_key = os.environ.get("SECRET_KEY", "supersecretkey")

# Ensure uploads folder exists
UPLOAD_FOLDER = os.path.join(os.getcwd(), "uploads", "invoices")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

db.init_app(app)

@app.before_first_request
def create_tables():
    db.create_all()

# --------------------
# AUTH ROUTES
# --------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        user = User.query.filter_by(name=username).first()
        if not user:
            return f"User not found: {username}"
        elif not check_password_hash(user.password, password):
            return "Password incorrect"
        else:
            session["user_id"] = user.id
            session["user_name"] = user.name
            session["role"] = user.role
            return redirect("/")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return redirect(url_for("dashboard"))

# --------------------
# ADMIN UTILITIES
# --------------------
def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session or session.get("role") != "admin":
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

@app.route("/admin/users", methods=["GET", "POST"])
@login_required
@admin_required
def manage_users():
    message = ""
    if request.method == "POST":
        name = request.form["name"]
        role = request.form["role"]
        password = request.form["password"]

        if User.query.filter_by(name=name).first():
            message = "User already exists"
        else:
            user = User(
                name=name,
                role=role,
                password=generate_password_hash(password)
            )
            db.session.add(user)
            db.session.commit()
            message = f"User {name} created successfully!"

    users = User.query.all()
    return render_template("admin_users.html", users=users, message=message)
# Edit user
@app.route("/admin/users/edit/<int:user_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    message = ""

    if request.method == "POST":
        user.name = request.form["name"]
        user.role = request.form["role"]
        password = request.form.get("password")
        if password:
            user.password = generate_password_hash(password)
        db.session.commit()
        message = f"User {user.name} updated successfully!"
        return redirect(url_for("manage_users"))

    return render_template("edit_user.html", user=user, message=message)


# Delete user
@app.route("/admin/users/delete/<int:user_id>")
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return redirect(url_for("manage_users"))


@app.route("/change_password", methods=["GET", "POST"])
@login_required
def change_password():
    message = ""
    user = User.query.get(session["user_id"])

    if request.method == "POST":
        old_pass = request.form.get("old_password")
        new_pass = request.form.get("new_password")

        if session.get("role") == "admin" and request.form.get("user_id"):
            user_id = int(request.form.get("user_id"))
            user = User.query.get(user_id)
            user.password = generate_password_hash(new_pass)
            db.session.commit()
            message = f"Password changed for {user.name}"
        else:
            if check_password_hash(user.password, old_pass):
                user.password = generate_password_hash(new_pass)
                db.session.commit()
                message = "Password changed successfully"
            else:
                message = "Old password incorrect"

    return render_template("change_password.html", user=user, message=message)

from datetime import datetime, date

@app.route('/projects', methods=['GET', 'POST'])
def manage_projects():
    project_id = request.form.get('project_id')
    if request.method == 'POST':
        name = request.form['name']
        details = request.form['details']
        start_date_str = request.form['start_date']

        # Convert string to date
        start_date = None
        if start_date_str:
            start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()

        if project_id:  # Update existing
            project = Project.query.get(project_id)
            project.name = name
            project.details = details
            project.start_date = start_date
        else:  # Add new
            project = Project(name=name, details=details, start_date=start_date)
            db.session.add(project)

        db.session.commit()
        return redirect(url_for('manage_projects'))

    projects = Project.query.all()
    project_to_edit = None
    edit_id = request.args.get('edit')
    if edit_id:
        project_to_edit = Project.query.get(edit_id)

    return render_template('manage_projects.html', projects=projects, project_to_edit=project_to_edit)


@app.route('/projects/delete/<int:project_id>')
def delete_project(project_id):
    project = Project.query.get(project_id)
    if project:
        db.session.delete(project)
        db.session.commit()
    return redirect(url_for('manage_projects'))


# --------------------
# DASHBOARD
# --------------------
from flask import render_template, request
from datetime import date
from models import Expense, Income, Investment, User, Project, db

# -------------------- DASHBOARD (Improved) --------------------

@app.route("/dashboard")
@login_required
def dashboard():
    today = date.today()
    # Filters
    selected_month = request.args.get("month", today.month)
    selected_year = int(request.args.get("year", today.year))
    month_filter = None if selected_month == "all" else int(selected_month)

    # ---------------- MONTHLY INCOME ----------------
    income_query = Income.query.filter(
        extract('year', Income.received_date) == selected_year,
        Income.currency == "PKR"
    )
    if month_filter:
        income_query = income_query.filter(extract('month', Income.received_date) == month_filter)
    incomes = income_query.all()
    total_income_pkr = sum(i.amount for i in incomes)

    # ---------------- MONTHLY EXPENSE ----------------
    expense_query = Expense.query.filter(
        extract('year', Expense.expense_date) == selected_year,
        Expense.currency == "PKR"
    )
    if month_filter:
        expense_query = expense_query.filter(extract('month', Expense.expense_date) == month_filter)
    expenses = expense_query.all()
    total_expense_pkr = sum(e.amount for e in expenses)
    net_pkr = total_income_pkr - total_expense_pkr

    # ---------------- PARTNER SUMMARY (ALL-TIME) ----------------
    partners = User.query.all()
    partner_summary = []

    for p in partners:
        # Investment
        investment_total = db.session.query(func.sum(Investment.amount))\
            .filter_by(user_id=p.id, currency="PKR").scalar() or 0
        # Income received
        income_total = db.session.query(func.sum(Income.amount))\
            .filter_by(received_by=p.id, currency="PKR").scalar() or 0
        # Expenses paid
        expense_total = db.session.query(func.sum(Expense.amount))\
            .filter(Expense.paid_by_id == p.id, Expense.currency == "PKR").scalar() or 0
        # Settlements paid
        settlements_paid = db.session.query(func.sum(Settlement.amount))\
            .filter(Settlement.paid_by_id == p.id).scalar() or 0
        # Settlements received
        settlements_received = db.session.query(func.sum(Settlement.amount))\
            .filter(Settlement.received_by_id == p.id).scalar() or 0

        net_total = investment_total + income_total - expense_total - settlements_paid + settlements_received

        partner_summary.append({
            "name": p.name,
            "investment": investment_total,
            "income_pkr": income_total,
            "expense_pkr": expense_total,
            "settlements_paid": settlements_paid,
            "settlements_received": settlements_received,
            "net_pkr": net_total
        })

    # ---------------- OVERALL TOTALS ----------------
    total_investment = db.session.query(func.sum(Investment.amount))\
        .filter_by(currency="PKR").scalar() or 0
    overall_income_pkr = db.session.query(func.sum(Income.amount))\
        .filter_by(currency="PKR").scalar() or 0
    overall_expense_pkr = db.session.query(func.sum(Expense.amount))\
        .filter_by(currency="PKR").scalar() or 0
    overall_settlements_paid = db.session.query(func.sum(Settlement.amount))\
        .scalar() or 0  # total settlements in system

    overall_net_pkr = total_investment + overall_income_pkr - overall_expense_pkr  # still overall net

    # ---------------- MONTH-WISE PARTNER EXPENSE ----------------
    import calendar
    partner_expense_by_month = {}
    months_to_show = range(1, 13) if selected_month == "all" else [int(selected_month)]

    for month in months_to_show:
        month_name = calendar.month_name[month]
        month_expenses = []
        for p in partners:
            total = db.session.query(func.sum(Expense.amount))\
                .filter(
                    Expense.paid_by_id == p.id,
                    extract('month', Expense.expense_date) == month,
                    extract('year', Expense.expense_date) == selected_year,
                    Expense.currency == "PKR"
                ).scalar() or 0
            month_expenses.append({
                "partner": p.name,
                "total_expense": total
            })
        partner_expense_by_month[month_name] = month_expenses

    return render_template(
        "dashboard.html",
        today=today,
        income_entries=incomes,
        total_income_pkr=total_income_pkr,
        total_expense_pkr=total_expense_pkr,
        net_pkr=net_pkr,
        selected_month=selected_month,
        selected_year=selected_year,
        current_year=today.year,
        partner_summary=partner_summary,
        total_investment=total_investment,
        overall_income_pkr=overall_income_pkr,
        overall_expense_pkr=overall_expense_pkr,
        overall_net_pkr=overall_net_pkr,
        partner_expense_by_month=partner_expense_by_month,
        calendar=calendar
    )

from sqlalchemy.orm import aliased

# ================= SETTLEMENT ROUTE =================
@app.route("/settlement", methods=["GET", "POST"])
@login_required
def settlement():
    partners = User.query.all()

    if request.method == "POST":
        paid_by_id = int(request.form.get("payer_id"))
        received_by_id = int(request.form.get("receiver_id"))
        amount = float(request.form.get("amount"))
        date = datetime.strptime(request.form.get("date"), "%Y-%m-%d")
        notes = request.form.get("notes")

        if paid_by_id == received_by_id:
            flash("Payer and Receiver cannot be the same.", "danger")
            return redirect(url_for("settlement"))

        s = Settlement(
            paid_by_id=paid_by_id,
            received_by_id=received_by_id,
            amount=amount,
            date=date,
            notes=notes
        )

        db.session.add(s)
        db.session.commit()
        flash("Settlement recorded successfully.", "success")
        return redirect(url_for("settlement"))

    # Proper aliasing for join
    Payer = aliased(User)
    Receiver = aliased(User)

    settlements = (
        db.session.query(Settlement, Payer.name, Receiver.name)
        .join(Payer, Payer.id == Settlement.paid_by_id)
        .join(Receiver, Receiver.id == Settlement.received_by_id)
        .order_by(Settlement.date.desc())
        .all()
    )

    return render_template(
        "settlement.html",
        partners=partners,
        settlements=settlements,
        settlement_to_edit=None
    )


# ================= EDIT SETTLEMENT =================
@app.route("/settlement/edit/<int:settlement_id>", methods=["GET", "POST"])
@login_required
def edit_settlement(settlement_id):
    s = Settlement.query.get_or_404(settlement_id)
    partners = User.query.all()

    if request.method == "POST":
        s.paid_by_id = int(request.form.get("payer_id"))
        s.received_by_id = int(request.form.get("receiver_id"))
        s.amount = float(request.form.get("amount"))
        s.date = datetime.strptime(request.form.get("date"), "%Y-%m-%d")
        s.notes = request.form.get("notes")

        if s.paid_by_id == s.received_by_id:
            flash("Payer and Receiver cannot be the same.", "danger")
            return redirect(url_for("edit_settlement", settlement_id=settlement_id))

        db.session.commit()
        flash("Settlement updated successfully.", "success")
        return redirect(url_for("settlement"))

    # Proper aliasing for join to show table
    Payer = aliased(User)
    Receiver = aliased(User)
    settlements = (
        db.session.query(Settlement, Payer.name, Receiver.name)
        .join(Payer, Payer.id == Settlement.paid_by_id)
        .join(Receiver, Receiver.id == Settlement.received_by_id)
        .order_by(Settlement.date.desc())
        .all()
    )

    return render_template(
        "settlement.html",
        partners=partners,
        settlements=settlements,
        settlement_to_edit=s
    )


# ================= DELETE SETTLEMENT =================
@app.route("/settlement/delete/<int:settlement_id>", methods=["POST"])
@login_required
def delete_settlement(settlement_id):
    s = Settlement.query.get_or_404(settlement_id)
    db.session.delete(s)
    db.session.commit()
    flash("Settlement deleted successfully.", "success")
    return redirect(url_for("settlement"))


#--------------------inventory---------------------------


@app.route('/inventory', methods=['GET', 'POST'])
def inventory():
    edit_id = request.args.get('edit')
    item_to_edit = Inventory.query.get(edit_id) if edit_id else None

    if request.method == 'POST':
        item_id = request.form.get('item_id')

        name = request.form['name']
        item_type = request.form['item_type']
        quantity = int(request.form['quantity'])
        price_per_unit = float(request.form['price_per_unit'])
        notes = request.form.get('notes', '')

        contribution_date = datetime.strptime(
            request.form['contribution_date'], "%Y-%m-%d"
        ).date()

        # contributed_by is OPTIONAL
        contributed_by_raw = request.form.get('contributed_by')
        contributed_by = int(contributed_by_raw) if contributed_by_raw else None

        total_value = quantity * price_per_unit

        if item_id:
            # UPDATE
            item = Inventory.query.get_or_404(item_id)
            item.name = name
            item.item_type = item_type
            item.quantity = quantity
            item.price_per_unit = price_per_unit
            item.total_value = total_value
            item.contributed_by = contributed_by
            item.contribution_date = contribution_date
            item.notes = notes
        else:
            # CREATE
            item = Inventory(
                name=name,
                item_type=item_type,
                quantity=quantity,
                price_per_unit=price_per_unit,
                total_value=total_value,
                contributed_by=contributed_by,
                contribution_date=contribution_date,
                notes=notes
            )
            db.session.add(item)

        db.session.commit()
        return redirect(url_for('inventory'))

    # ================= GET REQUEST =================
    items = Inventory.query.order_by(
        Inventory.contribution_date.desc()
    ).all()

    users = User.query.all()

    # ✅ Calculate total inventory value in backend
    total_inventory_value = (
        db.session.query(
            db.func.coalesce(db.func.sum(Inventory.total_value), 0)
        ).scalar()
    )

    return render_template(
        'inventory.html',
        items=items,
        users=users,
        item_to_edit=item_to_edit,
        total_inventory_value=total_inventory_value
    )

@app.route('/inventory/delete/<int:item_id>', methods=['GET', 'POST'])
def delete_inventory(item_id):
    item = Inventory.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    return redirect(url_for('inventory'))


# --------------------
# ADD / EDIT EXPENSE
# --------------------


@app.route("/expense/add", methods=["GET", "POST"])
@login_required
def add_expense():
    users = User.query.all()
    today = datetime.today()
    month = request.args.get("month", today.month, type=int)
    year = request.args.get("year", today.year, type=int)

    if request.method == "POST":
        expense_id = request.form.get("expense_id")
        file = request.files.get("invoice")
        filename = None
        if file and file.filename:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

        if expense_id:
            expense = Expense.query.get_or_404(expense_id)
        else:
            expense = Expense(added_by=session["user_id"])

        # Basic expense data
        expense.title = request.form["title"]
        expense.amount = float(request.form["amount"])
        expense.currency = request.form.get("currency", "PKR")
        expense.category_id = int(request.form["category"])
        expense.project_id = request.form.get("project") or None
        expense.payment_mode = request.form.get("payment_mode")

        # Paid by (foreign key)
        paid_by_id = request.form.get("paid_by_id")
        expense.paid_by_id = int(paid_by_id) if paid_by_id else None

        expense.expense_date = datetime.strptime(request.form["date"], "%Y-%m-%d")
        expense.notes = request.form.get("notes")

        if filename:
            expense.invoice_file = filename

        db.session.add(expense)
        db.session.commit()
        return redirect(url_for("add_expense", month=month, year=year))

    # ------------------- GET: filter expenses for month -------------------
    expenses = Expense.query.filter(
        extract("month", Expense.expense_date) == month,
        extract("year", Expense.expense_date) == year
    ).order_by(Expense.expense_date.desc()).all()

    # ------------------- Total expense for month -------------------
    total_expense_month = sum(e.amount for e in expenses)

    # ------------------- Partner-wise monthly expense -------------------
    partners = User.query.all()
    partner_summary = []
    for p in partners:
        expense_total = sum(e.amount for e in expenses if e.paid_by_id == p.id)
        partner_summary.append({
            "id": p.id,
            "name": p.name,
            "expense_pkr_month": expense_total
        })

    return render_template(
        "add_expense.html",
        expense=None,
        expenses=expenses,
        categories=Category.query.all(),
        projects=Project.query.all(),
        users=users,
        month=month,
        year=year,
        datetime=datetime,
        total_expense_month=total_expense_month,
        partner_summary=partner_summary
    )


@app.route("/expense/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_expense(id):
    expense = Expense.query.get_or_404(id)
    users = User.query.all()
    month = expense.expense_date.month
    year = expense.expense_date.year

    if request.method == "POST":
        expense.title = request.form["title"]
        expense.amount = float(request.form["amount"])
        expense.currency = request.form.get("currency", "PKR")
        expense.category_id = int(request.form["category"])
        expense.project_id = request.form.get("project") or None
        expense.payment_mode = request.form.get("payment_mode")

        # Paid by
        paid_by_id = request.form.get("paid_by_id")
        expense.paid_by_id = int(paid_by_id) if paid_by_id else None

        expense.expense_date = datetime.strptime(request.form["date"], "%Y-%m-%d")
        expense.notes = request.form.get("notes")

        file = request.files.get("invoice")
        if file and file.filename:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            expense.invoice_file = filename

        db.session.commit()
        return redirect(url_for("add_expense", month=month, year=year))

    # ------------------- GET: list expenses for same month -------------------
    expenses = Expense.query.filter(
        extract("month", Expense.expense_date) == month,
        extract("year", Expense.expense_date) == year
    ).order_by(Expense.expense_date.desc()).all()

    # Total expense & partner summary
    total_expense_month = sum(e.amount for e in expenses)
    partners = User.query.all()
    partner_summary = []
    for p in partners:
        expense_total = sum(e.amount for e in expenses if e.paid_by_id == p.id)
        partner_summary.append({
            "id": p.id,
            "name": p.name,
            "expense_pkr_month": expense_total
        })

    return render_template(
        "add_expense.html",
        expense=expense,
        expenses=expenses,
        categories=Category.query.all(),
        projects=Project.query.all(),
        users=users,
        month=month,
        year=year,
        datetime=datetime,
        total_expense_month=total_expense_month,
        partner_summary=partner_summary
    )


@app.route("/expense/delete/<int:id>", methods=["POST", "GET"])
@login_required
def delete_expense(id):
    expense = Expense.query.get_or_404(id)
    month = expense.expense_date.month
    year = expense.expense_date.year
    db.session.delete(expense)
    db.session.commit()
    return redirect(url_for("add_expense", month=month, year=year))




# --------------------
# ADD / EDIT INCOME
# --------------------
from calendar import month_abbr
from sqlalchemy import extract, func

@app.route('/income', methods=['GET', 'POST'])
def add_income():
    edit_id = request.args.get('edit')
    income_to_edit = Income.query.get(edit_id) if edit_id else None

    if request.method == 'POST':
        income_id = request.form.get('income_id')
        client = request.form['client']
        amount = float(request.form['amount'])
        project_id = request.form.get('project') or None
        received_by = int(request.form['received_by'])
        received_date_str = request.form['received_date']
        notes = request.form.get('notes', '')

        received_date = datetime.strptime(received_date_str, "%Y-%m-%d").date()

        if income_id:  # Update existing
            income = Income.query.get_or_404(income_id)
            income.client = client
            income.amount = amount
            income.project_id = project_id
            income.received_by = received_by
            income.received_date = received_date
            income.notes = notes
        else:  # Add new
            income = Income(
                client=client,
                amount=amount,
                project_id=project_id,
                received_by=received_by,
                received_date=received_date,
                notes=notes,
                added_by=session['user_id']
            )
            db.session.add(income)

        db.session.commit()
        return redirect(url_for('add_income'))

    # ================= MONTH FILTER =================
    month = int(request.args.get('month', datetime.utcnow().month))
    year = int(request.args.get('year', datetime.utcnow().year))

    incomes = Income.query.filter(
        extract('month', Income.received_date) == month,
        extract('year', Income.received_date) == year
    ).order_by(Income.received_date.desc()).all()

    projects = Project.query.all()
    users = User.query.all()

    # ================= MONTH-WISE SUMMARY =================
    # Calculate total income for each month of the selected year
    month_totals = (
        db.session.query(
            extract('month', Income.received_date).label('month'),
            func.sum(Income.amount).label('total')
        )
        .filter(extract('year', Income.received_date) == year)
        .group_by('month')
        .all()
    )

    # Convert to dictionary with abbreviated month names
    month_summary = {month_abbr[int(m[0])]: float(m[1]) for m in month_totals}

    # Ensure all months are present (even if zero)
    for i in range(1, 13):
        month_name = month_abbr[i]
        if month_name not in month_summary:
            month_summary[month_name] = 0.0

    return render_template(
        'add_income.html',
        incomes=incomes,
        projects=projects,
        users=users,
        income_to_edit=income_to_edit,
        month=month,
        year=year,
        month_summary=month_summary
    )



# --------------------
# EDIT INCOME (DIRECT ROUTE)
# --------------------
@app.route("/income/edit/<int:id>", methods=["GET", "POST"])
def edit_income(id):
    income = Income.query.get_or_404(id)

    if request.method == "POST":
        income.client = request.form.get("client")
        income.project_id = request.form.get("project") or None
        income.amount = float(request.form.get("amount"))
        income.currency = request.form.get("currency")
        income.received_by = int(request.form.get("received_by"))
        income.received_date = datetime.strptime(request.form.get("received_date"), "%Y-%m-%d").date()
        income.notes = request.form.get("notes")

        db.session.commit()
        flash("Income updated successfully.")
        return redirect(url_for("add_income"))

    return render_template(
        "add_income.html",
        income_to_edit=income,
        incomes=[],  # No list needed on direct edit
        projects=Project.query.all(),
        users=User.query.all()  # Pass users for dropdown
    )


# --------------------
# DELETE INCOME
# --------------------
@app.route('/income/delete/<int:income_id>')
def delete_income(income_id):
    income = Income.query.get_or_404(income_id)
    db.session.delete(income)
    db.session.commit()
    return redirect(url_for('add_income'))



# --------------------
# REPORTS
# --------------------
@app.route("/reports")
@login_required
def reports():
    today = datetime.today().date()
    users = User.query.all()
    user_summary = []

    total_income_pkr = 0
    total_expense_pkr = 0
    total_net_pkr = 0

    # ----------------- User-wise summary -----------------
    for u in users:
        # Income based on 'received_by' foreign key
        income_pkr = db.session.query(func.sum(Income.amount))\
            .filter(
                Income.received_by == u.id,
                Income.currency == "PKR"
            ).scalar() or 0

        # Expense based on 'paid_by_id' foreign key
        expense_pkr = db.session.query(func.sum(Expense.amount))\
            .filter(
                Expense.paid_by_id == u.id,
                Expense.currency == "PKR"
            ).scalar() or 0

        net_pkr = income_pkr - expense_pkr

        user_summary.append({
            "name": u.name,
            "income_pkr": income_pkr,
            "expense_pkr": expense_pkr,
            "net_pkr": net_pkr
        })

        total_income_pkr += income_pkr
        total_expense_pkr += expense_pkr
        total_net_pkr += net_pkr

    # ----------------- Category-wise summary -----------------
    category_summary = {}
    misc_breakdown = {}

    category_total_pkr = 0
    misc_total_pkr = 0

    expenses = Expense.query.all()
    for e in expenses:
        category = e.category.name if e.category else "Uncategorized"
        currency = e.currency.upper()

        if category not in category_summary:
            category_summary[category] = {"USD": 0, "PKR": 0}

        if currency == "PKR":
            category_summary[category]["PKR"] += e.amount
            category_total_pkr += e.amount
        else:
            category_summary[category]["USD"] += e.amount

        # Miscellaneous detailed breakdown
        if category.lower() == "miscellaneous":
            title_key = e.title.strip()
            if title_key not in misc_breakdown:
                misc_breakdown[title_key] = {"USD": 0, "PKR": 0}
            if currency == "PKR":
                misc_breakdown[title_key]["PKR"] += e.amount
                misc_total_pkr += e.amount
            else:
                misc_breakdown[title_key]["USD"] += e.amount

    return render_template(
        "reports.html",
        today=today,
        user_summary=user_summary,
        category_summary=category_summary,
        misc_breakdown=misc_breakdown,
        # Totals for template
        total_income_pkr=total_income_pkr,
        total_expense_pkr=total_expense_pkr,
        total_net_pkr=total_net_pkr,
        category_total_pkr=category_total_pkr,
        misc_total_pkr=misc_total_pkr
    )




# --------------------
# EXPORT EXCEL
# --------------------
@app.route("/export/excel")
@login_required
def export_excel():
    rows = []

    for e in Expense.query.join(User).all():
        rows.append({
            "Date": e.expense_date,
            "Type": "Expense",
            "Title / Client": e.title,
            "Project": e.project.name if e.project else "",
            "Category": e.category.name if e.category else "",
            "Amount": e.amount,
            "Currency": e.currency,
            "Partner": e.user.name,
            "Notes": e.notes
        })

    for i in Income.query.join(User).all():
        rows.append({
            "Date": i.received_date,
            "Type": "Income",
            "Title / Client": i.client,
            "Project": i.project.name if i.project else "",
            "Category": "",
            "Amount": i.amount,
            "Currency": i.currency,
            "Partner": i.user.name,
            "Notes": i.notes
        })

    df = pd.DataFrame(rows).sort_values("Date")
    output = io.BytesIO()
    df.to_excel(output, index=False)
    output.seek(0)

    return send_file(
        output,
        download_name="softcenteric_finance.xlsx",
        as_attachment=True
    )

