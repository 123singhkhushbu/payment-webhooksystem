"""
Application configuration.

Settings are read from environment variables so the same code can run
against SQLite (local/dev/tests) or PostgreSQL (production) without
any code changes -- only the DATABASE_URL needs to change.
"""
import os


class Settings:
    # Shared secret used to validate webhook signatures (simulated HMAC auth).
    WEBHOOK_SECRET: str = os.getenv("WEBHOOK_SECRET", "test_secret")

    # SQLite by default so the project runs with zero external setup.
    # For PostgreSQL, set e.g.:
    #   postgresql://user:password@localhost:5432/payments_db
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./payments.db")


settings = Settings()
