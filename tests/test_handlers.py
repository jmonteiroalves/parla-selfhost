"""Testes dos handlers de comandos do Telegram."""

from datetime import datetime, timedelta

import pytest

from app.config import Settings
from app.domain.models import Lancamento, StatusLancamento
from app.repositories.firestore_repo import LancamentoRepository
from app.services.lancamento_service import LancamentoService
from app.services.report_service import ReportService
from app.telegram.handlers import TelegramHandlers


class RepositorioEstrito:
    """Repositório que compara user_id sem coerção, como o Firestore real."""

    def __init__(self, lancamentos):
        self.lancamentos = lancamentos
        self.user_ids_consultados = []

    def listar_ultimos(self, user_id, limite=10):
        self.user_ids_consultados.append(user_id)
        resultado = [
            lanc
            for lanc in self.lancamentos
            if lanc.user_id == user_id and lanc.status == StatusLancamento.CONFIRMADO
        ]
        resultado.sort(key=lambda lanc: lanc.data_hora_criacao, reverse=True)
        return resultado[:limite]


def _lancamento(descricao: str, user_id: str = "123456789", criado_em=None):
    return Lancamento(
        id=f"id-{descricao}",
        user_id=user_id,
        tipo="DESPESA",
        grupo="ALIMENTACAO",
        descricao=descricao,
        valor_centavos=2500,
        data_lancamento="2026-10-15",
        data_hora_criacao=criado_em or datetime.now(),
        status=StatusLancamento.CONFIRMADO,
    )


class TestComandoUltimos:
    @pytest.mark.asyncio
    async def test_ultimos_normaliza_user_id_para_string(self):
        """O Telegram envia user_id int; o Firestore guarda string."""
        settings = Settings(
            telegram_bot_token="test-token",
            telegram_webhook_secret="test-secret",
            telegram_user_id=123456789,
            google_cloud_project="test-project",
        )
        repositorio = RepositorioEstrito([_lancamento("Almoço")])
        handlers = TelegramHandlers(
            settings, lancamento_service=None, report_service=ReportService(settings, repositorio)
        )

        resposta = await handlers.processar_mensagem(
            texto="/ultimos",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=1,
            telegram_message_id=1,
        )

        assert repositorio.user_ids_consultados == ["123456789"]
        assert "Almoço" in resposta

    @pytest.mark.asyncio
    async def test_ultimos_mostra_id_completo_para_copiar(self):
        settings = Settings(
            telegram_bot_token="test-token",
            telegram_webhook_secret="test-secret",
            telegram_user_id=123456789,
            google_cloud_project="test-project",
        )
        lancamento = _lancamento("Almoço")
        lancamento.id = "1a2b3c4d-0000-4000-8000-123456789abc"
        handlers = TelegramHandlers(
            settings,
            lancamento_service=None,
            report_service=ReportService(settings, RepositorioEstrito([lancamento])),
        )

        resposta = await handlers.processar_mensagem(
            texto="/ultimos",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=2,
            telegram_message_id=2,
        )

        assert lancamento.id in resposta
        assert "..." not in resposta


class TestExclusaoPorId:
    ID = "1a2b3c4d-0000-4000-8000-123456789abc"

    def _montar(self, settings, repository, classificador_mock):
        repository.salvar(
            Lancamento(
                id=self.ID,
                user_id="123456789",
                tipo="DESPESA",
                grupo="ALIMENTACAO",
                descricao="Almoço",
                valor_centavos=2500,
                data_lancamento="2026-10-15",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )
        service = LancamentoService(settings, repository, classificador_mock)
        return TelegramHandlers(settings, service, ReportService(settings, repository))

    @pytest.mark.asyncio
    async def test_excluir_pede_confirmacao_e_nao_altera_antes(
        self, settings, repository, classificador_mock
    ):
        handlers = self._montar(settings, repository, classificador_mock)

        preview = await handlers.processar_mensagem(
            texto=f"/excluir {self.ID[:8]}",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=30,
            telegram_message_id=30,
        )

        assert "confirme" in preview
        assert self.ID in preview
        assert repository.buscar_por_id(self.ID).status == StatusLancamento.CONFIRMADO

    @pytest.mark.asyncio
    async def test_excluir_confirmado_some_dos_relatorios_e_restaura(
        self, settings, repository, classificador_mock
    ):
        handlers = self._montar(settings, repository, classificador_mock)

        resposta = await handlers.processar_mensagem(
            texto=f"/excluir {self.ID[:8]} confirmar",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=31,
            telegram_message_id=31,
        )

        assert "Lançamento excluído" in resposta
        assert "/restaurar" in resposta
        assert repository.buscar_por_id(self.ID).status == StatusLancamento.CANCELADO
        assert repository.listar_ultimos("123456789") == []

        restaurado = await handlers.processar_mensagem(
            texto=f"/restaurar {self.ID[:8]}",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=32,
            telegram_message_id=32,
        )

        assert "restaurado" in restaurado
        assert repository.buscar_por_id(self.ID).status == StatusLancamento.CONFIRMADO

    @pytest.mark.asyncio
    async def test_prefixo_ambiguo_pede_mais_caracteres(
        self, settings, repository, classificador_mock
    ):
        segundo_id = "1a2b3c4d-1111-4000-8000-123456789abc"
        repository.salvar(
            Lancamento(
                id=segundo_id,
                user_id="123456789",
                tipo="RECEITA",
                grupo="SALARIO",
                descricao="Salário",
                valor_centavos=450000,
                data_lancamento="2026-10-05",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
            )
        )
        handlers = self._montar(settings, repository, classificador_mock)

        resposta = await handlers.processar_mensagem(
            texto="/excluir 1a2b3c4d confirmar",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=33,
            telegram_message_id=33,
        )

        assert "Mais de um" in resposta
        assert self.ID in resposta and segundo_id in resposta
        assert repository.buscar_por_id(self.ID).status == StatusLancamento.CONFIRMADO
        assert repository.buscar_por_id(segundo_id).status == StatusLancamento.CONFIRMADO

    @pytest.mark.asyncio
    async def test_excluir_definitivo_so_apos_confirmacao(
        self, settings, repository, classificador_mock
    ):
        handlers = self._montar(settings, repository, classificador_mock)

        preview = await handlers.processar_mensagem(
            texto=f"/excluir_definitivo {self.ID[:8]}",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=34,
            telegram_message_id=34,
        )
        assert "não pode ser desfeita" in preview
        assert repository.buscar_por_id(self.ID) is not None

        resposta = await handlers.processar_mensagem(
            texto=f"/excluir_definitivo {self.ID[:8]} confirmar",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=35,
            telegram_message_id=35,
        )
        assert "definitivamente" in resposta
        assert repository.buscar_por_id(self.ID) is None

    @pytest.mark.asyncio
    async def test_exclusao_em_linguagem_natural_nao_chama_ia(
        self, settings, repository, classificador_mock
    ):
        handlers = self._montar(settings, repository, classificador_mock)

        resposta = await handlers.processar_mensagem(
            texto=f"exclua a movimentação do id: {self.ID[:9]}",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=36,
            telegram_message_id=36,
        )

        assert "confirme" in resposta
        assert self.ID in resposta
        assert classificador_mock.chamadas == []
        assert repository.buscar_por_id(self.ID).status == StatusLancamento.CONFIRMADO

    @pytest.mark.asyncio
    async def test_exclusao_natural_sem_id_orienta_sem_registrar(
        self, settings, repository, classificador_mock
    ):
        handlers = self._montar(settings, repository, classificador_mock)

        resposta = await handlers.processar_mensagem(
            texto="exclua a movimentação de ontem",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=37,
            telegram_message_id=37,
        )

        assert "informe o ID" in resposta
        assert classificador_mock.chamadas == []

    def test_servico_nao_exclui_lancamento_de_outro_usuario(
        self, settings, repository, classificador_mock
    ):
        self._montar(settings, repository, classificador_mock)
        service = LancamentoService(settings, repository, classificador_mock)

        assert service.excluir_lancamento("999", self.ID) is False
        assert service.excluir_definitivamente("999", self.ID) is False
        assert repository.buscar_por_id(self.ID) is not None


class TestComandoInvestimentos:
    @pytest.mark.asyncio
    async def test_investimentos_mostra_aportes_resgates_e_saldo(
        self, settings, report_service, repository
    ):
        from app.domain.models import Lancamento, StatusLancamento

        repository.salvar(
            Lancamento(
                id="aporte",
                user_id="123456789",
                tipo="APORTE",
                grupo="INVESTIMENTOS",
                descricao="Aporte",
                valor_centavos=100000,
                data_lancamento="2026-10-01",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )
        repository.salvar(
            Lancamento(
                id="resgate",
                user_id="123456789",
                tipo="RESGATE",
                grupo="INVESTIMENTOS",
                descricao="Resgate",
                valor_centavos=10000,
                data_lancamento="2026-10-15",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )

        handlers = TelegramHandlers(
            settings, lancamento_service=None, report_service=report_service
        )
        resposta = await handlers.processar_mensagem(
            texto="/investimentos 2026-10",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=2,
            telegram_message_id=2,
        )

        assert "Investimentos de outubro/2026" in resposta
        assert "Aportes: R$ 1.000,00" in resposta
        assert "Resgates: R$ 100,00" in resposta
        assert "Resultado do mês: R$ 900,00" in resposta
        assert "Saldo acumulado" in resposta

    @pytest.mark.asyncio
    async def test_investimentos_rejeita_mes_invalido(self, settings, report_service):
        handlers = TelegramHandlers(
            settings, lancamento_service=None, report_service=report_service
        )
        resposta = await handlers.processar_mensagem(
            texto="/investimentos 2026-13",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=3,
            telegram_message_id=3,
        )

        assert "AAAA-MM" in resposta

    @pytest.mark.asyncio
    async def test_categorias_mostra_aporte(self, settings, report_service):
        handlers = TelegramHandlers(
            settings, lancamento_service=None, report_service=report_service
        )
        resposta = await handlers.processar_mensagem(
            texto="/categorias",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=4,
            telegram_message_id=4,
        )

        assert "Aportes / Investimentos" in resposta
        assert "Investimentos" in resposta


class ClassificadorAmbiguo:
    """Classifica qualquer valor como pendente entre despesa e investimento."""

    def classificar_com_retry(self, mensagem, data_referencia, max_retries=2):
        from app.domain.classification import ClassificacaoLancamento

        return ClassificacaoLancamento(
            tipo="DESPESA",
            grupo="OUTROS",
            descricao="Valor ambíguo",
            valor_centavos=10000,
            moeda="BRL",
            data_lancamento=data_referencia.strftime("%Y-%m-%d"),
            confianca=0.5,
            precisa_confirmacao=True,
            motivo_confirmacao="Confirme se é despesa ou investimento",
        )


class TestAmbiguidadeDespesaInvestimento:
    @pytest.mark.asyncio
    async def test_pergunta_e_reclassifica_como_investimento(self, settings, repository):
        service = LancamentoService(settings, repository, ClassificadorAmbiguo())
        handlers = TelegramHandlers(settings, service, ReportService(settings, repository))

        pergunta = await handlers.processar_mensagem(
            texto="Guardei 100",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=20,
            telegram_message_id=20,
        )
        assert "/despesa" in pergunta
        assert "/investimento" in pergunta
        assert "/resgate" in pergunta

        confirmacao = await handlers.processar_mensagem(
            texto="/investimento",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=21,
            telegram_message_id=21,
        )
        assert "Aporte" in confirmacao

        lancamento = repository.listar_ultimos("123456789")[0]
        assert lancamento.tipo == "APORTE"
        assert lancamento.grupo == "INVESTIMENTOS"
        assert lancamento.status == StatusLancamento.CONFIRMADO

    @pytest.mark.asyncio
    async def test_resposta_curta_tambem_reclassifica(self, settings, repository):
        service = LancamentoService(settings, repository, ClassificadorAmbiguo())
        handlers = TelegramHandlers(settings, service, ReportService(settings, repository))

        await handlers.processar_mensagem(
            texto="Guardei 100",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=22,
            telegram_message_id=22,
        )
        confirmacao = await handlers.processar_mensagem(
            texto="é despesa",
            chat_id=1,
            user_id=123456789,
            telegram_update_id=23,
            telegram_message_id=23,
        )

        assert "Despesa" in confirmacao
        lancamento = repository.listar_ultimos("123456789")[0]
        assert lancamento.tipo == "DESPESA"
        assert lancamento.grupo == "OUTROS"
        assert lancamento.status == StatusLancamento.CONFIRMADO


# --- Firestore fake: garante consultas sem order_by (sem índice composto) ---


class FakeDocumento:
    def __init__(self, doc_id: str, data: dict):
        self.id = doc_id
        self._data = data

    def to_dict(self):
        return dict(self._data)


class FakeDocumentoRef:
    """Referência mínima para buscar/apagar um documento no fake."""

    def __init__(self, documentos, doc_id, documento):
        self._documentos = documentos
        self.id = doc_id
        self._documento = documento

    def get(self):
        existente = self._documento is not None
        return FakeDocumentoSnapshot(self.id, self._documento, existente)

    def delete(self):
        if self._documento is not None:
            self._documentos.remove(self._documento)

    def update(self, dados):
        if self._documento is not None:
            self._documento._data.update(dados)


class FakeDocumentoSnapshot:
    def __init__(self, doc_id, documento, existente):
        self.id = doc_id
        self._documento = documento
        self.exists = existente

    def to_dict(self):
        return dict(self._documento._data)


class FakeQuery:
    def __init__(self, documentos, filtros=()):
        self._documentos = documentos
        self._filtros = filtros

    def where(self, campo, operador, valor):
        assert operador == "==", f"esperado filtro de igualdade, veio {operador}"
        return FakeQuery(self._documentos, self._filtros + ((campo, valor),))

    def order_by(self, *args, **kwargs):
        raise AssertionError("consulta não deve usar order_by (exigiria índice composto)")

    def stream(self):
        for doc in self._documentos:
            if all(doc._data.get(campo) == valor for campo, valor in self._filtros):
                yield doc


class FakeCollection(FakeQuery):
    def document(self, doc_id):
        documento = next((doc for doc in self._documentos if doc.id == doc_id), None)
        return FakeDocumentoRef(self._documentos, doc_id, documento)


class FakeFirestore:
    def __init__(self, documentos):
        self._documentos = documentos

    def collection(self, nome):
        return FakeCollection(self._documentos)


def _repo_com_documentos(*lancamentos) -> LancamentoRepository:
    settings = Settings(
        telegram_bot_token="test-token",
        telegram_webhook_secret="test-secret",
        telegram_user_id=123456789,
        google_cloud_project="test-project",
    )
    repo = LancamentoRepository(settings)
    repo._db = FakeFirestore([FakeDocumento(item.id, item.to_firestore()) for item in lancamentos])
    return repo


class TestRepositorioSemIndiceComposto:
    def test_listar_ultimos_filtra_ordena_e_limita_em_memoria(self):
        agora = datetime(2026, 10, 15, 12, 0, 0)
        antigo = _lancamento("Antigo", criado_em=agora - timedelta(days=2))
        recente = _lancamento("Recente", criado_em=agora)
        pendente = _lancamento("Pendente", criado_em=agora + timedelta(hours=1))
        pendente.status = StatusLancamento.PENDENTE
        outro_usuario = _lancamento("Outro", user_id="999", criado_em=agora)

        repo = _repo_com_documentos(antigo, recente, pendente, outro_usuario)
        # int de propósito: o repositório também normaliza
        resultado = repo.listar_ultimos(123456789, limite=10)

        assert [item.descricao for item in resultado] == ["Recente", "Antigo"]

    def test_listar_por_mes_sem_order_by(self):
        lanc = _lancamento("Almoço")
        lanc.mes_referencia = "2026-10"
        repo = _repo_com_documentos(lanc)

        resultado = repo.listar_por_mes("123456789", "2026-10", tipo="DESPESA")

        assert [item.descricao for item in resultado] == ["Almoço"]

    def test_listar_pendentes_sem_order_by(self):
        pendente = _lancamento("Pendente")
        pendente.status = StatusLancamento.PENDENTE
        repo = _repo_com_documentos(pendente)

        resultado = repo.listar_pendentes("123456789")

        assert [item.descricao for item in resultado] == ["Pendente"]

    def test_buscar_por_prefixo_ignora_outro_usuario(self):
        proprio = _lancamento("Próprio")
        proprio.id = "abcdef12-0000-4000-8000-123456789abc"
        alheio = _lancamento("Alheio", user_id="999")
        alheio.id = "abcdef12-1111-4000-8000-123456789abc"
        repo = _repo_com_documentos(proprio, alheio)

        resultado = repo.buscar_por_prefixo("123456789", "abcdef12")

        assert [item.descricao for item in resultado] == ["Próprio"]

    def test_excluir_apaga_documento(self):
        lanc = _lancamento("Almoço")
        repo = _repo_com_documentos(lanc)

        assert repo.excluir(lanc.id) is True
        assert repo.buscar_por_id(lanc.id) is None

    def test_logicamente_excluido_sai_das_consultas_mas_continua_por_id(self):
        lanc = _lancamento("Almoço")
        repo = _repo_com_documentos(lanc)

        assert repo.atualizar_status(lanc.id, StatusLancamento.CANCELADO)
        assert repo.listar_ultimos("123456789") == []
        assert repo.buscar_por_id(lanc.id) is not None
