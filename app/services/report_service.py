"""Serviço de relatórios e consultas agregadas."""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import Settings
from app.domain.models import Lancamento
from app.repositories.firestore_repo import LancamentoRepository

logger = logging.getLogger(__name__)


class ReportService:
    """Gera relatórios a partir dos dados persistidos."""

    def __init__(self, settings: Settings, repository: LancamentoRepository):
        self.settings = settings
        self.repository = repository

    def _mes_atual(self) -> str:
        """Mês corrente no fuso configurado (evita virar o mês em UTC)."""
        return datetime.now(ZoneInfo(self.settings.report_timezone)).strftime("%Y-%m")

    def resumo_mensal(self, user_id: str, mes_referencia: str | None = None) -> dict:
        """
        Retorna receitas, despesas e saldo do mês.

        Saldo = Receitas - Despesas (definição contábil padrão)
        """
        if mes_referencia is None:
            mes_referencia = self._mes_atual()

        dados = self.repository.agregar_por_mes(user_id, mes_referencia)

        total_receitas = dados["receita_centavos"]
        total_aportes = dados.get("aporte_centavos", 0)
        total_resgates = dados.get("resgate_centavos", 0)
        aporte_liquido = total_aportes - total_resgates
        percentual_guardado = (
            round(aporte_liquido / total_receitas * 100, 1) if total_receitas > 0 else None
        )

        return {
            "mes": mes_referencia,
            "total_receitas": total_receitas,
            "total_despesas": dados["despesa_centavos"],
            "saldo": dados["saldo_centavos"],
            "total_aportes": total_aportes,
            "total_resgates": total_resgates,
            "aporte_liquido": aporte_liquido,
            "percentual_guardado": percentual_guardado,
            "quantidade_aportes": dados.get("quantidade_aportes", 0),
            "quantidade_resgates": dados.get("quantidade_resgates", 0),
            "quantidade_lancamentos": dados["quantidade"],
        }

    def resumo_investimentos(self, user_id: str, mes_referencia: str | None = None) -> dict:
        """Resumo de aportes/resgates do mês + saldo acumulado."""
        dados = self.resumo_mensal(user_id, mes_referencia)
        dados["saldo_acumulado"] = self.repository.saldo_investimentos(user_id)
        return dados

    def totais_por_tipo(
        self, user_id: str, mes_referencia: str | None = None, tipo: str | None = None
    ) -> int:
        """Retorna total de receitas, despesas ou aportes do mês (em centavos)."""
        if mes_referencia is None:
            mes_referencia = self._mes_atual()

        dados = self.repository.agregar_por_mes(user_id, mes_referencia)

        if tipo == "DESPESA":
            return dados["despesa_centavos"]
        elif tipo == "RECEITA":
            return dados["receita_centavos"]
        elif tipo == "APORTE":
            return dados.get("aporte_centavos", 0)
        elif tipo == "RESGATE":
            return dados.get("resgate_centavos", 0)
        return dados["saldo_centavos"]

    def ultimos_lancamentos(self, user_id: str, limite: int = 10) -> list[Lancamento]:
        """Retorna os últimos lançamentos."""
        return self.repository.listar_ultimos(user_id, limite)

    def exportar_csv(self, user_id: str) -> str:
        """Exporta todos os lançamentos em formato CSV."""
        lancamentos = self.repository.listar_todos(user_id)

        linhas = ["id;data;tipo;grupo;subgrupo;descricao;valor_centavos;moeda;status"]
        for lanc in lancamentos:
            linhas.append(
                f"{lanc.id};{lanc.data_lancamento};{lanc.tipo};{lanc.grupo};"
                f"{lanc.subgrupo or ''};{lanc.descricao};{lanc.valor_centavos};"
                f"{lanc.moeda};{lanc.status.value}"
            )

        return "\n".join(linhas)
