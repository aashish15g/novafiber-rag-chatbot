from fastapi import APIRouter, Depends, Request, Response

from app.schemas import AgentRequest, AgentResponse, ChatResponse, QuestionRequest, RetrievalResponse
from app.routers.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/api", tags=["Chat"])


@router.post("/retrieve", response_model=RetrievalResponse, dependencies=[Depends(require_admin)])
def retrieve(body: QuestionRequest, request: Request):
    return {"passages": request.app.state.rag.retrieve(body.question)}


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(get_current_user)])
def chat(body: QuestionRequest, request: Request):
    return request.app.state.rag.chat(body.question)

@router.post("/support/chat", response_model=AgentResponse)
def support_chat(body: AgentRequest, request: Request, response: Response, user=Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    return request.app.state.agent.chat(body, user["user_id"])
