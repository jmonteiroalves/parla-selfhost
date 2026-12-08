# Segurança

## Autorização

| Controle | Implementação |
|---|---|
| Dono único | Toda mensagem compara `from.id` com `TELEGRAM_USER_ID` |
| Webhook | Header `X-Telegram-Bot-Api-Secret-Token` validado em tempo constante |
| Chat | Apenas conversa privada; grupo é ignorado |
| Cloud Run | Público para o Telegram, mas sem dados sem o segredo e o ID corretos |

O bot responde “não autorizado” a qualquer outro usuário e não lê nem grava
dados nesse caso.

## Segredos

- `telegram-bot-token`, `telegram-webhook-secret` e `telegram-user-id` ficam no
  Secret Manager.
- Nunca grave `.env`, token, chave ou service account JSON no Git.
- O token do bot é uma credencial total: quem tiver o token controla o bot.
- Para rotacionar no @BotFather, depois de gerar o novo token:
  1. grave uma nova versão do secret;
  2. atualize o Cloud Run;
  3. rode `setWebhook` novamente (a rotação invalida o webhook anterior).

## Dados

- Firestore criptografa em repouso e em trânsito por padrão.
- Os logs não devem conter descrição, valor, token ou corpo de mensagem.
- O cliente HTTP do Telegram fica em nível `WARNING` para não logar a URL que
  contém o token.
- O bot não pede contato, telefone, localização ou documentos.
- Faça backup/exportação pelo comando `/exportar` (CSV) e guarde onde preferir.

## Custo e abuso

- `TELEGRAM_USER_ID` limita o uso ao dono.
- `--max-instances=3` e `--concurrency=1` evitam tempestades de execuções.
- O classificador limita `max_output_tokens` e usa timeout.
- Configure orçamento com alerta no GCP. Alerta não bloqueia; para um limite
  rígido, use quotas de faturamento com cautela (pode parar o serviço).

## Se o token vazar

1. Revogue no @BotFather (`/revoke`).
2. Crie uma nova versão do secret.
3. Atualize o Cloud Run e reconfigure o webhook.
4. Confira os logs por uso estranho.
5. Não publique o token em issue, chat ou print.
