# Exemplos visuais do painel e das mensagens

Esta página mostra como o Parla se parece na prática: o painel no celular e no
computador e as respostas que o bot envia no Telegram.

## De onde vêm estas imagens

- **Painel:** capturas reais do HTML e do CSS deste repositório, renderizadas em
  um navegador com dados de exemplo (salário, aluguel, mercado, um aporte). Nada
  foi desenhado à mão. Os valores são fictícios.
- **Telegram:** recriação visual feita a partir dos **textos reais** gerados pelo
  bot em `app/telegram/formatter.py`. O nome “Parla Finanças” no topo é apenas
  ilustrativo: no seu caso aparece o nome que você escolher no BotFather. A
  conversa é uma simulação, não uma captura de uma conta real.

## Painel web

### Tela de entrada

Antes da senha, nenhum dado financeiro aparece.

![Tela de login do painel](screenshots/painel-login.png)

### Painel no celular

Resumo do mês, gráfico por categoria, lista de lançamentos e o atalho para
instalar na tela inicial.

![Painel no celular](screenshots/painel-mobile.png)

### Painel no computador

A mesma página se ajusta à largura da tela.

![Painel no computador](screenshots/painel-desktop.png)

## Mensagens do Telegram

### Primeiro contato, gasto e resumo

O usuário toca em **Começar**, envia uma frase comum e consulta o mês.

![Conversa de exemplo no Telegram](screenshots/telegram-conversa.png)

### Quando o bot precisa confirmar

Se a frase for ambígua, o bot mostra o que entendeu e pede um comando curto. O
lançamento só é gravado depois da confirmação.

![Confirmação de lançamento ambíguo](screenshots/telegram-pendencia.png)

### Lista de comandos

O `/ajuda` mostra tudo o que o bot aceita, sem termos técnicos.

![Lista de comandos do bot](screenshots/telegram-ajuda.png)

### Relatório automático do dia 5

O bot compara o mês fechado com o anterior e mostra o saldo investido.

![Relatório mensal automático](screenshots/telegram-relatorio.png)

## Estrutura das mensagens

Toda resposta do bot segue o mesmo desenho: um título curto, os dados em linhas
separadas e, quando faz sentido, uma dica ou os comandos possíveis.

| Mensagem | Quando aparece | O que traz |
|---|---|---|
| Boas-vindas | `/start` | Exemplos de frases e o atalho para `/ajuda` |
| Lançamento registrado | frase entendida sem dúvida | Tipo, grupo, descrição, valor, data e ID |
| Pendente de confirmação | frase ambígua (ex.: “coloquei no CDB”) | Os mesmos dados e os comandos para decidir |
| Resumo do mês | `/resumo` | Receitas, despesas, saldo, investido e uma nota explicando o cálculo |
| Relatório mensal | automático, dia 5 | O mês fechado, a variação contra o mês anterior e o saldo acumulado |
| Últimos lançamentos | `/ultimos` | Data, descrição, valor e ID de cada um |
| Exclusão | `/excluir` | O lançamento e o comando exato de confirmação |

Campos fixos de um lançamento:

```text
Tipo: Despesa          → Despesa, Receita, Aporte ou Resgate
Grupo: Alimentação     → categoria usada no gráfico do painel
Descrição: Almoço      → o texto que você enviou, corrigido pela IA
Valor: R$ 25,00        → sempre em reais, com vírgula
Data: 07/12/2026       → dia do gasto, não o dia da mensagem
ID: 01JCX8...          → identificador curto para excluir ou restaurar
```

Os valores em negrito, os emojis e a formatação vêm do próprio Telegram. O bot
usa `parse_mode=Markdown`, então o que aparece em negrito no celular é o mesmo
texto que está no código.

### Marcação usada

| Recurso | No código | Como chega no celular |
|---|---|---|
| Negrito | `*Lançamento registrado*` | **Lançamento registrado** |
| Itálico | `_Saldo = Receitas - Despesas_` | *Saldo = Receitas - Despesas* |
| Código | `` `a1b2c3d4` `` | `a1b2c3d4` |

O bot não envia HTML nem links escondidos. Toda mensagem é texto simples com
essas três marcações.

## Modelos reais (copiar e colar)

Os blocos abaixo são a saída literal de `app/telegram/formatter.py`, com valores
fictícios. Servem para conferir o formato ao alterar o bot ou escrever a
documentação.

Lançamento confirmado:

```text
📉 *Lançamento registrado*

Tipo: Despesa
Grupo: Alimentação
Descrição: Almoço
Valor: R$ 25,00
Data: 07/12/2026

ID: `01JCX8Q2F7K3M9P4R6T8V0W2X4`
```

Resumo do mês:

```text
📊 *Resumo de dezembro/2026*

📈 Receitas: R$ 8.000,00
📉 Despesas: R$ 2.965,40
🟢 Saldo: R$ 5.034,60
🏦 Investido no mês: R$ 800,00 (10,0% das receitas)

_Saldo = Receitas - Despesas; aportes não entram no saldo._
```

Confirmação pendente:

```text
⚠️ *Lançamento pendente de confirmação*

Tipo: Despesa
Grupo: Investimentos
Descrição: Aporte no CDB
Valor: R$ 1.000,00
Data: 15/12/2026

É *despesa* ou *investimento*?

• /despesa — registrar como despesa
• /investimento — registrar como aporte
• /resgate — registrar como resgate
• /cancelar — cancelar
```

Últimos lançamentos:

```text
📋 *Últimos lançamentos:*

🏦 15/12/2026 — Aporte no CDB — R$ 1.000,00
   ID: `01JCY1M4T9B7N2S5D8G0H3J6K1`
📉 13/12/2026 — Netflix — R$ 55,90
   ID: `01JCW7R2M5K8T3V6X9Z1B4C7D0`
📉 12/12/2026 — Academia — R$ 129,00
   ID: `01JCW5P8N2H6F3D9S4A7Q1W0E5`
```

Relatório automático do dia 5:

```text
📊 *Resultado de dezembro/2026*

📈 Receitas: R$ 8.000,00
📉 Despesas: R$ 2.965,40
🟢 Saldo: R$ 5.034,60
🏦 Investido no mês: R$ 800,00 (10,0% das receitas)

*Comparação com novembro/2026:*
• Receitas: +11,1%
• Despesas: -10,5%
• Investido: +33,3%

🏦 *Saldo acumulado hoje:* R$ 12.400,00
```

Respostas curtas de erro ou limite:

```text
⛔ Você não está autorizado a usar este bot.
📅 Use o formato `AAAA-MM`, por exemplo: `/investimentos 2026-09`.
❓ Comando não reconhecido. Use /ajuda para ver os comandos disponíveis.
🗑️ Use `/excluir <id>`. O ID aparece no /ultimos.
```
