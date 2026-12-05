"""Settings read from environment variables, with safe defaults for local development."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("LMS_DATABASE_URL", "sqlite:///./lms.db")
    jwt_secret: str = os.getenv("LMS_JWT_SECRET", "dev-only-secret-change-me-0123456789abcdef")
    token_minutes: int = int(os.getenv("LMS_TOKEN_MINUTES", "60"))
    admin_email: str = os.getenv("LMS_ADMIN_EMAIL", "librarian@library.local")
    admin_password: str = os.getenv("LMS_ADMIN_PASSWORD", "Librarian123!")
