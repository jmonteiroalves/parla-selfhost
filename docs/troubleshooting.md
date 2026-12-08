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
