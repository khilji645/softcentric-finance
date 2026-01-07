from api.index import app, db
from models import Category

# ------------------ Categories to Seed ------------------
categories = [
    "Software Tools",
    "Marketing",
    "Salaries",
    "Office Supplies",
    "Miscellaneous"
]

# ------------------ Seed Categories ------------------
with app.app_context():
    for name in categories:
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name))
    db.session.commit()
    print("Seeded categories successfully!")
