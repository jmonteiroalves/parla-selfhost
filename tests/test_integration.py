"""Teste de integração do fluxo completo com dependências simuladas."""

from datetime import datetime

import pytest


class TestIntegracaoFluxoCompleto:
    """
    Teste de integração: mensagem do usuário → classificação → persistência → resposta.

    Usa mocks para não depender de credenciais GCP ou chamadas pagas de IA.
    """

    @pytest.mark.asyncio
    async def test_fluxo_completo_despesa_simples(self, lancamento_service, classificador_mock):
        """
        Fluxo: usuário envia "Gastei R$ 25 no almoço." → bot confirma lançamento.
        """
        # 1. Usuário envia mensagem
        mensagem = "Gastei R$ 25 no almoço."

        # 2. Sistema processa
        resultado = lancamento_service.registrar_de_mensagem(
            mensagem,
            telegram_update_id=1001,
            telegram_message_id=5001,
            user_id="123456789",
        )

        # 3. Verifica resultado
        assert resultado["status"] == "confirmado"
        lancamento = resultado["lancamento"]

        # 4. Verifica dados persistidos
        assert lancamento.tipo == "DESPESA"
        assert lancamento.grupo == "ALIMENTACAO"
        assert lancamento.valor_centavos == 2500
        assert lancamento.moeda == "BRL"
        assert lancamento.status.value == "CONFIRMADO"
        assert lancamento.user_id == "123456789"
        assert lancamento.telegram_update_id == 1001
        assert lancamento.versao_schema == 1

        # 5. Verifica que IA foi chamada uma vez
        assert len(classificador_mock.chamadas) == 1

    @pytest.mark.asyncio
    async def test_fluxo_completo_receita(self, lancamento_service, classificador_mock):
        """
        Fluxo: usuário envia "Recebi R$ 4.500 de salário." → bot confirma.
        """
        mensagem = "Recebi R$ 4.500 de salário."

        resultado = lancamento_service.registrar_de_mensagem(
            mensagem,
            telegram_update_id=1002,
            telegram_message_id=5002,
            user_id="123456789",
        )

        assert resultado["status"] == "confirmado"
        assert resultado["lancamento"].tipo == "RECEITA"
        assert resultado["lancamento"].valor_centavos == 450000

    @pytest.mark.asyncio
    async def test_fluxo_pendente_confirmacao(self, lancamento_service):
        """
        Fluxo: mensagem ambígua → pendente → usuário confirma → confirmado.
        """
        # 1. Mensagem ambígua
        resultado = lancamento_service.registrar_de_mensagem(
            "Paguei 25.",
            telegram_update_id=1003,
            telegram_message_id=5003,
            user_id="123456789",
        )
        assert resultado["status"] == "pendente"
        lancamento_id = resultado["lancamento_id"]

        # 2. Usuário confirma
        confirmado = lancamento_service.confirmar_pendente(lancamento_id)
        assert confirmado is True

        # 3. Verifica status final
        lancamento = lancamento_service.repository.buscar_por_id(lancamento_id)
        assert lancamento.status.value == "CONFIRMADO"

    @pytest.mark.asyncio
    async def test_fluxo_pendente_cancelamento(self, lancamento_service):
        """
        Fluxo: mensagem ambígua → pendente → usuário cancela → cancelado.
        """
        resultado = lancamento_service.registrar_de_mensagem(
            "Paguei 25.",
            telegram_update_id=1004,
            telegram_message_id=5004,
            user_id="123456789",
        )
        assert resultado["status"] == "pendente"
        lancamento_id = resultado["lancamento_id"]

        cancelado = lancamento_service.cancelar_pendente(lancamento_id)
        assert cancelado is True

        lancamento = lancamento_service.repository.buscar_por_id(lancamento_id)
        assert lancamento.status.value == "CANCELADO"

    @pytest.mark.asyncio
    async def test_fluxo_correcao_valor(self, lancamento_service):
        """
        Fluxo: lançamento registrado → usuário corrige valor → valor atualizado.
        """
        # 1. Registra lançamento
        resultado = lancamento_service.registrar_de_mensagem(
            "Gastei R$ 25 no almoço.",
            telegram_update_id=1005,
            telegram_message_id=5005,
            user_id="123456789",
        )
        assert resultado["status"] == "confirmado"
        lancamento_id = resultado["lancamento"].id
        assert resultado["lancamento"].valor_centavos == 2500

        # 2. Corrige valor
        corrigido = lancamento_service.corrigir_valor(lancamento_id, 3500)
        assert corrigido is True

        # 3. Verifica correção
        lancamento = lancamento_service.repository.buscar_por_id(lancamento_id)
        assert lancamento.valor_centavos == 3500

    @pytest.mark.asyncio
    async def test_fluxo_idempotencia(self, lancamento_service):
        """
        Fluxo: mesmo webhook reprocessado → não cria duplicata.
        """
        # 1. Primeira processamento
        resultado1 = lancamento_service.registrar_de_mensagem(
            "Gastei R$ 25 no almoço.",
            telegram_update_id=1006,
            telegram_message_id=5006,
            user_id="123456789",
        )
        assert resultado1["status"] == "confirmado"

        # 2. Telegram reenvia mesmo update
        resultado2 = lancamento_service.registrar_de_mensagem(
            "Gastei R$ 25 no almoço.",
            telegram_update_id=1006,
            telegram_message_id=5006,
            user_id="123456789",
        )
        assert resultado2["status"] == "duplicado"

        # 3. Verifica que só existe um lançamento
        lancamentos = lancamento_service.repository.listar_por_mes(
            "123456789", datetime.now().strftime("%Y-%m")
        )
        assert len(lancamentos) == 1

    @pytest.mark.asyncio
    async def test_fluxo_multiplas_operacoes_pede_confirmacao(self, lancamento_service):
        """
        Fluxo: "Recebi 100 e gastei 40." → detecta múltiplas → pede confirmação.
        """
        resultado = lancamento_service.registrar_de_mensagem(
            "Recebi 100 e gastei 40.",
            telegram_update_id=1007,
            telegram_message_id=5007,
            user_id="123456789",
        )
        # Múltiplas operações devem gerar pendente
        assert resultado["status"] == "pendente"
