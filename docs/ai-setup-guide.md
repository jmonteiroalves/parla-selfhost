# Roteiro de instalação para o agente de IA

Siga na ordem. Faça **uma etapa por vez**, explique em linguagem simples e valide
o resultado antes de avançar. Peça confirmação antes de qualquer ação que crie
custo ou apague dados.

## Etapa 0 — Diagnóstico

Pergunte o sistema operacional e confira:

```bash
git --version
python3 --version        # Windows: py --version
gcloud --version
```

Se faltar algo:

- Git: https://git-scm.com/downloads
- Python 3.12+: https://www.python.org/downloads/
- Google Cloud CLI: https://cloud.google.com/sdk/docs/install

No Windows, use PowerShell para os comandos `gcloud`. O script `infra/deploy.sh`
é bash; rode no Git Bash/WSL ou execute os comandos equivalentes do guia de
implantação.

## Etapa 1 — Projeto e faturamento

Peça ao usuário um ID de projeto (apenas letras minúsculas, números e hífens) e
confirme que ele entende que o Google Cloud pode cobrar pelo uso.

```bash
gcloud auth login
gcloud projects create MEU_PROJETO --name="Parla Selfhost"
gcloud config set project MEU_PROJETO
gcloud billing accounts list
gcloud billing projects link MEU_PROJETO --billing-account=ID_DA_CONTA
```

Valide:

```bash
gcloud projects describe MEU_PROJETO --format="value(lifecycleState)"
```

## Etapa 2 — APIs

```bash
gcloud services enable \
  run.googleapis.com \
  firestore.googleapis.com \
  aiplatform.googleapis.com \
  secretmanager.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  logging.googleapis.com \
  monitoring.googleapis.com \
  --project=MEU_PROJETO
```

Aguarde alguns minutos após habilitar. Não inclua BigQuery: ele não é usado.

## Etapa 3 — Firestore

```bash
gcloud firestore databases create \
  --location=southamerica-east1 \
  --type=firestore-native \
  --project=MEU_PROJETO
```

Se o banco já existir, não recrie. Confirme com:

```bash
gcloud firestore databases list --project=MEU_PROJETO
```

## Etapa 4 — Telegram e segredos

Guie o usuário no Telegram:

1. Abra **@BotFather**, envie `/newbot`.
2. Nome de exibição: **Parla**.
3. Username terminado em `bot` (ex.: `meu_parla_bot`).
4. Guarde o token.
5. Abra **@userinfobot**, envie qualquer mensagem e copie o número `Id`.

**Nunca peça o token no chat.** Oriente a gravar em um arquivo temporário local
e criar o secret. No macOS/Linux/Git Bash:

```bash
printf '%s' 'TOKEN_DO_BOTFATHER' > /tmp/parla-token.txt
gcloud secrets create telegram-bot-token \
  --data-file=/tmp/parla-token.txt --replication-policy=automatic \
  --project=MEU_PROJETO
rm /tmp/parla-token.txt

printf '%s' 'SEU_USER_ID' > /tmp/parla-user-id.txt
gcloud secrets create telegram-user-id \
  --data-file=/tmp/parla-user-id.txt --replication-policy=automatic \
  --project=MEU_PROJETO
rm /tmp/parla-user-id.txt

openssl rand -hex 32 > /tmp/parla-webhook-secret.txt
gcloud secrets create telegram-webhook-secret \
  --data-file=/tmp/parla-webhook-secret.txt --replication-policy=automatic \
  --project=MEU_PROJETO
rm /tmp/parla-webhook-secret.txt
```

No PowerShell, use `Set-Content -NoNewline` para criar o arquivo e os mesmos
comandos `gcloud secrets`. Confirme que os três secrets existem:

```bash
gcloud secrets list --project=MEU_PROJETO
```

## Etapa 5 — Service account e deploy

```bash
gcloud iam service-accounts create parla-selfhost-sa \
  --display-name="Parla Selfhost" --project=MEU_PROJETO

SA="parla-selfhost-sa@MEU_PROJETO.iam.gserviceaccount.com"
for role in roles/datastore.user roles/aiplatform.user \
            roles/secretmanager.secretAccessor roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding MEU_PROJETO \
    --member="serviceAccount:$SA" --role="$role" --condition=None --quiet
done
```

Faça o deploy. O comando abaixo compila a imagem no Cloud Build e publica o
Cloud Run com escala para zero:

```bash
gcloud run deploy parla-selfhost \
  --source . \
  --region=southamerica-east1 \
  --service-account="$SA" \
  --allow-unauthenticated \
  --set-secrets="TELEGRAM_BOT_TOKEN=telegram-bot-token:latest,TELEGRAM_WEBHOOK_SECRET=telegram-webhook-secret:latest,TELEGRAM_USER_ID=telegram-user-id:latest" \
  --set-env-vars="GOOGLE_CLOUD_PROJECT=MEU_PROJETO,AI_MODEL=gemini-3.1-flash-lite,AI_REGION=global" \
  --min-instances=0 \
  --max-instances=3 \
  --concurrency=1 \
  --memory=512Mi \
  --timeout=60s \
  --project=MEU_PROJETO
```

Valide:

```bash
SERVICE_URL=$(gcloud run services describe parla-selfhost \
  --region=southamerica-east1 --format='value(status.url)' --project=MEU_PROJETO)
curl -s "$SERVICE_URL/health"
```

Resposta esperada: `{"status":"ok",...}`.

## Etapa 6 — Webhook

Leia os secrets sem imprimir o token:

```bash
TOKEN=$(gcloud secrets versions access latest --secret=telegram-bot-token \
  --project=MEU_PROJETO --format='get(payload.data)' | base64 -d)
SECRET=$(gcloud secrets versions access latest --secret=telegram-webhook-secret \
  --project=MEU_PROJETO --format='get(payload.data)' | base64 -d)

curl -s -X POST "https://api.telegram.org/bot${TOKEN}/setWebhook" \
  --data-urlencode "url=${SERVICE_URL}/webhook" \
  --data-urlencode "secret_token=${SECRET}" \
  -d "max_connections=10" \
  -d 'allowed_updates=["message"]'

curl -s "https://api.telegram.org/bot${TOKEN}/getWebhookInfo"
```

O retorno deve ter `"ok": true` e a URL do serviço. Se o token estiver errado, o
Telegram responde `Unauthorized`.

## Etapa 7 — Teste real

1. Peça ao usuário para abrir o bot no Telegram e enviar `/start`.
2. Depois envie: `Gastei R$ 25 no almoço`.
3. Confirme que o bot respondeu com o lançamento.
4. Peça `/resumo` e confira os valores.
5. Confira no Firestore que existe um documento na coleção `lancamentos`.

Se a IA falhar, veja `docs/troubleshooting.md`. O endpoint do modelo precisa ser
`global`; `us-central1` pode retornar 404 para o Gemini 3.1 Flash-Lite.

## Etapa 8 — Orçamento e alerta

No Console do Google Cloud, abra **Faturamento → Orçamentos e alertas** e crie
um orçamento mensal baixo (por exemplo, US$ 5) com alertas em 50%, 90% e 100%.
O alerta **não bloqueia** o serviço; ele avisa por e-mail.

## Etapa 9 — Opcional: relatório mensal

O relatório é um Cloud Run Job disparado pelo Scheduler no dia 5. Ele lê o
Firestore e envia um resumo no Telegram. Se o usuário quiser, siga
`docs/deployment.md`. Se não quiser, não crie o job: o bot funciona sem ele e o
custo fica menor.

## Etapa 10 — Limpeza

Só faça com confirmação explícita. A ordem segura é:

```bash
gcloud run services delete parla-selfhost --region=southamerica-east1 --project=MEU_PROJETO
gcloud run jobs delete parla-relatorio-mensal --region=southamerica-east1 --project=MEU_PROJETO 2>/dev/null || true
gcloud scheduler jobs delete parla-relatorio-mensal --location=southamerica-east1 --project=MEU_PROJETO 2>/dev/null || true
gcloud iam service-accounts delete "parla-selfhost-sa@MEU_PROJETO.iam.gserviceaccount.com" --project=MEU_PROJETO
```

Não apague o Firestore nem o projeto sem confirmar que o usuário quer perder os
lançamentos. Secrets podem ser apagados depois.

## Troubleshooting rápido

| Sintoma | Causa provável | Correção |
|---|---|---|
| `PERMISSION_DENIED` ao criar recurso | faturamento ou API desativada | confira `gcloud billing projects describe` e a lista de APIs |
| bot não responde | webhook não configurado ou token inválido | rode `getWebhookInfo` e `setWebhook` de novo |
| `404` do modelo | região errada | use `AI_REGION=global` |
| `403` ao acessar Firestore | service account sem papel | conceda `roles/datastore.user` |
| `409`/duplicado | duas instâncias processando | mantenha `--concurrency=1` |
| e-mail de cobrança | uso acima do gratuito | veja o orçamento e o Cost Explorer |

## Critério de sucesso

- `/health` responde 200.
- O bot responde somente ao `TELEGRAM_USER_ID` configurado.
- “Gastei R$ 25 no almoço” cria um documento em `lancamentos`.
- `/resumo` mostra o valor.
- O orçamento está configurado.
