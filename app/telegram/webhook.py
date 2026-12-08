"""Endpoint do webhook do Telegram."""

import logging

from fastapi import APIRouter, Header, HTTPException, Request

from app.config import Settings
from app.telegram.handlers import TelegramHandlers

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(None),
):
    """
    Recebe updates do Telegram via webhook.
    Valida secret_token e processa a mensagem.
    """
    settings: Settings = request.app.state.settings
    handlers: TelegramHandlers = request.app.state.handlers

    # Valida secret_token do webhook
    if x_telegram_bot_api_secret_token != settings.telegram_webhook_secret:
        logger.warning("Tentativa de acesso com secret_token inválido")
        raise HTTPException(status_code=403, detail="Forbidden")

    # Parse do body
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # Extrai dados do update
    update_id = body.get("update_id")
    message = body.get("message", {})

    if not update_id or not message:
        return {"ok": True}  # Ignora updates sem mensagem

    # Extrai texto e chat
    texto = message.get("text", "")
    chat = message.get("chat", {})
    chat_id = chat.get("id")
    user_id = message.get("from", {}).get("id")
    message_id = message.get("message_id")

    # Valida tamanho da mensagem
    if len(texto) > settings.max_message_length:
        logger.warning("Mensagem excede tamanho máximo: %d", len(texto))
        return {"ok": True}

    if not texto or not chat_id or not user_id:
        return {"ok": True}

    # Processa mensagem (assíncrono, mas responde rápido ao Telegram)
    try:
        resposta = await handlers.processar_mensagem(
            texto=texto,
            chat_id=chat_id,
            user_id=user_id,
            telegram_update_id=update_id,
            telegram_message_id=message_id,
        )

        # Envia resposta via Telegram Bot API
        bot = request.app.state.telegram_bot
        if resposta:
            await bot.send_message(chat_id=chat_id, text=resposta)

    except Exception as e:
        # logger.exception preserva o stack trace no Cloud Logging, essencial
        # para diagnosticar falhas como índice ausente no Firestore.
        logger.exception("Erro ao processar mensagem: %s", str(e))
        # Responde OK ao Telegram para não reenviar, mas loga o erro
        try:
            bot = request.app.state.telegram_bot
            await bot.send_message(
                chat_id=chat_id,
                text="❌ Erro interno ao processar sua mensagem. Tente novamente.",
            )
        except Exception:
            pass

    return {"ok": True}
