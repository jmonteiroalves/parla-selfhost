"""Fixtures compartilhadas para testes."""

import os

# Define variáveis de ambiente ANTES de importar qualquer módulo da app
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-token")
os.environ.setdefault("TELEGRAM_WEBHOOK_SECRET", "test-secret")
os.environ.setdefault("TELEGRAM_USER_ID", "123456789")
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "test-project")
os.environ.setdefault("FIREBASE_PROJECT_ID", "test-project")

import pytest

from app.config import Settings
from app.services.lancamento_service import LancamentoService
from app.services.report_service import ReportService


@pytest.fixture
def settings():
    """Configuração de teste sem credenciais reais."""
    return Settings(
        telegram_bot_token="test-token",
        telegram_webhook_secret="test-secret",
        telegram_user_id=123456789,
        google_cloud_project="test-project",
        region="southamerica-east1",
        ai_model="test-model",
    )


@pytest.fixture
def repository(settings):
    """Repositório mockado."""

    class MockRepo:
        def __init__(self):
            self.lancamentos = []
            self._proximo_id = 1

        def salvar(self, lancamento):
            self.lancamentos.append(lancamento)
            return lancamento.id

        def buscar_por_id(self, lancamento_id):
            for lanc in self.lancamentos:
                if lanc.id == lancamento_id:
                    return lanc
            return None

        def buscar_por_update_id(self, update_id):
            for lanc in self.lancamentos:
                if lanc.telegram_update_id == update_id:
                    return lanc
            return None

        def listar_do_usuario(self, user_id):
            return [lanc for lanc in self.lancamentos if lanc.user_id == str(user_id)]

        def buscar_por_prefixo(self, user_id, prefixo, limite=5):
            prefixo = prefixo.strip().lower()
            candidatos = [
                lanc
                for lanc in self.listar_do_usuario(user_id)
                if lanc.id.lower().startswith(prefixo)
            ]
            candidatos.sort(key=lambda lanc: lanc.data_hora_criacao, reverse=True)
            return candidatos[:limite]

        def excluir(self, lancamento_id):
            for indice, lanc in enumerate(self.lancamentos):
                if lanc.id == lancamento_id:
                    del self.lancamentos[indice]
                    return True
            return False

        def listar_por_mes(self, user_id, mes_referencia, tipo=None, limite=100):
            resultado = [
                lanc
                for lanc in self.lancamentos
                if lanc.user_id == str(user_id)
                and lanc.mes_referencia == mes_referencia
                and lanc.status.value == "CONFIRMADO"
            ]
            if tipo:
                resultado = [lanc for lanc in resultado if lanc.tipo == tipo]
            return resultado[:limite]

        def listar_ultimos(self, user_id, limite=10):
            resultado = [
                lanc
                for lanc in self.lancamentos
                if lanc.user_id == str(user_id) and lanc.status.value == "CONFIRMADO"
            ]
            return resultado[:limite]

        def listar_pendentes(self, user_id):
            return [
                lanc
                for lanc in self.lancamentos
                if lanc.user_id == str(user_id) and lanc.status.value == "PENDENTE"
            ]

        def atualizar_status(self, lancamento_id, status):
            lanc = self.buscar_por_id(lancamento_id)
            if lanc:
                lanc.status = status
                return True
            return False

        def atualizar_valor(self, lancamento_id, novo_valor_centavos):
            lanc = self.buscar_por_id(lancamento_id)
            if lanc:
                lanc.valor_centavos = novo_valor_centavos
                return True
            return False

        def atualizar_classificacao(self, lancamento_id, tipo, grupo):
            lanc = self.buscar_por_id(lancamento_id)
            if lanc:
                lanc.tipo = tipo
                lanc.grupo = grupo
                return True
            return False

        def listar_todos(self, user_id):
            return [
                lanc
                for lanc in self.lancamentos
                if lanc.user_id == str(user_id) and lanc.status.value == "CONFIRMADO"
            ]

        def agregar_por_mes(self, user_id, mes_referencia):
            lancamentos = self.listar_por_mes(user_id, mes_referencia)
            total_despesa = sum(
                lanc.valor_centavos for lanc in lancamentos if lanc.tipo == "DESPESA"
            )
            total_receita = sum(
                lanc.valor_centavos for lanc in lancamentos if lanc.tipo == "RECEITA"
            )
            total_aporte = sum(lanc.valor_centavos for lanc in lancamentos if lanc.tipo == "APORTE")
            total_resgate = sum(
                lanc.valor_centavos for lanc in lancamentos if lanc.tipo == "RESGATE"
            )
            return {
                "despesa_centavos": total_despesa,
                "receita_centavos": total_receita,
                "saldo_centavos": total_receita - total_despesa,
                "aporte_centavos": total_aporte,
                "resgate_centavos": total_resgate,
                "aporte_liquido_centavos": total_aporte - total_resgate,
                "quantidade_aportes": sum(1 for lanc in lancamentos if lanc.tipo == "APORTE"),
                "quantidade_resgates": sum(1 for lanc in lancamentos if lanc.tipo == "RESGATE"),
                "quantidade": len(lancamentos),
            }

        def saldo_investimentos(self, user_id):
            saldo = 0
            for lanc in self.listar_todos(user_id):
                if lanc.tipo == "APORTE":
                    saldo += lanc.valor_centavos
                elif lanc.tipo == "RESGATE":
                    saldo -= lanc.valor_centavos
            return saldo

    return MockRepo()


@pytest.fixture
def classificador_mock():
    """Classificador mockado que retorna resultados previsíveis."""

    class MockClassificador:
        def __init__(self):
            self.chamadas = []

        def classificar(self, mensagem, data_referencia, timezone="America/Sao_Paulo"):

            from app.domain.classification import ClassificacaoLancamento

            self.chamadas.append(mensagem)

            # Mapeamento de mensagens de teste
            if "saquei" in mensagem.lower() or "resgatei" in mensagem.lower():
                return ClassificacaoLancamento(
                    tipo="RESGATE",
                    grupo="INVESTIMENTOS",
                    descricao="Resgate",
                    valor_centavos=10000,
                    moeda="BRL",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.95,
                    precisa_confirmacao=False,
                )
            elif "investi" in mensagem.lower() or "apliquei" in mensagem.lower():
                return ClassificacaoLancamento(
                    tipo="APORTE",
                    grupo="INVESTIMENTOS",
                    descricao="Aporte",
                    valor_centavos=100000,
                    moeda="BRL",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.95,
                    precisa_confirmacao=False,
                )
            elif "almoço" in mensagem.lower():
                return ClassificacaoLancamento(
                    tipo="DESPESA",
                    grupo="ALIMENTACAO",
                    descricao="Almoço",
                    valor_centavos=2500,
                    moeda="BRL",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.95,
                    precisa_confirmacao=False,
                )
            elif "salário" in mensagem.lower() or "salario" in mensagem.lower():
                return ClassificacaoLancamento(
                    tipo="RECEITA",
                    grupo="SALARIO",
                    descricao="Salário",
                    valor_centavos=450000,
                    moeda="BRL",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.95,
                    precisa_confirmacao=False,
                )
            elif "internet" in mensagem.lower() and "ontem" in mensagem.lower():
                ontem = data_referencia.replace(day=data_referencia.day - 1)
                return ClassificacaoLancamento(
                    tipo="DESPESA",
                    grupo="CONTASESERVICOS",
                    descricao="Internet",
                    valor_centavos=12050,
                    moeda="BRL",
                    data_lancamento=ontem.strftime("%Y-%m-%d"),
                    confianca=0.95,
                    precisa_confirmacao=False,
                )
            elif "supermercado" in mensagem.lower():
                return ClassificacaoLancamento(
                    tipo="DESPESA",
                    grupo="COMPRAS",
                    descricao="Supermercado",
                    valor_centavos=125090,
                    moeda="BRL",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.95,
                    precisa_confirmacao=False,
                )
            elif "dólares" in mensagem.lower() or "dolares" in mensagem.lower():
                return ClassificacaoLancamento(
                    tipo="DESPESA",
                    grupo="COMPRAS",
                    descricao="Compra em dólares",
                    valor_centavos=12500,
                    moeda="USD",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.90,
                    precisa_confirmacao=True,
                    motivo_confirmacao="Valor em moeda estrangeira",
                )
            elif mensagem.strip().lower() == "paguei 25.":
                return ClassificacaoLancamento(
                    tipo="DESPESA",
                    grupo="OUTROS",
                    descricao="Pagamento",
                    valor_centavos=2500,
                    moeda="BRL",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.70,
                    precisa_confirmacao=True,
                    motivo_confirmacao="Descrição ausente",
                )
            elif "recebi 100" in mensagem.lower() and "gastei 40" in mensagem.lower():
                return ClassificacaoLancamento(
                    tipo="RECEITA",
                    grupo="OUTROS",
                    descricao="Recebimento",
                    valor_centavos=10000,
                    moeda="BRL",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.80,
                    precisa_confirmacao=True,
                    motivo_confirmacao="Múltiplas operações detectadas",
                    multiplos_lancamentos=True,
                )
            elif "olá" in mensagem.lower() or "oi" == mensagem.strip().lower():
                return None  # Sem valor monetário
            else:
                return ClassificacaoLancamento(
                    tipo="DESPESA",
                    grupo="OUTROS",
                    descricao="Despesa diversa",
                    valor_centavos=0,
                    moeda="BRL",
                    data_lancamento=data_referencia.strftime("%Y-%m-%d"),
                    confianca=0.50,
                    precisa_confirmacao=True,
                    motivo_confirmacao="Não foi possível identificar o valor",
                )

        def classificar_com_retry(self, mensagem, data_referencia, max_retries=2):
            return self.classificar(mensagem, data_referencia)

    return MockClassificador()


@pytest.fixture
def lancamento_service(settings, repository, classificador_mock):
    return LancamentoService(settings, repository, classificador_mock)


@pytest.fixture
def report_service(settings, repository):
    return ReportService(settings, repository)
