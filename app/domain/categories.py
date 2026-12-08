"""Categorias de lançamentos financeiros."""

from enum import StrEnum


class TipoLancamento(StrEnum):
    DESPESA = "DESPESA"
    RECEITA = "RECEITA"
    APORTE = "APORTE"
    RESGATE = "RESGATE"


class GrupoDespesa(StrEnum):
    MORADIA = "MORADIA"
    ALIMENTACAO = "ALIMENTACAO"
    TRANSPORTE = "TRANSPORTE"
    SAUDE = "SAUDE"
    EDUCACAO = "EDUCACAO"
    LAZER = "LAZER"
    COMPRAS = "COMPRAS"
    CONTASESERVICOS = "CONTASESERVICOS"
    IMPOSTOSETAXAS = "IMPOSTOSETAXAS"
    INVESTIMENTOS = "INVESTIMENTOS"
    OUTROS = "OUTROS"


class GrupoReceita(StrEnum):
    SALARIO = "SALARIO"
    FREELANCE = "FREELANCE"
    VENDAS = "VENDAS"
    RENDIMENTOS = "RENDIMENTOS"
    REEMBOLSOS = "REEMBOLSOS"
    OUTROS = "OUTROS"


class GrupoAporte(StrEnum):
    INVESTIMENTOS = "INVESTIMENTOS"


# Descrições legíveis para exibição ao usuario
DESCRICAO_GRUPOS_DESPESA = {
    GrupoDespesa.MORADIA: "Moradia",
    GrupoDespesa.ALIMENTACAO: "Alimentação",
    GrupoDespesa.TRANSPORTE: "Transporte",
    GrupoDespesa.SAUDE: "Saúde",
    GrupoDespesa.EDUCACAO: "Educação",
    GrupoDespesa.LAZER: "Lazer",
    GrupoDespesa.COMPRAS: "Compras",
    GrupoDespesa.CONTASESERVICOS: "Contas e Serviços",
    GrupoDespesa.IMPOSTOSETAXAS: "Impostos e Taxas",
    GrupoDespesa.INVESTIMENTOS: "Investimentos",
    GrupoDespesa.OUTROS: "Outros",
}

DESCRICAO_GRUPOS_RECEITA = {
    GrupoReceita.SALARIO: "Salário",
    GrupoReceita.FREELANCE: "Freelance",
    GrupoReceita.VENDAS: "Vendas",
    GrupoReceita.RENDIMENTOS: "Rendimentos",
    GrupoReceita.REEMBOLSOS: "Reembolsos",
    GrupoReceita.OUTROS: "Outros",
}

DESCRICAO_GRUPOS_APORTE = {
    GrupoAporte.INVESTIMENTOS: "Investimentos",
}


def grupo_para_display(grupo: str) -> str:
    """Retorna descricao legivel do grupo."""
    if grupo in DESCRICAO_GRUPOS_DESPESA:
        return DESCRICAO_GRUPOS_DESPESA[GrupoDespesa(grupo)]
    if grupo in DESCRICAO_GRUPOS_RECEITA:
        return DESCRICAO_GRUPOS_RECEITA[GrupoReceita(grupo)]
    if grupo in DESCRICAO_GRUPOS_APORTE:
        return DESCRICAO_GRUPOS_APORTE[GrupoAporte(grupo)]
    return grupo.title()


def listar_categorias() -> str:
    """Retorna lista formatada de categorias para o comando /categorias."""
    despesas = "\n".join(f"  • {DESCRICAO_GRUPOS_DESPESA[g]}" for g in GrupoDespesa)
    receitas = "\n".join(f"  • {DESCRICAO_GRUPOS_RECEITA[g]}" for g in GrupoReceita)
    aportes = "\n".join(f"  • {DESCRICAO_GRUPOS_APORTE[g]}" for g in GrupoAporte)
    return (
        f"📉 *Despesas:*\n{despesas}\n\n"
        f"📈 *Receitas:*\n{receitas}\n\n"
        f"🏦 *Aportes / Investimentos:*\n{aportes}"
    )
