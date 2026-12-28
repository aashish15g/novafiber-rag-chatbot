from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from app.db.models import User


class UserRepository:
    """Store accounts and roles through SQLAlchemy."""

    def __init__(self, database):
        self.Session = database.Session

    @staticmethod
    def record(user):
        if user is None:
            return None
        return {"user_id": user.user_id, "email": user.email,
                "password_hash": user.password_hash, "role": user.role,
                "created_at": user.created_at}

    def get(self, user_id):
        with self.Session() as db:
            return self.record(db.get(User, user_id))

    def by_email(self, email):
        with self.Session() as db:
            return self.record(db.scalar(select(User).where(User.email == email.lower())))

    def create(self, email, password_hash, role="user"):
        user = User(user_id=str(uuid4()), email=email.lower(),
                    password_hash=password_hash, role=role,
                    created_at=datetime.now(timezone.utc).isoformat())
        with self.Session.begin() as db:
            db.add(user)
        return self.record(user)
