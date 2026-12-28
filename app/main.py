import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.routers import auth, chat, documents, health, pages, tickets
from app.config import ROOT, Settings
from app.services.embeddings import EmbeddingService
from app.services.generation import GenerationError, GenerationService
from app.services.rag import RagService
from app.services.agent import AgentService
from app.db.users import UserRepository
from app.db.tickets import TicketRepository
from app.db.database import Database

logging.basicConfig(level=logging.INFO)


def create_app(settings=None, embeddings=None, generator=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        if len(settings.jwt_secret) < 32:
            raise RuntimeError("Set JWT_SECRET in .env to a random value of at least 32 characters.")
        app.state.settings = settings
        database = Database(settings.database_url)
        app.state.database = database
        app.state.users = UserRepository(database)
        app.state.tickets = TicketRepository(database)
        rag = RagService(
            settings, database,
            embeddings or EmbeddingService(settings.embedding_model, settings.embedding_device, settings.data_dir / "models",
                                            settings.embedding_dimension, settings.embedding_batch_size),
            generator or GenerationService(settings.gemini_api_key, settings.gemini_model,
                                           settings.gemini_fallback_model, timeout_seconds=settings.gemini_timeout_seconds,
                                           max_output_tokens=settings.max_output_tokens, temperature=settings.temperature))
        app.state.rag = rag
        app.state.agent = AgentService(rag, app.state.tickets, settings)
        # Load in the background so the UI can show its loading state.
        loader = threading.Thread(target=rag.load, daemon=True)
        loader.start()
        try:
            yield
        finally:
            loader.join()
            try:
                rag.close()
            finally:
                database.close()

    app = FastAPI(title="NovaFiber Support", lifespan=lifespan)
    for router in [auth.router, documents.router, chat.router, health.router, pages.router, tickets.router]:
        app.include_router(router)
    app.mount("/static", StaticFiles(directory=ROOT / "frontend"), name="static")

    @app.exception_handler(GenerationError)
    async def generation_error(request: Request, exc: GenerationError):
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    return app


app = create_app()
