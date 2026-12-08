# Segurança

## Autorização

| Controle | Implementação |
|---|---|
| Dono único | Toda mensagem compara `from.id` com `TELEGRAM_USER_ID` |
| Webhook | Header `X-Telegram-Bot-Api-Secret-Token` validado em tempo constante |
| Chat | Apenas conversa privada; grupo é ignorado |
| Painel | Senha pessoal + cookie de sessão assinado; só o `TELEGRAM_USER_ID` é lido |
| Cloud Run | Público para o Telegram e para o painel, mas sem dados sem o segredo, a senha e o ID corretos |

O bot responde “não autorizado” a qualquer outro usuário e não lê nem grava
dados nesse caso. O painel não tem cadastro: sem a senha, a única tela possível
é o formulário de acesso.

## Segredos

- `telegram-bot-token`, `telegram-webhook-secret` e `telegram-user-id` ficam no
  Secret Manager.
- `panel-password` guarda a senha pessoal do painel.
- `panel-session-secret` assina o cookie de sessão. O script de deploy cria uma
  chave aleatória se ela não existir.
- Nunca grave `.env`, token, senha, chave ou service account JSON no Git.
- O token do bot é uma credencial total: quem tiver o token controla o bot.
- Para rotacionar o token no @BotFather, depois de gerar o novo token:
  1. grave uma nova versão do secret;
  2. atualize o Cloud Run;
  3. rode `setWebhook` novamente (a rotação invalida o webhook anterior).
- Para trocar a senha do painel, crie uma nova versão de `panel-password` e
  atualize o Cloud Run. A troca já invalida os cookies antigos; rotacionar
  também `panel-session-secret` reforça a limpeza.

## Painel web

- A senha precisa ter 12+ caracteres. Com menos, o painel fica desativado em vez
  de aceitar uma senha fraca.
- A comparação é feita com `secrets.compare_digest`, sem revelar tamanho ou
  proximidade.
- Após 5 erros em 10 minutos, a origem é bloqueada temporariamente. O limite é
  por instância do Cloud Run, não global.
- O cookie é `HttpOnly`, `SameSite=Lax`, `Secure` em HTTPS, `Path=/`, com
  validade de 30 dias por padrão. A assinatura HMAC-SHA256 é derivada da senha
  e do `panel-session-secret`; trocar qualquer um dos dois invalida os cookies.
- Todas as respostas do painel têm `Cache-Control: no-store`, política de
  conteúdo restritiva, `X-Frame-Options: DENY` e `Referrer-Policy: no-referrer`.
- Não há escrita pelo painel: ele apenas lê o resumo e os lançamentos.
- O service worker não guarda HTML nem dados financeiros; só CSS, JavaScript,
  ícones e manifesto.
- `/docs`, `/redoc` e `/openapi.json` estão desativados no serviço.
- A senha é enviada apenas no corpo do POST, por HTTPS. Ela não aparece em URL,
  histórico do navegador, mensagem de commit ou log da aplicação.

### Se a senha do painel vazar

1. Crie uma nova versão de `panel-password` com uma senha forte.
2. Atualize o Cloud Run.
3. A troca da senha já invalida os cookies; rotacione `panel-session-secret`
   também se quiser reforçar.
4. Confira os logs por acessos estranhos. Os logs não mostram valores
   financeiros, mas podem mostrar horários e códigos de resposta.

## Dados

- Firestore criptografa em repouso e em trânsito por padrão.
- Os logs não devem conter descrição, valor, token, senha ou corpo de mensagem.
- O cliente HTTP do Telegram fica em nível `WARNING` para não logar a URL que
  contém o token.
- O bot não pede contato, telefone, localização ou documentos.
- Faça backup/exportação pelo comando `/exportar` (CSV) e guarde onde preferir.

## Custo e abuso

- `TELEGRAM_USER_ID` limita o uso ao dono.
- `--max-instances=3` e `--concurrency=1` evitam tempestades de execuções.
- O classificador limita `max_output_tokens` e usa timeout.
- O limite de tentativas do painel reduz força bruta sem exigir Redis.
- Configure orçamento com alerta no GCP. Alerta não bloqueia; para um limite
  rígido, use quotas de faturamento com cautela (pode parar o serviço).

## Se o token do bot vazar

1. Revogue no @BotFather (`/revoke`).
2. Crie uma nova versão do secret.
3. Atualize o Cloud Run e reconfigure o webhook.
4. Confira os logs por uso estranho.
5. Não publique o token em issue, chat ou print.
