"""Repositório Firestore para lançamentos financeiros.

As consultas usam apenas filtros de igualdade (`==`) e fazem ordenação/limite
em memória. Isso evita a necessidade de índices compostos no Firestore e
impede que comandos como `/ultimos` quebrem com FAILED_PRECONDITION quando o
índice não foi provisionado. Para o volume de uma aplicação pessoal, o custo
de leitura é irrelevante.
"""

import logging
from datetime import UTC, datetime

from google.cloud import firestore

from app.config import Settings
from app.domain.models import Lancamento, StatusLancamento

logger = logging.getLogger(__name__)


def _chave_criacao(lancamento: Lancamento) -> datetime:
    """Chave de ordenação tolerante a datetimes naive/aware."""
    dt = lancamento.data_hora_criacao
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class LancamentoRepository:
    """Acesso a dados de lançamentos no Firestore."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._db = None

    def _get_db(self) -> firestore.Client:
        """Inicializa cliente Firestore lazy."""
        if self._db is None:
            self._db = firestore.Client(project=self.settings.project)
        return self._db

    def _collection(self):
        return self._get_db().collection(self.settings.firestore_collection)

    def salvar(self, lancamento: Lancamento) -> str:
        """Salva um lançamento. Retorna o ID."""
        doc_ref = self._collection().document(lancamento.id)
        doc_ref.set(lancamento.to_firestore())
        logger.info("Lançamento salvo: id=%s tipo=%s", lancamento.id, lancamento.tipo)
        return lancamento.id

    def buscar_por_id(self, lancamento_id: str) -> Lancamento | None:
        """Busca lançamento por ID."""
        doc = self._collection().document(lancamento_id).get()
        if doc.exists:
            return Lancamento.from_firestore(doc.id, doc.to_dict())
        return None

    def buscar_por_prefixo(
        self,
        user_id: str,
        prefixo: str,
        limite: int = 5,
    ) -> list[Lancamento]:
        """Busca lançamentos do usuário cujo ID começa pelo prefixo informado.

        O ID é um UUID; aceitar um prefixo evita exigir que o usuário copie os
        36 caracteres. O Firestore não consulta prefixo, então filtramos em
        memória — adequado ao volume de uma aplicação pessoal.
        """
        prefixo = prefixo.strip().lower()
        if not prefixo:
            return []
        candidatos = [
            lanc for lanc in self.listar_do_usuario(user_id) if lanc.id.lower().startswith(prefixo)
        ]
        candidatos.sort(key=_chave_criacao, reverse=True)
        return candidatos[:limite]

    def listar_do_usuario(self, user_id: str) -> list[Lancamento]:
        """Lista todos os lançamentos do usuário, inclusive cancelados."""
        query = self._collection().where("user_id", "==", str(user_id))
        return [Lancamento.from_firestore(doc.id, doc.to_dict()) for doc in query.stream()]

    def excluir(self, lancamento_id: str) -> bool:
        """Apaga definitivamente um documento do Firestore."""
        try:
            self._collection().document(lancamento_id).delete()
            logger.info("Lançamento excluído definitivamente: id=%s", lancamento_id)
            return True
        except Exception as e:
            logger.error("Erro ao excluir %s: %s", lancamento_id, str(e))
            return False

    def buscar_por_update_id(self, update_id: int) -> Lancamento | None:
        """Verifica se já existe lançamento para este telegram_update_id."""
        query = self._collection().where("telegram_update_id", "==", update_id).limit(1)
        docs = list(query.stream())
        if docs:
            return Lancamento.from_firestore(docs[0].id, docs[0].to_dict())
        return None

    def listar_por_mes(
        self,
        user_id: str,
        mes_referencia: str,
        tipo: str | None = None,
        limite: int = 100,
    ) -> list[Lancamento]:
        """Lista lançamentos de um mês, opcionalmente filtrando por tipo.

        Filtros somente de igualdade; ordenação feita em memória para não
        depender de índice composto.
        """
        query = (
            self._collection()
            .where("user_id", "==", str(user_id))
            .where("mes_referencia", "==", mes_referencia)
            .where("status", "==", StatusLancamento.CONFIRMADO.value)
        )
        if tipo:
            query = query.where("tipo", "==", tipo)

        lancamentos = [Lancamento.from_firestore(doc.id, doc.to_dict()) for doc in query.stream()]
        lancamentos.sort(
            key=lambda lanc: (lanc.data_lancamento, _chave_criacao(lanc)),
            reverse=True,
        )
        return lancamentos[:limite]

    def listar_ultimos(
        self,
        user_id: str,
        limite: int = 10,
    ) -> list[Lancamento]:
        """Lista os últimos lançamentos."""
        query = (
            self._collection()
            .where("user_id", "==", str(user_id))
            .where("status", "==", StatusLancamento.CONFIRMADO.value)
        )
        lancamentos = [Lancamento.from_firestore(doc.id, doc.to_dict()) for doc in query.stream()]
        lancamentos.sort(key=_chave_criacao, reverse=True)
        return lancamentos[:limite]

    def listar_pendentes(self, user_id: str) -> list[Lancamento]:
        """Lista lançamentos pendentes de confirmação."""
        query = (
            self._collection()
            .where("user_id", "==", str(user_id))
            .where("status", "==", StatusLancamento.PENDENTE.value)
        )
        lancamentos = [Lancamento.from_firestore(doc.id, doc.to_dict()) for doc in query.stream()]
        lancamentos.sort(key=_chave_criacao, reverse=True)
        return lancamentos

    def atualizar_status(
        self,
        lancamento_id: str,
        status: StatusLancamento,
    ) -> bool:
        """Atualiza status de um lançamento."""
        try:
            doc_ref = self._collection().document(lancamento_id)
            doc_ref.update({"status": status.value})
            return True
        except Exception as e:
            logger.error("Erro ao atualizar status %s: %s", lancamento_id, str(e))
            return False

    def atualizar_valor(
        self,
        lancamento_id: str,
        novo_valor_centavos: int,
    ) -> bool:
        """Atualiza valor de um lançamento."""
        try:
            doc_ref = self._collection().document(lancamento_id)
            doc_ref.update({"valor_centavos": novo_valor_centavos})
            return True
        except Exception as e:
            logger.error("Erro ao atualizar valor %s: %s", lancamento_id, str(e))
            return False

    def atualizar_classificacao(
        self,
        lancamento_id: str,
        tipo: str,
        grupo: str,
    ) -> bool:
        """Atualiza tipo/grupo de um lançamento pendente."""
        try:
            doc_ref = self._collection().document(lancamento_id)
            doc_ref.update({"tipo": tipo, "grupo": grupo})
            return True
        except Exception as e:
            logger.error("Erro ao atualizar classificação %s: %s", lancamento_id, str(e))
            return False

    def listar_todos(self, user_id: str) -> list[Lancamento]:
        """Lista todos os lançamentos do usuário (para exportação)."""
        query = (
            self._collection()
            .where("user_id", "==", str(user_id))
            .where("status", "==", StatusLancamento.CONFIRMADO.value)
        )
        lancamentos = [Lancamento.from_firestore(doc.id, doc.to_dict()) for doc in query.stream()]
        lancamentos.sort(
            key=lambda lanc: (lanc.data_lancamento, _chave_criacao(lanc)),
            reverse=True,
        )
        return lancamentos

    def listar_todos_documentos(self) -> list[Lancamento]:
        """
        Lista TODOS os documentos da coleção (qualquer usuário/status).

        Usado pelo job de exportação para o BigQuery. Itera o stream completo
        sem filtros, para manter o espelho fiel ao Firestore.
        """
        return [
            Lancamento.from_firestore(doc.id, doc.to_dict()) for doc in self._collection().stream()
        ]

    def agregar_por_mes(
        self,
        user_id: str,
        mes_referencia: str,
    ) -> dict:
        """
        Agrega totais por tipo para um mês.

        Firestore não suporta SUM nativo; agregação é feita no backend.
        Para volume pessoal (centenas de lançamentos/mês), isto é eficiente.
        """
        lancamentos = self.listar_por_mes(user_id, mes_referencia, limite=10000)

        total_despesa = 0
        total_receita = 0
        total_aporte = 0
        total_resgate = 0
        quantidade_aportes = 0
        quantidade_resgates = 0
        for lanc in lancamentos:
            if lanc.tipo == "DESPESA":
                total_despesa += lanc.valor_centavos
            elif lanc.tipo == "RECEITA":
                total_receita += lanc.valor_centavos
            elif lanc.tipo == "APORTE":
                total_aporte += lanc.valor_centavos
                quantidade_aportes += 1
            elif lanc.tipo == "RESGATE":
                total_resgate += lanc.valor_centavos
                quantidade_resgates += 1

        return {
            "despesa_centavos": total_despesa,
            "receita_centavos": total_receita,
            "saldo_centavos": total_receita - total_despesa,
            "aporte_centavos": total_aporte,
            "resgate_centavos": total_resgate,
            "aporte_liquido_centavos": total_aporte - total_resgate,
            "quantidade_aportes": quantidade_aportes,
            "quantidade_resgates": quantidade_resgates,
            "quantidade": len(lancamentos),
        }

    def saldo_investimentos(self, user_id: str) -> int:
        """Saldo acumulado de investimentos: aportes menos resgates."""
        saldo = 0
        for lanc in self.listar_todos(user_id):
            if lanc.tipo == "APORTE":
                saldo += lanc.valor_centavos
            elif lanc.tipo == "RESGATE":
                saldo -= lanc.valor_centavos
        return saldo
