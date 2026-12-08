# Custos

Valores aproximados em dólar, com preços de referência de dezembro de 2026.
Confira a fatura real e a tabela vigente antes de assumir um valor.

## Premissas

- 1 chamada de IA por lançamento.
- ~300 tokens de entrada e ~200 de saída por chamada.
- `gemini-3.1-flash-lite`: US$ 0,25 por 1M de entrada e US$ 1,50 por 1M de saída.
- Cloud Run com escala para zero e Firestore no nível gratuito para uso pessoal.
- Sem BigQuery, painel comercial, NAT, Redis ou VM.
- O painel pessoal é HTML/CSS/JS servido pelo mesmo Cloud Run; não há serviço extra.

## Custo de IA

Cada 1.000 lançamentos custa aproximadamente:

```text
entrada: 1.000 × 300 = 300.000 tokens × US$ 0,25/1M = US$ 0,075
saída:   1.000 × 200 = 200.000 tokens × US$ 1,50/1M = US$ 0,300
total:                                             ≈ US$ 0,38
```

| Lançamentos/mês | IA aproximada | Infra (uso pessoal) |
|---:|---:|---:|
| 100 | US$ 0,04 | dentro do gratuito |
| 1.000 | US$ 0,38 | dentro do gratuito |
| 10.000 | US$ 3,80 | poucos centavos |

O Cloud Run cobra por request e tempo de CPU; com `min-instances=0` e uso
pessoal, o valor fica dentro dos níveis gratuitos na maior parte dos meses.
Firestore também tem franquia diária de leituras e escritas.

## O que pode gerar cobrança

- Chamadas de IA acima do uso previsto.
- Muitas execuções do Cloud Run em um mês atípico.
- Logs acima da franquia gratuita.
- Relatório mensal opcional (poucos segundos de job por mês).
- Abertura do painel no celular (poucos requests por dia, dentro do gratuito).
- Armazenamento de imagens do Artifact Registry acima do gratuito.

## Controle

1. Crie um orçamento mensal baixo no Console de Faturamento (ex.: US$ 5) com
   alertas em 50%, 90% e 100%.
2. Use `AI_MAX_OUTPUT_TOKENS=512` (padrão).
3. Mantenha `--max-instances=3` e `--concurrency=1`.
4. Se não quiser o relatório mensal, não crie o job.
5. Revise o Cost Explorer depois do primeiro mês.

O alerta de orçamento **não bloqueia** o serviço. Ele serve para você agir antes
de uma surpresa.
