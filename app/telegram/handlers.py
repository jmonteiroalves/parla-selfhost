"""Handlers de comandos e mensagens do Telegram."""

import logging
import re

from app.config import Settings
from app.domain.models import Lancamento, StatusLancamento
from app.domain.periodos import validar_mes_referencia
from app.services.lancamento_service import LancamentoService
from app.services.report_service import ReportService
from app.telegram.formatter import (
    formatar_candidatos_exclusao,
    formatar_categorias,
    formatar_exclusao_confirmada,
    formatar_exclusao_preview,
    formatar_investimentos,
    formatar_lancamento,
    formatar_pendente,
    formatar_restauracao,
    formatar_resumo,
    formatar_tipo,
    formatar_ultimos,
    mensagem_ajuda,
    mensagem_boas_vindas,
)

logger = logging.getLogger(__name__)

# "exclua a movimentação do id: 12345asdfg" (linguagem natural).
# Só aceita o padrão quando a mensagem começa com um verbo de exclusão e
# contém um ID explícito; o restante continua indo para o classificador.
_EXCLUSAO_NATURAL = re.compile(
    r"^\s*(?:exclu[aií]r?|exclu[íi]|apague|apagar|remova|remover|delete|deletar)\b",
    re.IGNORECASE,
)
_ID_NATURAL = re.compile(
    r"\bid\b\s*[:#]?\s*([0-9a-zA-Z-]{8,36})",
    re.IGNORECASE,
)
_REFERENCIA_ID = re.compile(r"^[0-9a-zA-Z-]{8,36}$")

RESOLUCOES_PENDENTE = {
    "despesa": ("DESPESA", "OUTROS"),
    "investimento": ("APORTE", "INVESTIMENTOS"),
    "aporte": ("APORTE", "INVESTIMENTOS"),
    "resgate": ("RESGATE", "INVESTIMENTOS"),
}


class TelegramHandlers:
    """Processa mensagens e comandos do Telegram."""

    def __init__(
        self,
        settings: Settings,
        lancamento_service: LancamentoService,
        report_service: ReportService,
    ):
        self.settings = settings
        self.lancamento = lancamento_service
        self.report = report_service

    async def processar_mensagem(
        self,
        texto: str,
        chat_id: int,
        user_id: int,
        telegram_update_id: int,
        telegram_message_id: int,
    ) -> str:
        """
        Processa mensagem do usuário e retorna texto de resposta.
        """
        # Verifica autorização
        if user_id != self.settings.telegram_user_id:
            logger.warning("Tentativa de acesso não autorizado: user_id=%d", user_id)
            return "⛔ Você não está autorizado a usar este bot."

        texto = texto.strip()

        # user_id chega como int do Telegram, mas é persistido como string.
        # Normaliza uma única vez para que consultas e filtros usem o mesmo tipo.
        user_id_str = str(user_id)

        # Comandos
        if texto.startswith("/"):
            return await self._processar_comando(texto, user_id_str)

        # Intenção explícita de excluir por ID, antes de chamar a IA
        referencia = self._extrair_referencia_exclusao(texto)
        if referencia is not None:
            if not referencia:
                return (
                    "🗑️ Para excluir, informe o ID do lançamento. "
                    "Exemplo: `/excluir 1a2b3c4d-...` ou "
                    "_exclua a movimentação do id: 12345asdfg_."
                )
            return await self._processar_exclusao([referencia], user_id_str, definitivo=False)

        # Resposta curta a uma ambiguidade pendente (ex.: "investimento")
        resposta_ambiguidade = await self._talvez_resolver_texto(texto, user_id_str)
        if resposta_ambiguidade is not None:
            return resposta_ambiguidade

        # Linguagem natural — registra lançamento
        return await self._processar_lancamento(
            texto, user_id_str, telegram_update_id, telegram_message_id
        )

    async def _processar_comando(self, comando: str, user_id: str) -> str:
        """Processa comandos slash."""
        partes = comando.lower().split()
        comando = partes[0]
        argumento = partes[1] if len(partes) > 1 else None

        if comando == "/start":
            return mensagem_boas_vindas()
        elif comando == "/ajuda":
            return mensagem_ajuda()
        elif comando == "/categorias":
            return formatar_categorias()
        elif comando in ("/confirmar", "/despesa", "/investimento", "/aporte", "/resgate"):
            return await self._resolver_pendente(comando, user_id)
        elif comando == "/gastos":
            total = self.report.totais_por_tipo(user_id, tipo="DESPESA")
            return formatar_tipo("DESPESA", total)
        elif comando == "/receitas":
            total = self.report.totais_por_tipo(user_id, tipo="RECEITA")
            return formatar_tipo("RECEITA", total)
        elif comando == "/saldo":
            total = self.report.totais_por_tipo(user_id)
            return formatar_tipo("SALDO", total)
        elif comando in ("/resumo", "/investimentos", "/aportes"):
            if argumento is not None and not validar_mes_referencia(argumento):
                return "📅 Use o formato `AAAA-MM`, por exemplo: `/investimentos 2026-09`."

            if comando == "/resumo":
                return formatar_resumo(self.report.resumo_mensal(user_id, argumento))
            dados = self.report.resumo_investimentos(user_id, argumento)
            return formatar_investimentos(dados)
        elif comando == "/ultimos":
            lancamentos = self.report.ultimos_lancamentos(user_id)
            return formatar_ultimos(lancamentos)
        elif comando == "/cancelar":
            return await self._processar_cancelar(user_id)
        elif comando == "/excluir":
            return await self._processar_exclusao(partes[1:], user_id, definitivo=False)
        elif comando == "/excluir_definitivo":
            return await self._processar_exclusao(partes[1:], user_id, definitivo=True)
        elif comando == "/restaurar":
            return await self._processar_restaurar(partes[1:], user_id)
        elif comando == "/exportar":
            return await self._processar_exportar(user_id)
        else:
            return "❓ Comando não reconhecido. Use /ajuda para ver os comandos disponíveis."

    async def _processar_lancamento(
        self,
        texto: str,
        user_id: str,
        telegram_update_id: int,
        telegram_message_id: int,
    ) -> str:
        """Processa mensagem em linguagem natural para registrar lançamento."""
        resultado = self.lancamento.registrar_de_mensagem(
            texto, telegram_update_id, telegram_message_id, user_id
        )

        status = resultado["status"]

        if status == "duplicado":
            return resultado["mensagem"]
        elif status == "erro_ia":
            return resultado["mensagem"]
        elif status == "pendente":
            pendente = resultado.get("lancamento_id")
            # Busca o lançamento pendente para formatar
            lancamento = self.lancamento.repository.buscar_por_id(pendente)
            if lancamento:
                motivo = resultado.get("motivo_confirmacao")
                return formatar_pendente(lancamento, motivo)
            return resultado["mensagem"]
        elif status == "confirmado":
            lancamento = resultado["lancamento"]
            return formatar_lancamento(lancamento)
        else:
            return "❌ Erro ao processar lançamento. Tente novamente."

    async def _resolver_pendente(self, comando: str, user_id: str) -> str:
        """Confirma ou reclassifica o pendente mais recente."""
        if comando == "/confirmar":
            lancamento = self.lancamento.confirmar_ultimo_pendente(user_id)
            if lancamento is None:
                return "Nenhum lançamento pendente para confirmar."
            return formatar_lancamento(lancamento)

        tipo, grupo = RESOLUCOES_PENDENTE[comando.lstrip("/")]
        lancamento = self.lancamento.resolver_pendente(user_id, tipo, grupo)
        if lancamento is None:
            return "Nenhum lançamento pendente para reclassificar."
        return formatar_lancamento(lancamento)

    async def _talvez_resolver_texto(self, texto: str, user_id: str) -> str | None:
        """Interpreta respostas curtas como 'despesa' ou 'investimento'."""
        chave = texto.lower().strip().rstrip(".! ")
        chave = chave.removeprefix("é ").removeprefix("eh ").strip()
        if chave not in RESOLUCOES_PENDENTE and chave not in ("confirmar", "cancelar"):
            return None
        if not self.lancamento.repository.listar_pendentes(user_id):
            return None

        if chave == "confirmar":
            lancamento = self.lancamento.confirmar_ultimo_pendente(user_id)
            if lancamento is None:
                return "❌ Não consegui confirmar o lançamento pendente."
            return formatar_lancamento(lancamento)
        if chave == "cancelar":
            return await self._processar_cancelar(user_id)

        tipo, grupo = RESOLUCOES_PENDENTE[chave]
        lancamento = self.lancamento.resolver_pendente(user_id, tipo, grupo)
        if lancamento is None:
            return "❌ Não consegui reclassificar o lançamento pendente."
        return formatar_lancamento(lancamento)

    async def _processar_cancelar(self, user_id: str) -> str:
        """Cancela último lançamento pendente."""
        pendentes = self.lancamento.repository.listar_pendentes(str(user_id))
        if not pendentes:
            return "Nenhum lançamento pendente para cancelar."

        ultimo = pendentes[0]
        if self.lancamento.cancelar_pendente(ultimo.id):
            return f"✅ Lançamento cancelado: {ultimo.descricao}"
        return "❌ Erro ao cancelar lançamento."

    @staticmethod
    def _extrair_referencia_exclusao(texto: str) -> str | None:
        """Extrai o ID de uma frase como 'exclua ... do id: 12345asdfg'.

        Retorna None quando a mensagem não é uma exclusão; retorna string vazia
        quando é uma exclusão sem ID (para responder com instrução).
        """
        if not _EXCLUSAO_NATURAL.match(texto):
            return None
        encontrado = _ID_NATURAL.search(texto)
        return encontrado.group(1).lower() if encontrado else ""

    def _localizar_um(self, referencia: str, user_id: str) -> tuple[Lancamento | None, str | None]:
        """Resolve ID/prefixo para exatamente um lançamento do usuário."""
        if not self.lancamento:
            return None, "❌ Exclusão indisponível no momento."
        candidatos = self.lancamento.localizar_para_exclusao(user_id, referencia)
        if not candidatos:
            return None, (f"❌ Nenhum lançamento encontrado com o ID `{referencia}`.")
        if len(candidatos) > 1:
            return None, formatar_candidatos_exclusao(referencia, candidatos)
        return candidatos[0], None

    async def _processar_exclusao(
        self,
        argumentos: list[str],
        user_id: str,
        definitivo: bool,
    ) -> str:
        """Exclui (logicamente ou em definitivo) um lançamento por ID."""
        if not argumentos:
            comando = "/excluir_definitivo" if definitivo else "/excluir"
            return (
                f"🗑️ Use `{comando} <id>`. O ID aparece no /ultimos.\nExemplo: `{comando} 1a2b3c4d`"
            )

        referencia = argumentos[0].strip().lower()
        if not _REFERENCIA_ID.match(referencia):
            return "❌ ID inválido. Use ao menos 8 caracteres do ID, como aparece no /ultimos."

        confirmar = len(argumentos) > 1 and argumentos[1].lower() in ("confirmar", "sim")

        lancamento, erro = self._localizar_um(referencia, user_id)
        if erro:
            return erro

        if definitivo:
            if not confirmar:
                return formatar_exclusao_preview(lancamento, definitivo=True)
            if self.lancamento.excluir_definitivamente(user_id, lancamento.id):
                return formatar_exclusao_confirmada(lancamento, definitivo=True)
            return "❌ Não consegui excluir o lançamento. Tente novamente."

        if lancamento.status == StatusLancamento.CANCELADO:
            return (
                "ℹ️ Este lançamento já está excluído.\n\n"
                f"Para restaurar: `/restaurar {lancamento.id}`"
            )
        if lancamento.status == StatusLancamento.PENDENTE:
            return (
                "ℹ️ Este lançamento está pendente de confirmação. Use `/cancelar` para descartá-lo."
            )

        if not confirmar:
            return formatar_exclusao_preview(lancamento, definitivo=False)
        if self.lancamento.excluir_lancamento(user_id, lancamento.id):
            return formatar_exclusao_confirmada(lancamento, definitivo=False)
        return "❌ Não consegui excluir o lançamento. Tente novamente."

    async def _processar_restaurar(
        self,
        argumentos: list[str],
        user_id: str,
    ) -> str:
        """Restaura um lançamento excluído logicamente."""
        if not argumentos:
            return "♻️ Use `/restaurar <id>`. O ID aparece no /ultimos."

        referencia = argumentos[0].strip().lower()
        if not _REFERENCIA_ID.match(referencia):
            return "❌ ID inválido. Use ao menos 8 caracteres do ID, como aparece no /ultimos."

        lancamento, erro = self._localizar_um(referencia, user_id)
        if erro:
            return erro

        if lancamento.status != StatusLancamento.CANCELADO:
            return "ℹ️ Este lançamento não está excluído."

        if self.lancamento.restaurar_lancamento(user_id, lancamento.id):
            return formatar_restauracao(lancamento)
        return "❌ Não consegui restaurar o lançamento. Tente novamente."

    async def _processar_exportar(self, user_id: int) -> str:
        """Exporta dados em CSV."""
        csv_data = self.report.exportar_csv(str(user_id))
        # Em produção, o CSV seria enviado como arquivo
        # Por enquanto, retorna as primeiras linhas
        linhas = csv_data.split("\n")[:20]
        preview = "\n".join(linhas)
        return f"📄 *Exportação CSV* (primeiras linhas):\n\n```\n{preview}\n```"
