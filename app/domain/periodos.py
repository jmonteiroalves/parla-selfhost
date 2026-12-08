"""Utilitários de períodos mensais no formato AAAA-MM."""

MESES_PT = [
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
]


def validar_mes_referencia(mes: str | None) -> bool:
    """Valida o formato AAAA-MM e o intervalo do mês."""
    if not isinstance(mes, str) or len(mes) != 7 or mes[4] != "-":
        return False
    try:
        ano = int(mes[:4])
        mes_num = int(mes[5:])
    except ValueError:
        return False
    return ano > 0 and 1 <= mes_num <= 12


def nome_mes(mes_referencia: str) -> str:
    """Retorna o nome legível, ex.: '2026-10' -> 'outubro/2026'."""
    if not validar_mes_referencia(mes_referencia):
        raise ValueError(f"mês inválido: {mes_referencia}")
    ano, mes_num = mes_referencia.split("-")
    return f"{MESES_PT[int(mes_num) - 1]}/{ano}"


def mes_anterior(mes_referencia: str) -> str:
    """Retorna o mês imediatamente anterior, ex.: '2026-01' -> '2025-12'."""
    if not validar_mes_referencia(mes_referencia):
        raise ValueError(f"mês inválido: {mes_referencia}")
    ano, mes_num = (int(parte) for parte in mes_referencia.split("-"))
    if mes_num == 1:
        return f"{ano - 1}-12"
    return f"{ano}-{mes_num - 1:02d}"
