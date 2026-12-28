from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.routers.dependencies import get_current_user, require_admin
from app.schemas import TicketDraftRequest, TicketResponse, TicketStatusUpdate

def private_response(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/api/tickets", tags=["Tickets"],
                   dependencies=[Depends(private_response)])


def require_ticket(ticket):
    if ticket is None:
        raise HTTPException(404, "Support ticket not found.")
    return ticket


@router.get("", response_model=list[TicketResponse])
def list_tickets(request: Request, user=Depends(get_current_user)):
    return request.app.state.tickets.list_for_user(user["user_id"])


@router.get("/admin", response_model=list[TicketResponse], dependencies=[Depends(require_admin)])
def list_all_tickets(request: Request):
    return request.app.state.tickets.list_all()


@router.post("/drafts", response_model=TicketResponse, status_code=201)
def draft_ticket(body: TicketDraftRequest, request: Request, user=Depends(get_current_user)):
    return request.app.state.tickets.draft(user["user_id"], body.subject, body.description)


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(ticket_id: UUID, request: Request, user=Depends(get_current_user)):
    return require_ticket(request.app.state.tickets.get_for_user(user["user_id"], str(ticket_id)))


@router.post("/{ticket_id}/confirm", response_model=TicketResponse)
def confirm_ticket(ticket_id: UUID, request: Request, user=Depends(get_current_user)):
    return require_ticket(request.app.state.tickets.confirm(user["user_id"], str(ticket_id)))


@router.delete("/{ticket_id}/draft", status_code=204)
def cancel_ticket(ticket_id: UUID, request: Request, user=Depends(get_current_user)):
    if not request.app.state.tickets.cancel(user["user_id"], str(ticket_id)):
        raise HTTPException(404, "Ticket draft not found.")
    return Response(status_code=204)


@router.patch("/{ticket_id}/status", response_model=TicketResponse, dependencies=[Depends(require_admin)])
def update_status(ticket_id: UUID, body: TicketStatusUpdate, request: Request):
    return require_ticket(request.app.state.tickets.update_status(str(ticket_id), body.status))
