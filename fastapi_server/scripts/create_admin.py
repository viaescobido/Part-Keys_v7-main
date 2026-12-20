"""Create the first admin from ADMIN_* in .env:   python -m scripts.create_admin"""
import os

from dotenv import load_dotenv

load_dotenv()
from app.db import transaction  # noqa: E402
from app.security import hash_password  # noqa: E402


def create_admin() -> str:
    name = os.environ.get("ADMIN_NAME", "Admin One")
    email = os.environ["ADMIN_EMAIL"].lower()
    password = os.environ["ADMIN_PASSWORD"]
    if len(password) < 8:
        raise SystemExit("ADMIN_PASSWORD must be at least 8 characters.")
    with transaction() as cur:
        cur.execute("INSERT INTO users (full_name, email, password_hash, role) VALUES (%s, %s, %s, 'admin') "
                    "ON CONFLICT (email) DO NOTHING RETURNING user_id", (name, email, hash_password(password)))
        created = cur.fetchone()
    return f"Admin created: {email}" if created else f"Admin already exists: {email}"


if __name__ == "__main__":
    print(create_admin())
