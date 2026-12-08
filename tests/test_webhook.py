"""Testes do endpoint webhook do Telegram."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class TestWebhook:
    """Testes de segurança e validação do webhook."""

    @pytest.fixture
    def client(self):
        from app.ai.classifier import AIClassificador
        from app.repositories.firestore_repo import LancamentoRepository
        from app.services.lancamento_service import LancamentoService
        from app.services.report_service import ReportService
        from app.telegram.bot import TelegramBot
        from app.telegram.handlers import TelegramHandlers

        app = create_app()
        # Configura estado mínimo para testes (lifespan não roda em TestClient sync)
        settings = Settings(
            telegram_bot_token="test-token",
            telegram_webhook_secret="secret-valido",
            telegram_user_id=123456789,
            google_cloud_project="test-project",
        )
        app.state.settings = settings
        app.state.telegram_bot = TelegramBot("test-token")

        repository = LancamentoRepository(settings)
        classificador = AIClassificador(settings)
        lancamento_service = LancamentoService(settings, repository, classificador)
        report_service = ReportService(settings, repository)
        app.state.handlers = TelegramHandlers(settings, lancamento_service, report_service)

        return TestClient(app)

    def test_webhook_secret_invalido(self, client):
        """Testa rejeição com secret_token inválido."""
        response = client.post(
            "/webhook",
            json={
                "update_id": 1,
                "message": {
                    "text": "oi",
                    "chat": {"id": 1},
                    "from": {"id": 123456789},
                },
            },
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret-errado"},
        )
        assert response.status_code == 403

    def test_webhook_sem_secret(self, client):
        """Testa rejeição sem secret_token."""
        response = client.post(
            "/webhook",
            json={
                "update_id": 1,
                "message": {
                    "text": "oi",
                    "chat": {"id": 1},
                    "from": {"id": 123456789},
                },
            },
        )
        assert response.status_code == 403

    def test_webhook_json_invalido(self, client):
        """Testa rejeição de JSON inválido."""
        response = client.post(
            "/webhook",
            content="not json",
            headers={
                "X-Telegram-Bot-Api-Secret-Token": "secret-valido",
                "Content-Type": "application/json",
            },
        )
        assert response.status_code == 400

    def test_health_check(self, client):
        """Testa endpoint de health check."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_webhook_update_sem_mensagem(self, client):
        """Testa que updates sem mensagem são ignorados."""
        response = client.post(
            "/webhook",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret-valido"},
        )
        assert response.status_code == 200
        assert response.json()["ok"] is True
