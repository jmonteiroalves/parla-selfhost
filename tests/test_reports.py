"""Testes de relatórios e agregações."""

import pytest


class TestReports:
    """Testes de cálculos de receitas, despesas e saldo."""

    @pytest.mark.asyncio
    async def test_resumo_mensal_vazio(self, report_service):
        """Testa resumo mensal sem lançamentos."""
        dados = report_service.resumo_mensal("123456789", "2026-10")
        assert dados["total_receitas"] == 0
        assert dados["total_despesas"] == 0
        assert dados["saldo"] == 0

    @pytest.mark.asyncio
    async def test_resumo_mensal_com_lancamentos(self, report_service, repository):
        """Testa resumo mensal com lançamentos."""
        from datetime import datetime

        from app.domain.models import Lancamento, StatusLancamento

        # Adiciona lançamentos
        repository.salvar(
            Lancamento(
                id="1",
                user_id="123456789",
                tipo="RECEITA",
                grupo="SALARIO",
                descricao="Salário",
                valor_centavos=500000,
                data_lancamento="2026-10-01",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )
        repository.salvar(
            Lancamento(
                id="2",
                user_id="123456789",
                tipo="DESPESA",
                grupo="ALIMENTACAO",
                descricao="Almoço",
                valor_centavos=5000,
                data_lancamento="2026-10-05",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )

        dados = report_service.resumo_mensal("123456789", "2026-10")
        assert dados["total_receitas"] == 500000
        assert dados["total_despesas"] == 5000
        assert dados["saldo"] == 495000

    @pytest.mark.asyncio
    async def test_totais_por_tipo(self, report_service, repository):
        """Testa totais por tipo."""
        from datetime import datetime

        from app.domain.models import Lancamento, StatusLancamento

        repository.salvar(
            Lancamento(
                id="1",
                user_id="123456789",
                tipo="RECEITA",
                grupo="SALARIO",
                descricao="Salário",
                valor_centavos=300000,
                data_lancamento="2026-10-01",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )
        repository.salvar(
            Lancamento(
                id="2",
                user_id="123456789",
                tipo="DESPESA",
                grupo="MORADIA",
                descricao="Aluguel",
                valor_centavos=150000,
                data_lancamento="2026-10-05",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )

        total_despesa = report_service.totais_por_tipo("123456789", "2026-10", "DESPESA")
        total_receita = report_service.totais_por_tipo("123456789", "2026-10", "RECEITA")

        assert total_despesa == 150000
        assert total_receita == 300000

    @pytest.mark.asyncio
    async def test_exportacao_csv(self, report_service, repository):
        """Testa exportação CSV."""
        from datetime import datetime

        from app.domain.models import Lancamento, StatusLancamento

        repository.salvar(
            Lancamento(
                id="1",
                user_id="123456789",
                tipo="RECEITA",
                grupo="SALARIO",
                descricao="Salário",
                valor_centavos=500000,
                data_lancamento="2026-10-01",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )

        csv_data = report_service.exportar_csv("123456789")
        assert "id;data;tipo;grupo" in csv_data
        assert "500000" in csv_data
        assert "SALARIO" in csv_data

    @pytest.mark.asyncio
    async def test_exportacao_usuario_nao_autorizado(self, report_service, repository):
        """Testa que exportação de outro usuário não retorna dados."""
        from datetime import datetime

        from app.domain.models import Lancamento, StatusLancamento

        repository.salvar(
            Lancamento(
                id="1",
                user_id="123456789",
                tipo="RECEITA",
                grupo="SALARIO",
                descricao="Salário",
                valor_centavos=500000,
                data_lancamento="2026-10-01",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )

        csv_data = report_service.exportar_csv("999999999")
        # Deve retornar apenas header
        assert csv_data == "id;data;tipo;grupo;subgrupo;descricao;valor_centavos;moeda;status"

    @pytest.mark.asyncio
    async def test_ultimos_lancamentos(self, report_service, repository):
        """Testa listagem de últimos lançamentos."""
        from datetime import datetime

        from app.domain.models import Lancamento, StatusLancamento

        for i in range(5):
            repository.salvar(
                Lancamento(
                    id=str(i),
                    user_id="123456789",
                    tipo="DESPESA",
                    grupo="ALIMENTACAO",
                    descricao=f"Almoço {i}",
                    valor_centavos=2500 + i,
                    data_lancamento="2026-10-01",
                    data_hora_criacao=datetime.now(),
                    status=StatusLancamento.CONFIRMADO,
                    mes_referencia="2026-10",
                )
            )

        ultimos = report_service.ultimos_lancamentos("123456789", limite=3)
        assert len(ultimos) == 3

    @pytest.mark.asyncio
    async def test_aporte_nao_entra_no_saldo(self, report_service, repository):
        """Aporte fica fora de receitas/despesas e é medido separadamente."""
        from datetime import datetime

        from app.domain.models import Lancamento, StatusLancamento

        def salvar(id_, tipo, grupo, valor):
            repository.salvar(
                Lancamento(
                    id=id_,
                    user_id="123456789",
                    tipo=tipo,
                    grupo=grupo,
                    descricao=descricao,
                    valor_centavos=valor,
                    data_lancamento="2026-10-01",
                    data_hora_criacao=datetime.now(),
                    status=StatusLancamento.CONFIRMADO,
                    mes_referencia="2026-10",
                )
            )

        descricao = "Salário"
        salvar("1", "RECEITA", "SALARIO", 500000)
        descricao = "Aluguel"
        salvar("2", "DESPESA", "MORADIA", 300000)
        descricao = "Investimento"
        salvar("3", "APORTE", "INVESTIMENTOS", 100000)

        dados = report_service.resumo_mensal("123456789", "2026-10")

        assert dados["total_receitas"] == 500000
        assert dados["total_despesas"] == 300000
        assert dados["saldo"] == 200000
        assert dados["total_aportes"] == 100000
        assert dados["total_resgates"] == 0
        assert dados["aporte_liquido"] == 100000
        assert dados["percentual_guardado"] == 20.0

    @pytest.mark.asyncio
    async def test_resgate_reduz_saldo_acumulado(self, report_service, repository):
        """Resgate diminui o saldo acumulado sem virar receita."""
        from datetime import datetime

        from app.domain.models import Lancamento, StatusLancamento

        repository.salvar(
            Lancamento(
                id="1",
                user_id="123456789",
                tipo="APORTE",
                grupo="INVESTIMENTOS",
                descricao="Aporte",
                valor_centavos=100000,
                data_lancamento="2026-09-10",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-09",
            )
        )
        repository.salvar(
            Lancamento(
                id="2",
                user_id="123456789",
                tipo="APORTE",
                grupo="INVESTIMENTOS",
                descricao="Aporte",
                valor_centavos=50000,
                data_lancamento="2026-10-10",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )
        repository.salvar(
            Lancamento(
                id="3",
                user_id="123456789",
                tipo="RESGATE",
                grupo="INVESTIMENTOS",
                descricao="Resgate",
                valor_centavos=30000,
                data_lancamento="2026-10-15",
                data_hora_criacao=datetime.now(),
                status=StatusLancamento.CONFIRMADO,
                mes_referencia="2026-10",
            )
        )

        dados = report_service.resumo_investimentos("123456789", "2026-10")

        assert dados["total_aportes"] == 50000
        assert dados["total_resgates"] == 30000
        assert dados["aporte_liquido"] == 20000
        assert dados["saldo_acumulado"] == 120000
        assert dados["total_receitas"] == 0
        assert dados["saldo"] == 0

    @pytest.mark.asyncio
    async def test_mes_sem_aportes_retorna_zero(self, report_service):
        """Meses anteriores à mudança aparecem com zero, sem erro."""
        dados = report_service.resumo_investimentos("123456789", "2026-08")

        assert dados["total_aportes"] == 0
        assert dados["total_resgates"] == 0
        assert dados["aporte_liquido"] == 0
        assert dados["saldo_acumulado"] == 0
