"""Create the admin user. Idempotent. Usage: python -m app.seed"""

import logging
import sys

from app.common.logging import setup_logging
from app.dependencies import database, settings
from app.services import get_user_by_email, register_user

logger = logging.getLogger("seed")


def main() -> int:
    setup_logging(settings.service_name, settings.log_level)
    if not settings.admin_email or not settings.admin_password:
        logger.error("ADMIN_EMAIL and ADMIN_PASSWORD must be set to seed the admin user")
        return 1
    with database.SessionLocal() as db:
        existing = get_user_by_email(db, settings.admin_email)
        if existing is not None:
            if existing.role != "admin":
                existing.role = "admin"
                db.commit()
            logger.info("admin user already exists", extra={"email": settings.admin_email})
            return 0
        register_user(
            db,
            settings.admin_email,
            settings.admin_password,
            "QuickCart Admin",
            role="admin",
            rounds=settings.bcrypt_rounds,
        )
        logger.info("admin user created", extra={"email": settings.admin_email})
    return 0


if __name__ == "__main__":
    sys.exit(main())
