from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import delete, select, update

from app.db.models import Ticket
from app.schemas import TicketResponse


def now():
    return datetime.now(timezone.utc).isoformat()


class TicketRepository:
    """Persist drafts and submitted tickets. Every customer query is owner-scoped."""

    def __init__(self, database):
        self.Session = database.Session

    @staticmethod
    def record(ticket):
        if ticket is None:
            return None
        return TicketResponse.model_validate(ticket, from_attributes=True).model_dump()

    def draft(self, user_id, subject, description):
        timestamp = now()
        ticket = Ticket(ticket_id=str(uuid4()), user_id=user_id, subject=subject,
                        description=description, status="draft",
                        created_at=timestamp, updated_at=timestamp)
        with self.Session.begin() as db:
            db.add(ticket)
        return self.record(ticket)

    def list_for_user(self, user_id):
        with self.Session() as db:
            return [self.record(ticket) for ticket in db.scalars(
                select(Ticket).where(Ticket.user_id == user_id, Ticket.status != "draft")
                .order_by(Ticket.created_at.desc()))]

    def get_for_user(self, user_id, ticket_id):
        with self.Session() as db:
            return self.record(db.scalar(select(Ticket).where(
                Ticket.ticket_id == ticket_id, Ticket.user_id == user_id, Ticket.status != "draft")))

    def confirm(self, user_id, ticket_id):
        # Only a customer-owned draft can become an open ticket. Repeat clicks
        # return the existing ticket rather than creating another.
        with self.Session.begin() as db:
            db.execute(update(Ticket).where(
                Ticket.ticket_id == ticket_id, Ticket.user_id == user_id, Ticket.status == "draft"
            ).values(status="open", updated_at=now()))
            return self.record(db.scalar(select(Ticket).where(
                Ticket.ticket_id == ticket_id, Ticket.user_id == user_id, Ticket.status != "draft")))

    def cancel(self, user_id, ticket_id):
        with self.Session.begin() as db:
            result = db.execute(delete(Ticket).where(
                Ticket.ticket_id == ticket_id, Ticket.user_id == user_id, Ticket.status == "draft"))
            return result.rowcount == 1

    def list_all(self):
        with self.Session() as db:
            return [self.record(ticket) for ticket in db.scalars(
                select(Ticket).where(Ticket.status != "draft").order_by(Ticket.created_at.desc()))]

    def update_status(self, ticket_id, status):
        with self.Session.begin() as db:
            ticket = db.scalar(select(Ticket).where(Ticket.ticket_id == ticket_id, Ticket.status != "draft"))
            if ticket is None:
                return None
            ticket.status = status
            ticket.updated_at = now()
            return self.record(ticket)
