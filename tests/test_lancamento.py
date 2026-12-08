"""Testes de lançamentos via linguagem natural."""

import pytest


class TestLancamentos:
    """Testes de registro de lançamentos."""

    @pytest.mark.asyncio
    async def test_gastei_25_almoco(self, lancamento_service):
        """Testa: 'Gastei R$ 25 no almoço.'"""
        resultado = lancamento_service.registrar_de_mensagem(
            "Gastei R$ 25 no almoço.",
            telegram_update_id=1,
            telegram_message_id=100,
            user_id="123456789",
        )
        assert resultado["status"] == "confirmado"
        assert resultado["lancamento"].tipo == "DESPESA"
        assert resultado["lancamento"].valor_centavos == 2500
        assert resultado["lancamento"].grupo == "ALIMENTACAO"

    @pytest.mark.asyncio
    async def test_recebi_4500_salario(self, lancamento_service):
        """Testa: 'Recebi R$ 4.500 de salário.'"""
        resultado = lancamento_service.registrar_de_mensagem(
            "Recebi R$ 4.500 de salário.",
            telegram_update_id=2,
            telegram_message_id=101,
            user_id="123456789",
        )
        assert resultado["status"] == "confirmado"
        assert resultado["lancamento"].tipo == "RECEITA"
        assert resultado["lancamento"].valor_centavos == 450000
        assert resultado["lancamento"].grupo == "SALARIO"

    @pytest.mark.asyncio
    async def test_paguei_120_50_internet_ontem(self, lancamento_service):
        """Testa: 'Paguei R$ 120,50 de internet ontem.'"""
        resultado = lancamento_service.registrar_de_mensagem(
            "Paguei R$ 120,50 de internet ontem.",
            telegram_update_id=3,
            telegram_message_id=102,
            user_id="123456789",
        )
        assert resultado["status"] == "confirmado"
        assert resultado["lancamento"].tipo == "DESPESA"
        assert resultado["lancamento"].valor_centavos == 12050

    @pytest.mark.asyncio
    async def test_gastei_1250_90_supermercado(self, lancamento_service):
        """Testa: 'Gastei 1.250,90 no supermercado.'"""
        resultado = lancamento_service.registrar_de_mensagem(
            "Gastei 1.250,90 no supermercado.",
            telegram_update_id=4,
            telegram_message_id=103,
            user_id="123456789",
        )
        assert resultado["status"] == "confirmado"
        assert resultado["lancamento"].tipo == "DESPESA"
        assert resultado["lancamento"].valor_centavos == 125090

    @pytest.mark.asyncio
    async def test_gastei_25_dolares(self, lancamento_service):
        """Testa: 'Gastei 25 dólares em uma compra.'"""
        resultado = lancamento_service.registrar_de_mensagem(
            "Gastei 25 dólares em uma compra.",
            telegram_update_id=5,
            telegram_message_id=104,
            user_id="123456789",
        )
        # Moeda estrangeira deve pedir confirmação
        assert resultado["status"] == "pendente"

    @pytest.mark.asyncio
    async def test_paguei_25_sem_descricao(self, lancamento_service):
        """Testa: 'Paguei 25.' — descrição ausente."""
        resultado = lancamento_service.registrar_de_mensagem(
            "Paguei 25.",
            telegram_update_id=6,
            telegram_message_id=105,
            user_id="123456789",
        )
        # Sem descrição deve pedir confirmação
        assert resultado["status"] == "pendente"

    @pytest.mark.asyncio
    async def test_investi_registra_aporte(self, lancamento_service):
        """Testa: 'Investi R$ 1.000 este mês.'"""
        resultado = lancamento_service.registrar_de_mensagem(
            "Investi R$ 1.000 este mês.",
            telegram_update_id=13,
            telegram_message_id=111,
            user_id="123456789",
        )
        assert resultado["status"] == "confirmado"
        assert resultado["lancamento"].tipo == "APORTE"
        assert resultado["lancamento"].grupo == "INVESTIMENTOS"
        assert resultado["lancamento"].valor_centavos == 100000

    @pytest.mark.asyncio
    async def test_saquei_registra_resgate(self, lancamento_service):
        """Testa: 'Saquei R$ 100 do investimento.'"""
        resultado = lancamento_service.registrar_de_mensagem(
            "Saquei R$ 100 do investimento.",
            telegram_update_id=14,
            telegram_message_id=112,
            user_id="123456789",
        )
        assert resultado["status"] == "confirmado"
        assert resultado["lancamento"].tipo == "RESGATE"
        assert resultado["lancamento"].grupo == "INVESTIMENTOS"
        assert resultado["lancamento"].valor_centavos == 10000

    @pytest.mark.asyncio
    async def test_multiplas_operacoes(self, lancamento_service):
        """Testa: 'Recebi 100 e gastei 40.' — múltiplas operações."""
        resultado = lancamento_service.registrar_de_mensagem(
            "Recebi 100 e gastei 40.",
            telegram_update_id=7,
            telegram_message_id=106,
            user_id="123456789",
        )
        assert resultado["status"] == "pendente"

    @pytest.mark.asyncio
    async def test_mensagem_sem_valor(self, lancamento_service):
        """Testa mensagem sem valor monetário."""
        resultado = lancamento_service.registrar_de_mensagem(
            "Olá, tudo bem?",
            telegram_update_id=8,
            telegram_message_id=107,
            user_id="123456789",
        )
        # Deve retornar erro ou pendente
        assert resultado["status"] in ("erro_ia", "pendente")

    @pytest.mark.asyncio
    async def test_webhook_repetido(self, lancamento_service):
        """Testa idempotência: webhook repetido não cria duplicata."""
        resultado1 = lancamento_service.registrar_de_mensagem(
            "Gastei R$ 25 no almoço.",
            telegram_update_id=99,
            telegram_message_id=200,
            user_id="123456789",
        )
        assert resultado1["status"] == "confirmado"

        # Mesmo update_id novamente
        resultado2 = lancamento_service.registrar_de_mensagem(
            "Gastei R$ 25 no almoço.",
            telegram_update_id=99,
            telegram_message_id=200,
            user_id="123456789",
        )
        assert resultado2["status"] == "duplicado"

    @pytest.mark.asyncio
    async def test_confirmar_pendente(self, lancamento_service):
        """Testa confirmação de lançamento pendente."""
        resultado = lancamento_service.registrar_de_mensagem(
            "Paguei 25.",
            telegram_update_id=10,
            telegram_message_id=108,
            user_id="123456789",
        )
        assert resultado["status"] == "pendente"
        lancamento_id = resultado["lancamento_id"]

        confirmado = lancamento_service.confirmar_pendente(lancamento_id)
        assert confirmado is True

    @pytest.mark.asyncio
    async def test_cancelar_pendente(self, lancamento_service):
        """Testa cancelamento de lançamento pendente."""
        resultado = lancamento_service.registrar_de_mensagem(
            "Paguei 25.",
            telegram_update_id=11,
            telegram_message_id=109,
            user_id="123456789",
        )
        assert resultado["status"] == "pendente"
        lancamento_id = resultado["lancamento_id"]

        cancelado = lancamento_service.cancelar_pendente(lancamento_id)
        assert cancelado is True

    @pytest.mark.asyncio
    async def test_correcao_valor(self, lancamento_service):
        """Testa correção de valor de lançamento."""
        resultado = lancamento_service.registrar_de_mensagem(
            "Gastei R$ 25 no almoço.",
            telegram_update_id=12,
            telegram_message_id=110,
            user_id="123456789",
        )
        assert resultado["status"] == "confirmado"
        lancamento_id = resultado["lancamento"].id

        corrigido = lancamento_service.corrigir_valor(lancamento_id, 3500)
        assert corrigido is True
