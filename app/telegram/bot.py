"""Cliente da Telegram Bot API."""

import logging

import httpx

# O httpx loga a URL completa em nível INFO. Como a URL da Telegram Bot API
# contém o token (/bot<token>/...), isso vazaria o segredo no Cloud Logging.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


class TelegramBot:
    """Cliente HTTP para a Telegram Bot API."""

    BASE_URL = "https://api.telegram.org"

    def __init__(self, token: str):
        self.token = token
        self._client: httpx.Client | None = None

    def _get_client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=30.0)
        return self._client

    def _url(self, method: str) -> str:
        return f"{self.BASE_URL}/bot{self.token}/{method}"

    async def send_message(
        self,
        chat_id: int,
        text: str,
        parse_mode: str = "Markdown",
    ) -> bool:
        """Envia mensagem de texto para o chat."""
        try:
            client = self._get_client()
            response = client.post(
                self._url("sendMessage"),
                json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                },
            )
            response.raise_for_status()
            return True
        except httpx.HTTPStatusError as e:
            logger.error("Telegram API erro %d: %s", e.response.status_code, e.response.text[:200])
            return False
        except Exception as e:
            logger.error("Erro ao enviar mensagem: %s", type(e).__name__)
            return False

    async def set_webhook(self, url: str, secret_token: str) -> bool:
        """Configura o webhook do bot."""
        try:
            client = self._get_client()
            response = client.post(
                self._url("setWebhook"),
                json={
                    "url": url,
                    "secret_token": secret_token,
                    "max_connections": 10,
                    "allowed_updates": ["message"],
                },
            )
            data = response.json()
            if not data.get("ok"):
                logger.error("Falha ao configurar webhook: %s", data.get("description"))
                return False
            logger.info("Webhook configurado: %s", url)
            return True
        except Exception as e:
            logger.error("Erro ao configurar webhook: %s", str(e))
            return False

    async def delete_webhook(self) -> bool:
        """Remove o webhook do bot."""
        try:
            client = self._get_client()
            response = client.post(self._url("deleteWebhook"))
            return response.json().get("ok", False)
        except Exception as e:
            logger.error("Erro ao deletar webhook: %s", str(e))
            return False
