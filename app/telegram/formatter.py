"""Formatação de mensagens para o Telegram."""

from app.domain.categories import grupo_para_display, listar_categorias
from app.domain.models import Lancamento
from app.domain.periodos import nome_mes

TIPO_EMOJI = {
    "DESPESA": "📉",
    "RECEITA": "📈",
    "APORTE": "🏦",
    "RESGATE": "💸",
}

TIPO_LABEL = {
    "DESPESA": "Despesas",
    "RECEITA": "Receitas",
    "APORTE": "Aportes",
    "RESGATE": "Resgates",
}


def formatar_brl(centavos: int) -> str:
    """Formata centavos no padrão brasileiro: R$ 1.234,56."""
    valor = f"R$ {centavos / 100:,.2f}"
    return valor.replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_percentual(valor: float) -> str:
    """Formata percentual com vírgula decimal."""
    return f"{valor:.1f}%".replace(".", ",")


def _variacao_texto(atual: int, anterior: int) -> str:
    """Variação percentual legível, sem inventar base quando não há dados."""
    if anterior == 0:
        return "n/d"
    variacao = (atual - anterior) / anterior * 100
    sinal = "+" if variacao >= 0 else ""
    return f"{sinal}{formatar_percentual(variacao)}"


def formatar_lancamento(lancamento: Lancamento) -> str:
    """Formata lançamento para exibição."""
    tipo_emoji = TIPO_EMOJI.get(lancamento.tipo, "📊")
    return (
        f"{tipo_emoji} *Lançamento registrado*\n\n"
        f"Tipo: {lancamento.tipo.capitalize()}\n"
        f"Grupo: {grupo_para_display(lancamento.grupo)}\n"
        f"Descrição: {lancamento.descricao}\n"
        f"Valor: {lancamento.valor_formatado()}\n"
        f"Data: {lancamento.data_formatada()}\n\n"
        f"ID: `{lancamento.id}`"
    )


def formatar_pendente(
    lancamento: Lancamento,
    motivo_confirmacao: str | None = None,
) -> str:
    """Formata lançamento pendente para confirmação."""
    if motivo_confirmacao and "despesa ou investimento" in motivo_confirmacao.lower():
        instrucao = (
            "É *despesa* ou *investimento*?\n\n"
            "• /despesa — registrar como despesa\n"
            "• /investimento — registrar como aporte\n"
            "• /resgate — registrar como resgate\n"
            "• /cancelar — cancelar"
        )
    else:
        instrucao = "• /confirmar — confirmar\n• /cancelar — cancelar"

    return (
        f"⚠️ *Lançamento pendente de confirmação*\n\n"
        f"Tipo: {lancamento.tipo.capitalize()}\n"
        f"Grupo: {grupo_para_display(lancamento.grupo)}\n"
        f"Descrição: {lancamento.descricao}\n"
        f"Valor: {lancamento.valor_formatado()}\n"
        f"Data: {lancamento.data_formatada()}\n\n"
        f"{instrucao}"
    )


def formatar_resumo(dados: dict) -> str:
    """Formata resumo mensal, incluindo aportes/resgates de investimentos."""
    saldo = dados["saldo"]
    saldo_emoji = "🟢" if saldo >= 0 else "🔴"

    linhas = [
        f"📊 *Resumo de {nome_mes(dados['mes'])}*\n",
        f"📈 Receitas: {formatar_brl(dados['total_receitas'])}",
        f"📉 Despesas: {formatar_brl(dados['total_despesas'])}",
        f"{saldo_emoji} Saldo: {formatar_brl(saldo)}",
    ]

    total_resgates = dados.get("total_resgates", 0)
    if total_resgates:
        linhas.append(f"💸 Resgates: {formatar_brl(total_resgates)}")

    aporte_liquido = dados.get("aporte_liquido", 0)
    percentual = dados.get("percentual_guardado")
    linha_aporte = f"🏦 Investido no mês: {formatar_brl(aporte_liquido)}"
    if percentual is not None:
        linha_aporte += f" ({formatar_percentual(percentual)} das receitas)"
    linhas.append(linha_aporte)
    linhas.append("\n_Saldo = Receitas - Despesas; aportes não entram no saldo._")

    return "\n".join(linhas)


def formatar_investimentos(dados: dict) -> str:
    """Formata o comando /investimentos."""
    linhas = [
        f"🏦 *Investimentos de {nome_mes(dados['mes'])}*\n",
        f"⬆️ Aportes: {formatar_brl(dados['total_aportes'])}",
    ]

    if dados.get("total_resgates", 0):
        linhas.append(f"⬇️ Resgates: {formatar_brl(dados['total_resgates'])}")

    linhas.append(f"💰 Resultado do mês: {formatar_brl(dados['aporte_liquido'])}")

    percentual = dados.get("percentual_guardado")
    if percentual is not None:
        linhas.append(f"📈 Percentual das receitas: {formatar_percentual(percentual)}")

    linhas.append(f"\n🏦 *Saldo acumulado hoje:* {formatar_brl(dados.get('saldo_acumulado', 0))}")
    return "\n".join(linhas)


def formatar_relatorio_mensal(atual: dict, anterior: dict) -> str:
    """Formata o relatório automático do dia 05."""
    saldo = atual["saldo"]
    saldo_emoji = "🟢" if saldo >= 0 else "🔴"

    linhas = [
        f"📊 *Resultado de {nome_mes(atual['mes'])}*\n",
        f"📈 Receitas: {formatar_brl(atual['total_receitas'])}",
        f"📉 Despesas: {formatar_brl(atual['total_despesas'])}",
        f"{saldo_emoji} Saldo: {formatar_brl(saldo)}",
    ]

    if atual.get("total_resgates", 0):
        linhas.append(f"💸 Resgates: {formatar_brl(atual['total_resgates'])}")

    aporte_liquido = atual.get("aporte_liquido", 0)
    percentual = atual.get("percentual_guardado")
    linha_aporte = f"🏦 Investido no mês: {formatar_brl(aporte_liquido)}"
    if percentual is not None:
        linha_aporte += f" ({formatar_percentual(percentual)} das receitas)"
    linhas.append(linha_aporte)

    linhas.extend(
        [
            f"\n*Comparação com {nome_mes(anterior['mes'])}:*",
            f"• Receitas: {_variacao_texto(atual['total_receitas'], anterior['total_receitas'])}",
            f"• Despesas: {_variacao_texto(atual['total_despesas'], anterior['total_despesas'])}",
            f"• Investido: {_variacao_texto(aporte_liquido, anterior.get('aporte_liquido', 0))}",
            f"\n🏦 *Saldo acumulado hoje:* {formatar_brl(atual.get('saldo_acumulado', 0))}",
        ]
    )
    return "\n".join(linhas)


def formatar_tipo(tipo: str, total_centavos: int) -> str:
    """Formata total de receitas, despesas, aportes ou resgates."""
    emoji = TIPO_EMOJI.get(tipo, "📊")
    label = TIPO_LABEL.get(tipo, tipo.title())
    return f"{emoji} *Total de {label}*\n\n{formatar_brl(total_centavos)}"


def formatar_ultimos(lancamentos: list[Lancamento]) -> str:
    """Formata lista de últimos lançamentos."""
    if not lancamentos:
        return "Nenhum lançamento encontrado."

    linhas = ["📋 *Últimos lançamentos:*\n"]
    for item in lancamentos:
        emoji = TIPO_EMOJI.get(item.tipo, "📊")
        linhas.append(
            f"{emoji} {item.data_formatada()} — {item.descricao} — "
            f"{item.valor_formatado()}\n   ID: `{item.id}`"
        )

    return "\n".join(linhas)


def _detalhes_lancamento(lancamento: Lancamento) -> str:
    """Detalhes usados nas mensagens de exclusão/restauração."""
    return (
        f"Tipo: {lancamento.tipo.capitalize()}\n"
        f"Grupo: {grupo_para_display(lancamento.grupo)}\n"
        f"Descrição: {lancamento.descricao}\n"
        f"Valor: {lancamento.valor_formatado()}\n"
        f"Data: {lancamento.data_formatada()}\n"
        f"ID: `{lancamento.id}`"
    )


def formatar_exclusao_preview(lancamento: Lancamento, definitivo: bool) -> str:
    """Mostra o lançamento e pede confirmação antes de excluir."""
    if definitivo:
        titulo = "🗑️ *Exclusão definitiva — confirme*"
        comando = f"/excluir_definitivo {lancamento.id} confirmar"
        aviso = "Esta ação *não pode ser desfeita*."
    else:
        titulo = "🗑️ *Excluir lançamento — confirme*"
        comando = f"/excluir {lancamento.id} confirmar"
        aviso = "O lançamento sai dos relatórios e pode ser restaurado depois."

    return (
        f"{titulo}\n\n"
        f"{_detalhes_lancamento(lancamento)}\n\n"
        f"{aviso}\n"
        f"Para confirmar, envie:\n`{comando}`"
    )


def formatar_exclusao_confirmada(lancamento: Lancamento, definitivo: bool) -> str:
    """Confirma a exclusão realizada."""
    if definitivo:
        return f"🗑️ *Lançamento excluído definitivamente.*\n\n{_detalhes_lancamento(lancamento)}"
    return (
        "✅ *Lançamento excluído.*\n\n"
        f"{_detalhes_lancamento(lancamento)}\n\n"
        f"Para desfazer: `/restaurar {lancamento.id}`"
    )


def formatar_restauracao(lancamento: Lancamento) -> str:
    """Confirma a restauração de um lançamento."""
    return f"♻️ *Lançamento restaurado.*\n\n{_detalhes_lancamento(lancamento)}"


def formatar_candidatos_exclusao(
    referencia: str,
    candidatos: list[Lancamento],
) -> str:
    """Lista candidatos quando o prefixo do ID é ambíguo."""
    linhas = [f"⚠️ Mais de um lançamento começa com `{referencia}`. Envie mais caracteres do ID:\n"]
    for item in candidatos:
        linhas.append(
            f"• `{item.id}` — {item.data_formatada()} — {item.descricao} ({item.valor_formatado()})"
        )
    return "\n".join(linhas)


def formatar_categorias() -> str:
    """Formata lista de categorias."""
    return listar_categorias()


def mensagem_boas_vindas() -> str:
    """Mensagem de boas-vindas do /start."""
    return (
        "👋 *Assistente Financeiro Pessoal*\n\n"
        "Posso ajudar você a controlar suas finanças de forma simples. "
        "Basta enviar mensagens como:\n\n"
        "• _Gastei R\\$ 25 no almoço_\n"
        "• _Recebi R\\$ 4.500 de salário_\n"
        "• _Investi R\\$ 1.000 este mês_\n"
        "• _Saquei R\\$ 100 do investimento_\n\n"
        "Use /ajuda para ver todos os comandos disponíveis."
    )


def mensagem_ajuda() -> str:
    """Mensagem de ajuda do /ajuda."""
    return (
        "📖 *Comandos disponíveis:*\n\n"
        "• /start — Apresenta o bot\n"
        "• /ajuda — Mostra esta ajuda\n"
        "• /gastos — Total de despesas do mês\n"
        "• /receitas — Total de receitas do mês\n"
        "• /saldo — Receitas menos despesas\n"
        "• /resumo — Resumo completo do mês\n"
        "• /investimentos — Aportes, resgates e saldo acumulado\n"
        "• /ultimos — Últimos lançamentos\n"
        "• /categorias — Categorias disponíveis\n"
        "• /confirmar — Confirma o lançamento pendente\n"
        "• /despesa — Reclassifica pendente como despesa\n"
        "• /investimento — Reclassifica pendente como aporte\n"
        "• /resgate — Reclassifica pendente como resgate\n"
        "• /cancelar — Cancela operação pendente\n"
        "• /excluir — Exclui um lançamento pelo ID\n"
        "• /restaurar — Desfaz uma exclusão\n"
        "• /excluir_definitivo — Apaga um lançamento em definitivo\n"
        "• /exportar — Exporta dados em CSV\n\n"
        "💡 *Dica:* Você também pode enviar mensagens em linguagem natural, como:\n"
        "• _Gastei R\\$ 25 no almoço_\n"
        "• _Investi R\\$ 1.000 este mês_\n"
        "• _Saquei R\\$ 100 do investimento_\n"
        "• _Quanto gastei este mês?_"
    )
