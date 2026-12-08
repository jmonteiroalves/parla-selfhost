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
