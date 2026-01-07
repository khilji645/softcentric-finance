from models import db, User
from api.index import app  # your main Flask app
from werkzeug.security import generate_password_hash

with app.app_context():
    users = [
        {"name": "admin", "role": "admin", "password": "admin123"},
        # Add other default users here if needed
    ]

    for u in users:
        if not User.query.filter_by(name=u["name"]).first():
            db.session.add(User(
                name=u["name"],
                role=u["role"],
                password=generate_password_hash(u["password"])
            ))

    db.session.commit()
    print("Seeded admin and partners successfully!")
