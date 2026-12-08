"""
Job de relatório mensal enviado pelo Telegram no dia 05.

Executado como Cloud Run Job, disparado por Cloud Scheduler às 09:00
(America/Sao_Paulo). O relatório cobre sempre o mês anterior.

Uso:
    python -m app.jobs.relatorio_mensal
"""

import asyncio
import logging
import sys
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.config import Settings, get_settings
from app.domain.periodos import mes_anterior
from app.repositories.firestore_repo import LancamentoRepository
from app.services.report_service import ReportService
from app.telegram.bot import TelegramBot
from app.telegram.formatter import formatar_relatorio_mensal

logger = logging.getLogger(__name__)


def mes_alvo(agora: datetime, timezone: str = "America/Sao_Paulo") -> str:
    """Retorna o mês anterior ao mês corrente no fuso configurado."""
    if agora.tzinfo is None:
        agora = agora.replace(tzinfo=UTC)
    mes_atual = agora.astimezone(ZoneInfo(timezone)).strftime("%Y-%m")
    return mes_anterior(mes_atual)


def montar_relatorio(
    report: ReportService,
    user_id: str,
    mes_referencia: str,
) -> str:
    """Monta o texto do relatório do mês anterior."""
    atual = report.resumo_investimentos(user_id, mes_referencia)
    anterior = report.resumo_mensal(user_id, mes_anterior(mes_referencia))
    return formatar_relatorio_mensal(atual, anterior)


async def enviar_relatorio(settings: Settings, texto: str) -> bool:
    """Envia o relatório para o chat privado do usuário."""
    bot = TelegramBot(settings.telegram_bot_token)
    return await bot.send_message(
        chat_id=settings.telegram_user_id,
        text=texto,
    )


def main() -> None:
    """Ponto de entrada do Cloud Run Job."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    settings = get_settings()
    settings.load_secret_files()

    if not settings.telegram_bot_token or not settings.telegram_user_id:
        logger.error("TELEGRAM_BOT_TOKEN ou TELEGRAM_USER_ID ausente; abortando.")
        sys.exit(1)

    mes = mes_alvo(datetime.now(UTC), settings.report_timezone)
    repository = LancamentoRepository(settings)
    report = ReportService(settings, repository)
    texto = montar_relatorio(report, str(settings.telegram_user_id), mes)

    logger.info("Enviando relatório mensal de %s", mes)
    enviado = asyncio.run(enviar_relatorio(settings, texto))
    if not enviado:
        logger.error("Falha ao enviar relatório mensal de %s", mes)
        sys.exit(1)

    logger.info("Relatório mensal de %s enviado com sucesso", mes)
    sys.exit(0)


if __name__ == "__main__":
    main()
