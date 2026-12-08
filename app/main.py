"""Aplicação FastAPI para o Parla Selfhost."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.ai.classifier import AIClassificador
from app.config import get_settings
from app.repositories.firestore_repo import LancamentoRepository
from app.services.lancamento_service import LancamentoService
from app.services.report_service import ReportService
from app.telegram.bot import TelegramBot
from app.telegram.handlers import TelegramHandlers
from app.telegram.webhook import router as webhook_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa dependências no startup."""
    settings = get_settings()
    settings.load_secret_files()  # Garante leitura do filesystem (Cloud Run)

    # Serviços
    app.state.settings = settings
    app.state.telegram_bot = TelegramBot(settings.telegram_bot_token)

    repository = LancamentoRepository(settings)
    classificador = AIClassificador(settings)
    lancamento_service = LancamentoService(settings, repository, classificador)
    report_service = ReportService(settings, repository)

    app.state.handlers = TelegramHandlers(settings, lancamento_service, report_service)

    logger.info("Aplicação inicializada (modelo: %s)", settings.ai_model)
    yield
    logger.info("Aplicação finalizando")


def create_app() -> FastAPI:
    """Factory da aplicação FastAPI."""
    app = FastAPI(
        title="Parla Selfhost",
        description="Bot Telegram para controle financeiro pessoal via GCP",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.include_router(webhook_router)

    @app.get("/health")
    async def health_check():
        """Endpoint de health check."""
        return {"status": "ok", "service": "parla-selfhost"}

    @app.get("/")
    async def root():
        """Endpoint raiz."""
        return {"message": "Parla Selfhost", "docs": "/docs"}

    return app


app = create_app()
