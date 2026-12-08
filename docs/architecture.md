# Arquitetura

## Visão geral

```text
Telegram                         Celular / navegador
   │  HTTPS + secret token              │  HTTPS + senha pessoal
   ▼                                    ▼
        Cloud Run (FastAPI, um serviço)
   │  valida o segredo, o dono e a sessão
   ├──► Firestore Native (lançamentos)
   ├──► Vertex AI / gemini-3.1-flash-lite (classificação)
   └──► HTML/CSS/JS do painel pessoal (PWA)
```

Um único dono, um único bot, um painel pessoal e uma única coleção. O Cloud Run
escala para zero quando ninguém está usando.

## Componentes

| Componente | Papel |
|---|---|
| `app/telegram/webhook.py` | Recebe updates, valida o segredo, responde ao Telegram |
| `app/telegram/handlers.py` | Comandos, autorização do dono e linguagem natural |
| `app/ai/classifier.py` | Converte texto em lançamento com JSON Schema |
| `app/domain/` | Modelos, categorias, períodos e regras de cálculo |
| `app/services/` | Casos de uso de lançamento e relatórios |
| `app/repositories/` | Acesso ao Firestore |
| `app/web/auth.py` | Senha, cookie assinado e limite de tentativas |
| `app/web/panel.py` | Rotas, HTML do painel, manifesto e service worker |
| `app/web/static/` | CSS, JavaScript, ícones e service worker |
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

`user_id` é o ID do único dono autorizado. Não é multi-tenant: o bot e o painel
recusam qualquer outro usuário antes de ler ou gravar.

## Fluxo do painel

```text
GET /painel
   │
   ├─ sem senha configurada ──► “Painel ainda não ativado” (503)
   ├─ sem cookie válido ──────► formulário de senha
   └─ cookie válido
          │
          ├─ ReportService.resumo_mensal(user_id, mês)
          ├─ repositório.listar_por_mes(user_id, mês)
          └─ HTML com resumo, barras e lançamentos (sem cache)
```

O cookie é `HttpOnly`, assinado com HMAC-SHA256 e validado sem consultar o banco.
O painel não tem rotas de escrita.

## Decisões

- **Single-user:** `TELEGRAM_USER_ID` é a única identidade. Não há cadastro web
  nem seletor de conta.
- **Firestore Native:** sem servidor de banco, escala para zero e cabe no uso
  pessoal.
- **Cloud Run com concorrência 1:** evita duas execuções concorrentes do mesmo
  update e mantém o comportamento previsível.
- **Vertex `global`:** o modelo 3.1 Flash-Lite responde nesse endpoint; o host
  regional testado retornou 404.
- **Painel no mesmo serviço:** HTML/CSS/JS servidos pelo FastAPI, sem outro
  deploy, banco ou CDN. O custo adicional é desprezível.
- **Senha pessoal em vez de login social:** menos peças, sem Firebase Auth e sem
  multi-tenant. A sessão assinada dispensa tabela de sessões.
- **PWA sem cache de dados:** o service worker guarda só o “casco” visual; o
  resumo sempre vem da rede e nunca fica no aparelho.
- **Relatório mensal opcional:** um Cloud Run Job + Scheduler no dia 5; pode ser
  omitido para custo ainda menor.
