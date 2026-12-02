"""
Demo seeding has been intentionally disabled for production readiness.
All new accounts start with a clean, empty workspace.
"""
from backend.database import init_db


def reset_to_clean_database():
    """Initializes the database schema with zero demo or fabricated records."""
    init_db()


if __name__ == "__main__":
    reset_to_clean_database()
    print("Clean database schema initialized (0 demo records).")
