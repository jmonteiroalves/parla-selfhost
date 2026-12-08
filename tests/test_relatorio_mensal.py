"""Testes do job de relatório mensal e utilitários de período."""

from datetime import UTC, datetime

import pytest

from app.domain.periodos import mes_anterior, nome_mes, validar_mes_referencia
from app.jobs.relatorio_mensal import mes_alvo, montar_relatorio


class TestPeriodos:
    def test_mes_anterior_no_mesmo_ano(self):
        assert mes_anterior("2026-10") == "2026-09"

    def test_mes_anterior_na_virada_do_ano(self):
        assert mes_anterior("2026-01") == "2025-12"

    def test_nome_mes(self):
        assert nome_mes("2026-10") == "outubro/2026"

    def test_validacao_mes(self):
        assert validar_mes_referencia("2026-10") is True
        assert validar_mes_referencia("2026-13") is False
        assert validar_mes_referencia("2026-1") is False
        assert validar_mes_referencia(None) is False


class TestMesAlvo:
    def test_dia_cinco_retorna_mes_anterior(self):
        agora = datetime(2026, 11, 5, 12, 0, tzinfo=UTC)
        assert mes_alvo(agora) == "2026-10"

    def test_virada_do_ano(self):
        agora = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
        assert mes_alvo(agora) == "2025-12"

    def test_considera_fuso_de_sao_paulo(self):
        # 02:00 UTC do dia 05 ainda é 23:00 do dia 04 em São Paulo.
        agora = datetime(2026, 11, 5, 2, 0, tzinfo=UTC)
        assert mes_alvo(agora) == "2026-10"


class TestMontarRelatorio:
    def test_relatorio_com_aportes_e_comparacao(self, report_service, repository):
        from app.domain.models import Lancamento, StatusLancamento

        def salvar(id_, tipo, grupo, valor, data, mes):
            repository.salvar(
                Lancamento(
                    id=id_,
                    user_id="123456789",
                    tipo=tipo,
                    grupo=grupo,
                    descricao=id_,
                    valor_centavos=valor,
                    data_lancamento=data,
                    data_hora_criacao=datetime.now(),
                    status=StatusLancamento.CONFIRMADO,
                    mes_referencia=mes,
                )
            )

        salvar("salario-set", "RECEITA", "SALARIO", 500000, "2026-09-01", "2026-09")
        salvar("aporte-set", "APORTE", "INVESTIMENTOS", 50000, "2026-09-10", "2026-09")
        salvar("salario-out", "RECEITA", "SALARIO", 500000, "2026-10-01", "2026-10")
        salvar("despesa-out", "DESPESA", "MORADIA", 300000, "2026-10-02", "2026-10")
        salvar("aporte-out", "APORTE", "INVESTIMENTOS", 100000, "2026-10-10", "2026-10")

        texto = montar_relatorio(report_service, "123456789", "2026-10")

        assert "Resultado de outubro/2026" in texto
        assert "Receitas: R$ 5.000,00" in texto
        assert "Despesas: R$ 3.000,00" in texto
        assert "Saldo: R$ 2.000,00" in texto
        assert "Investido no mês: R$ 1.000,00" in texto
        assert "Comparação com setembro/2026" in texto
        assert "Investido: +100,0%" in texto
        assert "*Saldo acumulado hoje:* R$ 1.500,00" in texto

    def test_relatorio_sem_base_anterior_usa_nd(self, report_service, repository):
        from app.domain.models import Lancamento, StatusLancamento

        repository.salvar(
            Lancamento(
                id="aporte",
                user_id="123456789",
                tipo="APORTE",
                grupo="INVESTIMENTOS",
                descricao="Aporte",
                valor_centavos=100000,
                data_lancamento="2026-10-10",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )

        texto = montar_relatorio(report_service, "123456789", "2026-10")

        assert "Investido: n/d" in texto


class TestEnvio:
    @pytest.mark.asyncio
    async def test_envio_usa_chat_do_usuario(self, settings, monkeypatch):
        from app.jobs import relatorio_mensal

        chamadas = []

        class BotFake:
            def __init__(self, token):
                chamadas.append(("token", token))

            async def send_message(self, chat_id, text, parse_mode="Markdown"):
                chamadas.append((chat_id, text))
                return True

        monkeypatch.setattr(relatorio_mensal, "TelegramBot", BotFake)

        enviado = await relatorio_mensal.enviar_relatorio(settings, "texto")

        assert enviado is True
        assert chamadas[0] == ("token", "test-token")
        assert chamadas[1] == (123456789, "texto")
