import os
from dotenv import load_dotenv

# Load environment variables from .env if present (local development)
load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    # Secret key from environment (fallback for local dev)
    SECRET_KEY = os.getenv("SECRET_KEY", "softcenteric-secret-key")

    # Database URL: environment variable (Vercel Postgres, SQLite fallback)
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(BASE_DIR, "database.sqlite3")
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Upload folder: environment variable fallback, otherwise default local path
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads", "invoices"))

    # Optional: debug mode from environment
    DEBUG = os.getenv("FLASK_DEBUG", "False").lower() in ["true", "1", "yes"]
