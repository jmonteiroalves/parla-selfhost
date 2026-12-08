# Problemas comuns

## O bot não responde

1. Confira o webhook:
   ```bash
   TOKEN=$(gcloud secrets versions access latest --secret=telegram-bot-token --project=MEU_PROJETO --format='get(payload.data)' | base64 -d)
   curl -s "https://api.telegram.org/bot${TOKEN}/getWebhookInfo"
   ```
2. Deve aparecer `"ok": true`, a URL do Cloud Run e `pending_update_count` baixo.
3. Se o token estiver errado, o Telegram responde `Unauthorized`. Gere outro no
   @BotFather e grave uma nova versão do secret.
4. Confira os logs do Cloud Run no Console.

## “Não autorizado” no Telegram

O `TELEGRAM_USER_ID` não é o seu. Abra o **@userinfobot**, copie o número `Id` e
atualize o secret `telegram-user-id`. Depois atualize o Cloud Run para carregar a
versão nova.

## Erro 403 de permissão no Firestore

A service account precisa de `roles/datastore.user`. Confira:

```bash
gcloud projects get-iam-policy MEU_PROJETO \
  --flatten="bindings[].members" \
  --filter="bindings.members:parla-selfhost-sa@MEU_PROJETO.iam.gserviceaccount.com"
```

## Erro 404 do modelo de IA

Use `AI_REGION=global`. O endpoint regional `us-central1` pode retornar 404 para
o `gemini-3.1-flash-lite`. Atualize o Cloud Run:

```bash
gcloud run services update parla-selfhost \
  --region=southamerica-east1 \
  --update-env-vars=AI_REGION=global,AI_MODEL=gemini-3.1-flash-lite \
  --project=MEU_PROJETO
```

## Faturamento não ativado

Sem faturamento, Cloud Run, Firestore e Vertex não funcionam. Confira:

```bash
gcloud billing projects describe MEU_PROJETO
```

## Webhook com erro 401/403

O segredo do webhook no Telegram precisa ser igual ao secret
`telegram-webhook-secret`. Rode `setWebhook` de novo com o valor atual.

## Lançamento duplicado

O webhook pode reenviar o mesmo update. O código usa `telegram_update_id` para
evitar duplicata. Mantenha `--concurrency=1` e não remova essa checagem.

## Firestore pede índice

As consultas usam filtros de igualdade e ordenação em memória justamente para
não exigir índice composto. Se você adicionar uma consulta nova, teste no
emulador e crie o índice apenas se necessário.

## O painel diz “ainda não ativado”

O secret `panel-password` não existe, não foi montado no Cloud Run ou tem menos de
12 caracteres. Confira sem mostrar o valor:

```bash
gcloud secrets list --project=MEU_PROJETO
gcloud run services describe parla-selfhost --region=southamerica-east1 \
  --format='value(spec.template.spec.containers[0].env)' --project=MEU_PROJETO
```

Crie uma nova versão do secret e atualize o serviço. O bot continua funcionando
mesmo com o painel desativado.

## O painel recusa a senha

1. Confirme que a senha digitada é a mesma gravada em `panel-password`.
2. Se necessário, crie uma nova versão do secret e atualize o Cloud Run.
3. Depois de 5 erros em 10 minutos, espere o bloqueio temporário passar.
4. Se quiser encerrar sessões antigas, rotacione `panel-session-secret`.

Nunca peça a senha no chat para “testar”; a validação é feita no próprio site.

## O ícone não aparece para instalar

- Android: use o Chrome e procure **Adicionar à tela inicial** ou
  **Instalar aplicativo** no menu `⋮`.
- iPhone: precisa ser o Safari. O botão **Compartilhar** é um quadrado com a seta
  para cima; a opção é **Adicionar à Tela de Início**.
- Se o site estiver em HTTP local, a instalação pode não aparecer; no Cloud Run
  ele já é HTTPS.

## O lançamento não aparece no painel

- Confira o mês selecionado no topo do painel.
- Confira se o `TELEGRAM_USER_ID` é o mesmo usado no Telegram.
- Abra `/resumo` no bot para confirmar que o lançamento foi registrado.
- O painel é somente leitura; para corrigir ou apagar, use o Telegram.

## Windows

- Use PowerShell para `gcloud`.
- O script `infra/deploy.sh` precisa de Git Bash ou WSL.
- Para criar arquivo de secret sem nova linha:
  `Set-Content -NoNewline -Path arquivo.txt -Value "valor"`.

## Ainda travado?

Rode localmente para separar problema de código de problema de nuvem:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
ruff check .
```
