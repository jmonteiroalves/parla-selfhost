# Arquitetura

## Visão geral

```text
Telegram
   │  HTTPS + secret token
   ▼
Cloud Run (FastAPI)
   │  valida o secret e o TELEGRAM_USER_ID
   ├──► Firestore Native (lançamentos)
   └──► Vertex AI / gemini-3.1-flash-lite (classificação)
```

Um único dono, um único bot e uma única coleção. O Cloud Run escala para zero
quando ninguém está usando.

## Componentes

| Componente | Papel |
|---|---|
| `app/telegram/webhook.py` | Recebe updates, valida o segredo, responde ao Telegram |
| `app/telegram/handlers.py` | Comandos, autorização do dono e linguagem natural |
| `app/ai/classifier.py` | Converte texto em lançamento com JSON Schema |
| `app/domain/` | Modelos, categorias, períodos e regras de cálculo |
| `app/services/` | Casos de uso de lançamento e relatórios |
| `app/repositories/` | Acesso ao Firestore |
| `app/jobs/relatorio_mensal.py` | Job opcional do resumo mensal |

## Modelo de dados

Coleção `lancamentos`, um documento por lançamento:

```json
{
  "id": "uuid",
  "user_id": "123456789",
  "tipo": "DESPESA",
  "grupo": "ALIMENTACAO",
  "descricao": "almoço",
  "valor_centavos": 2500,
  "moeda": "BRL",
  "data_lancamento": "2026-12-08",
  "data_hora_criacao": "2026-12-08T12:00:00Z",
  "status": "CONFIRMADO",
  "mes_referencia": "2026-12",
  "classificacao_modelo": "gemini-3.1-flash-lite",
  "versao_schema": 1
}
```

`user_id` é o ID do único dono autorizado. Não é multi-tenant: o bot recusa
qualquer outro Telegram antes de ler ou gravar.

## Decisões

- **Single-user:** `TELEGRAM_USER_ID` é a única identidade. Não há cadastro web.
- **Firestore Native:** sem servidor de banco, escala para zero e cabe no uso
  pessoal.
- **Cloud Run com concorrência 1:** evita duas execuções concorrentes do mesmo
  update e mantém o comportamento previsível.
- **Vertex `global`:** o modelo 3.1 Flash-Lite responde nesse endpoint; o host
  regional testado retornou 404.
- **Sem BigQuery, dashboard ou PWA:** menos peças, menos custo. O Telegram é a
  interface.
- **Relatório mensal opcional:** um Cloud Run Job + Scheduler no dia 5; pode ser
  omitido para custo ainda menor.
