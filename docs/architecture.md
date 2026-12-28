# Architecture

The application has three straightforward layers:

1. **Routes** handle HTTP input and responses.
2. **RagService** connects the document and question workflows.
3. **Small modules** perform extraction, chunking, embedding, storage, and generation.

## Follow the code

`main.py` creates the services and registers the routers. It loads Qwen in a
background thread so the frontend can show a loading state. Configuration comes
from `.env` through `config.py`.

`routers/documents.py` reads an upload asynchronously, checks its size, and runs
blocking ingestion in a thread pool. The service saves the original, extracts
pages, creates overlapping token windows, embeds them, and stores Qdrant points.
SQLite records the document's name, status, and metadata.

`routers/chat.py` calls retrieval and generation. Qwen embeds the question; Qdrant
returns passages; Gemini receives those passages and returns an answer with
source IDs. The service returns the cited passages to the browser.

`routers/documents.py` also serves originals and passage details. The source reader
uses page character offsets to highlight evidence. A small text-match check
prevents showing an unrelated highlight.

## Request-response flow

```mermaid
flowchart TD
    Customer[Customer question] --> API[FastAPI chat route]
    API --> RAG[RAG service]
    RAG --> Embedding[Query embedding]
    Embedding --> Qdrant[Qdrant retrieval]
    Qdrant --> Passages[Relevant document passages]
    Passages --> Gemini[Gemini]
    Gemini --> Answer[Answer with citations]
    Answer --> User[Customer]
```

Document ingestion is separate: the administrator uploads a PDF or TXT file,
the service extracts pages, splits them into overlapping chunks, generates
embeddings, and stores the vectors with text and metadata in Qdrant. SQLite
tracks the document record and the original file stays in local storage.

## Why these choices

- Qdrant handles vector search; SQLite handles document records.
- Metadata lives beside each vector so retrieval returns evidence and provenance.
- One local lock coordinates ingestion, retrieval, and deletion.
- Blocking model/database calls remain in synchronous FastAPI routes, which run
  in a thread pool. Async is used for upload reads and application lifecycle.
- Gemini tries 3.8 Flash first and 3.5 Flash-Lite once on a timeout, HTTP 429,
  503, or 504. Each model has a 60-second timeout with no automatic retries.
  Citation validation rejects source IDs
  that are not in the retrieved passages. Source cards also work without inline labels.
- Frontend helpers share API calls, source cards, and the NovaFiber shell.

Tests exercise API behavior, authentication, legacy SQLite compatibility, ticket permissions, and tool selection using temporary storage and mock models. They do not call live Gemini or measure production retrieval quality.

This is a single-process local MVP. It has no queues,
backoff logic or startup reconciliation. Explain
these boundaries before describing future features in an interview.

## Authentication and roles

`db/users.py` stores users through SQLAlchemy in the existing SQLite database. Passwords
are hashed with Argon2. `services/auth.py` contains four functions: hash a password,
verify a password, create an access token, and verify an access token.

`routers/auth.py` handles registration, login, current-user lookup, and logout.
Registration always assigns the `user` role; `scripts/create_admin.py` creates
administrators locally. Login puts a 30-minute JWT in an HttpOnly cookie, so
same-origin citation tabs can authenticate without putting tokens in URLs.

`routers/dependencies.py` verifies the JWT and reads the current role from SQLite.
Admins manage documents and use the retrieval inspector; both roles can chat and
read sources. Cookie-authenticated writes require a CSRF header matching the
signed token. Cross-origin writes are rejected. Frontend buttons reflect the role,
but the API enforces permissions.

Logout clears cookies. Tokens are not revoked server-side and expire normally;
refresh tokens, password recovery, and login rate limiting are outside this local MVP.

## Engineering Design Decisions and Trade-offs

### Local Qwen embeddings

I chose `Qwen/Qwen3-Embedding-0.6B` to avoid external embedding API costs and
rate limits, retain control over the model configuration, and generate embeddings
offline once the weights are downloaded and cached. The trade-off is local CPU
and RAM usage, with potentially slower inference on a laptop. The application
uses normalized 1,024-dimensional vectors and the model's query prompt for questions.
Gemini answer generation still requires an internet connection.

### Highlighted source citations

I implemented highlighted citations so users can identify the passages supporting
an answer and verify them against the original documents. The tokenizer supplies
character offsets for each token; I use the chunk's first and last offsets to
save its character range within extracted page text. The source reader highlights
that range and links to the original PDF page. This makes evidence traceable,
but it does not independently prove every generated claim is supported.

### SQLite and Qdrant

I use Qdrant to store and retrieve embeddings alongside chunk text and metadata.
SQLAlchemy manages structured document records in SQLite: filenames, upload statuses, file hashes,
storage paths, and chunk counts. Separating these responsibilities keeps vector
search separate from document management. The two stores do not share a transaction;
the local service uses one lock and basic failure cleanup to keep the workflow simple.

### Modular RAG pipeline

I separated extraction, chunking, embeddings, vector storage, and generation into
small modules. Retrieval lives in `services/retrieval.py`; `rag.py` coordinates the workflow. This makes individual stages easier to debug,
test, maintain, and change without rewriting the pipeline.

### Centralized configuration

I use Pydantic Settings in `config.py` to manage chunk size, overlap, retrieval
parameters, embedding configuration, database paths, and Gemini settings.
Defaults live in one place, while `.env` or environment variables can override
them. This keeps credentials out of source code and avoids scattered settings.
Changing the model or chunk settings does not automatically update stored vectors;
existing documents need re-ingestion when those settings change.

### Why I chose Gemini

I previously used the Gemini API in IntelliResume, my AI-powered resume analyzer.
Reusing that experience let me focus on learning and implementing the RAG pipeline.
A policy answer uses the configured primary model, with one fallback on eligible provider errors. Hosted generation
introduces network dependence, provider quotas, and occasional availability errors.

### Why a fictional broadband company

I built NovaFiber as a domain-specific chatbot to simulate realistic broadband
customer support, with troubleshooting, billing, equipment, and account policies.
The company and policies are fictional. The implemented app answers policy questions
and provides source links; it cannot access customer accounts or live outages.

My longer-term goal is to add agentic AI features for customer-authorized support
ticket creation and ticket tracking. Ticket persistence and the Gemini tool-selection workflow are now implemented.

## Relational database

The SQLAlchemy engine and session factory live in `app/db/database.py`. ORM models
retain the original SQLite table names and data formats so existing documents and
users remain readable. The default URL still points to `data/app.sqlite3`.
Use `DATABASE_URL` for another database; PostgreSQL will need a driver (e.g.
`psycopg[binary]`) and a separate data migration. Changing the URL does not migrate
existing data. Back up the database and Qdrant/uploads together before upgrading.

## Ticket persistence and permissions

The `Ticket` SQLAlchemy model belongs to a registered user. The ticket starts
as a draft, which is not visible in the submitted ticket list. Only the signed-in
owner can confirm or cancel a draft; confirmation updates that same row to open,
so retrying confirmation cannot create a duplicate ticket. Owners can read
their own submitted tickets, and administrators can list and update submitted
tickets. The user ID comes from authentication, never from the request body.
Ticket storage is local to this fictional provider.

## Agentic support workflow

`POST /api/support/chat` uses Gemini function calling to choose one allowlisted
tool. The original `POST /api/chat` still provides plain document-grounded RAG.
The agent sends the current question and a bounded recent history; the policy
tool calls the existing RAG service, while ticket tools prepare a draft, list
submitted tickets, look up an exact ticket ID, or ask for missing details.

The SDK's automatic function execution is disabled. The backend validates tool
arguments with Pydantic and takes the user ID from the authenticated session.
Gemini has no ticket confirmation or ticket-status modification tool. Confirmation
is a separate authenticated API action, and ticket lookup never exposes another
customer's records. No live broadband system is connected.

```mermaid
flowchart TD
  User[Customer message] --> API[FastAPI support route]
  API --> Agent[Gemini tool selection]
  Agent -->|Policy question| RAG[Existing RAG service]
  RAG --> Citations[Answer with citations]
  Agent -->|Ticket request| Draft[Prepare ticket draft]
  Draft --> Confirm[Customer confirms]
  Confirm --> DB[SQLAlchemy ticket record]
  Agent -->|Track or list| DB
  Agent -->|Missing details| Followup[Ask customer]
```

A policy question through the agent generally uses two Gemini calls (routing and
grounded answer generation), and may use fallbacks on provider errors. The
original RAG endpoint remains available when tool selection is not required.

The browser uses the support endpoint with recent in-memory conversation history.
It shows ticket draft confirmation controls, submitted ticket cards, a customer
tracking page and a separate administrator status workspace. Confirming a draft
does not require another Gemini call. A page reload clears recent conversation
history; submitted tickets remain in the database. Unsubmitted drafts are not
automatically expired in this MVP.
