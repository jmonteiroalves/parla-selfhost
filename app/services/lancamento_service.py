"""Serviço de lançamento: orquestra IA, validação e persistência."""

import logging
import uuid
from datetime import datetime

from app.ai.classifier import AIClassificador
from app.config import Settings
from app.domain.classification import ClassificacaoLancamento
from app.domain.models import Lancamento, StatusLancamento
from app.repositories.firestore_repo import LancamentoRepository

logger = logging.getLogger(__name__)


class LancamentoService:
    """Casos de uso relacionados a lançamentos."""

    def __init__(
        self,
        settings: Settings,
        repository: LancamentoRepository,
        classificador: AIClassificador,
    ):
        self.settings = settings
        self.repository = repository
        self.classificador = classificador

    def registrar_de_mensagem(
        self,
        mensagem: str,
        telegram_update_id: int,
        telegram_message_id: int,
        user_id: str,
    ) -> dict:
        """
        Registra lançamento a partir de mensagem em linguagem natural.

        Returns:
            dict com status e dados para resposta ao usuário
        """
        # Idempotência: verifica se já processamos este update
        existente = self.repository.buscar_por_update_id(telegram_update_id)
        if existente:
            logger.info("Update %d já processado (id=%s)", telegram_update_id, existente.id)
            return {
                "status": "duplicado",
                "mensagem": "Esta mensagem já foi processada.",
                "lancamento": existente,
            }

        # Classifica com IA
        agora = datetime.now()
        classificacao = self.classificador.classificar_com_retry(mensagem, agora)

        if classificacao is None:
            return {
                "status": "erro_ia",
                "mensagem": "Não consegui processar sua mensagem. Tente novamente.",
            }

        # Se precisa de confirmação, retorna para o bot perguntar
        if classificacao.precisa_confirmacao:
            pendente = self._criar_pendente(
                classificacao, user_id, telegram_update_id, telegram_message_id
            )
            return {
                "status": "pendente",
                "mensagem": "Preciso de confirmação. Entendi o seguinte:",
                "classificacao": classificacao,
                "motivo_confirmacao": classificacao.motivo_confirmacao,
                "lancamento_id": pendente.id,
            }

        # Registra diretamente
        lancamento = self._criar_lancamento(
            classificacao, user_id, telegram_update_id, telegram_message_id
        )
        self.repository.salvar(lancamento)

        return {
            "status": "confirmado",
            "mensagem": "Lançamento registrado com sucesso.",
            "lancamento": lancamento,
        }

    def confirmar_pendente(self, lancamento_id: str) -> bool:
        """Confirma lançamento pendente."""
        lancamento = self.repository.buscar_por_id(lancamento_id)
        if not lancamento:
            return False
        if lancamento.status != StatusLancamento.PENDENTE:
            return False
        return self.repository.atualizar_status(lancamento_id, StatusLancamento.CONFIRMADO)

    def cancelar_pendente(self, lancamento_id: str) -> bool:
        """Cancela lançamento pendente."""
        lancamento = self.repository.buscar_por_id(lancamento_id)
        if not lancamento:
            return False
        return self.repository.atualizar_status(lancamento_id, StatusLancamento.CANCELADO)

    def localizar_para_exclusao(
        self,
        user_id: str,
        referencia: str,
        limite: int = 5,
    ) -> list[Lancamento]:
        """Localiza lançamento(s) do usuário por ID completo ou prefixo."""
        return self.repository.buscar_por_prefixo(str(user_id), referencia, limite)

    def excluir_lancamento(self, user_id: str, lancamento_id: str) -> bool:
        """Exclui logicamente (status CANCELADO) um lançamento do usuário."""
        lancamento = self.repository.buscar_por_id(lancamento_id)
        if not lancamento or lancamento.user_id != str(user_id):
            return False
        if lancamento.status == StatusLancamento.CANCELADO:
            return False
        return self.repository.atualizar_status(lancamento_id, StatusLancamento.CANCELADO)

    def restaurar_lancamento(self, user_id: str, lancamento_id: str) -> bool:
        """Restaura um lançamento excluído logicamente."""
        lancamento = self.repository.buscar_por_id(lancamento_id)
        if not lancamento or lancamento.user_id != str(user_id):
            return False
        if lancamento.status != StatusLancamento.CANCELADO:
            return False
        return self.repository.atualizar_status(lancamento_id, StatusLancamento.CONFIRMADO)

    def excluir_definitivamente(self, user_id: str, lancamento_id: str) -> bool:
        """Apaga definitivamente um lançamento do usuário."""
        lancamento = self.repository.buscar_por_id(lancamento_id)
        if not lancamento or lancamento.user_id != str(user_id):
            return False
        return self.repository.excluir(lancamento_id)

    def confirmar_ultimo_pendente(self, user_id: str) -> Lancamento | None:
        """Confirma o pendente mais recente do usuário."""
        pendentes = self.repository.listar_pendentes(str(user_id))
        if not pendentes:
            return None

        ultimo = pendentes[0]
        if not self.confirmar_pendente(ultimo.id):
            return None
        return self.repository.buscar_por_id(ultimo.id)

    def resolver_pendente(
        self,
        user_id: str,
        tipo: str,
        grupo: str,
    ) -> Lancamento | None:
        """Reclassifica e confirma o pendente mais recente do usuário."""
        pendentes = self.repository.listar_pendentes(str(user_id))
        if not pendentes:
            return None

        ultimo = pendentes[0]
        if not self.repository.atualizar_classificacao(ultimo.id, tipo, grupo):
            return None
        if not self.repository.atualizar_status(ultimo.id, StatusLancamento.CONFIRMADO):
            return None
        return self.repository.buscar_por_id(ultimo.id)

    def corrigir_valor(self, lancamento_id: str, novo_valor_centavos: int) -> bool:
        """Corrige valor de um lançamento."""
        lancamento = self.repository.buscar_por_id(lancamento_id)
        if not lancamento:
            return False
        if lancamento.status == StatusLancamento.CANCELADO:
            return False
        return self.repository.atualizar_valor(lancamento_id, novo_valor_centavos)

    def _criar_lancamento(
        self,
        cls: ClassificacaoLancamento,
        user_id: str,
        update_id: int,
        message_id: int,
        status: StatusLancamento = StatusLancamento.CONFIRMADO,
    ) -> Lancamento:
        """Cria objeto Lancamento a partir da classificação."""
        return Lancamento(
            id=str(uuid.uuid4()),
            user_id=user_id,
            telegram_update_id=update_id,
            telegram_message_id=message_id,
            tipo=cls.tipo,
            grupo=cls.grupo,
            subgrupo=cls.subgrupo,
            descricao=cls.descricao,
            valor_centavos=cls.valor_centavos,
            moeda=cls.moeda,
            data_lancamento=cls.data_lancamento,
            data_hora_criacao=datetime.now(),
            status=status,
            classificacao_modelo=self.settings.ai_model,
        )

    def _criar_pendente(
        self,
        cls: ClassificacaoLancamento,
        user_id: str,
        update_id: int,
        message_id: int,
    ) -> Lancamento:
        """Cria lançamento pendente de confirmação."""
        lancamento = self._criar_lancamento(
            cls, user_id, update_id, message_id, StatusLancamento.PENDENTE
        )
        self.repository.salvar(lancamento)
        return lancamento
