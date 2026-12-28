from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from typing import Any, Literal


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a question.")
        return value


class Source(BaseModel):
    source_id: str
    document_id: str
    filename: str
    page_number: int | None
    chunk_index: int
    excerpt: str
    source_url: str
    passage_url: str | None = None
    chunk_id: str | None = None
    char_start: int | None = None
    char_end: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Passage(Source):
    text: str
    score: float


class RetrievalResponse(BaseModel):
    passages: list[Passage]


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    status: str = "answered"


class Document(BaseModel):
    document_id: str
    filename: str
    file_sha256: str
    uploaded_at: str
    status: str
    chunk_count: int
    error: str | None
    source_url: str
    searchable: bool
    metadata: dict[str, Any] = Field(default_factory=dict)


class UploadResponse(BaseModel):
    document: Document
    duplicate: bool


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RegisterRequest(LoginRequest):
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    user_id: str
    email: str
    role: str
    created_at: str


class TicketDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=5, max_length=2000)

    @field_validator("subject", "description", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class TicketResponse(BaseModel):
    ticket_id: str
    user_id: str
    subject: str
    description: str
    status: Literal["draft", "open", "in_progress", "resolved"]
    created_at: str
    updated_at: str


class TicketStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["open", "in_progress", "resolved"]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=2000)


class AgentRequest(QuestionRequest):
    history: list[ChatMessage] = Field(default_factory=list, max_length=12)


class AgentResponse(ChatResponse):
    ticket_draft: TicketResponse | None = None
    tickets: list[TicketResponse] = Field(default_factory=list)
