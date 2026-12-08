# Implantação manual

O caminho mais simples é `docs/ai-setup-guide.md` com um agente. Este documento
é para quem prefere executar os comandos ou entender o que o script faz.

## Pré-requisitos

- Google Cloud CLI autenticado (`gcloud auth login`).
- Projeto com faturamento ativo.
- Secrets `telegram-bot-token`, `telegram-webhook-secret`, `telegram-user-id`,
  `panel-password` e `panel-session-secret` criados no Secret Manager (veja a
  Etapa 4 do roteiro).
- Python 3.12+ e Git para rodar os testes localmente.
- Uma senha pessoal de 12+ caracteres para o painel, escolhida pelo dono.

## Opção A: script

```bash
chmod +x infra/deploy.sh
./infra/deploy.sh MEU_PROJETO southamerica-east1
```

O script:

1. habilita as APIs necessárias;
2. cria o Firestore Native se não existir;
3. cria a service account e os papéis mínimos;
4. confere os secrets e cria `panel-session-secret` se faltar;
5. recusa senha de painel com menos de 12 caracteres;
6. publica o Cloud Run com escala para zero e os secrets montados;
7. configura o webhook do Telegram;
8. testa `/health`.

No Windows, rode no Git Bash ou WSL. Se preferir PowerShell, execute os comandos
abaixo um a um.

## Opção B: comandos principais

```bash
PROJECT_ID=MEU_PROJETO
REGION=southamerica-east1

gcloud config set project "$PROJECT_ID"
gcloud services enable run.googleapis.com firestore.googleapis.com \
  aiplatform.googleapis.com secretmanager.googleapis.com \
  cloudbuild.googleapis.com artifactregistry.googleapis.com \
  logging.googleapis.com monitoring.googleapis.com --project="$PROJECT_ID"

gcloud firestore databases create --location="$REGION" \
  --type=firestore-native --project="$PROJECT_ID"

gcloud iam service-accounts create parla-selfhost-sa \
  --display-name="Parla Selfhost" --project="$PROJECT_ID"
SA="parla-selfhost-sa@${PROJECT_ID}.iam.gserviceaccount.com"
for role in roles/datastore.user roles/aiplatform.user \
            roles/secretmanager.secretAccessor roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:${SA}" --role="$role" --condition=None --quiet
done

gcloud run deploy parla-selfhost --source . --region="$REGION" \
  --service-account="$SA" --allow-unauthenticated \
  --set-secrets="TELEGRAM_BOT_TOKEN=telegram-bot-token:latest,TELEGRAM_WEBHOOK_SECRET=telegram-webhook-secret:latest,TELEGRAM_USER_ID=telegram-user-id:latest,PANEL_PASSWORD=panel-password:latest,PANEL_SESSION_SECRET=panel-session-secret:latest" \
  --set-env-vars="GOOGLE_CLOUD_PROJECT=${PROJECT_ID},AI_MODEL=gemini-3.1-flash-lite,AI_REGION=global" \
  --min-instances=0 --max-instances=3 --concurrency=1 \
  --memory=512Mi --timeout=60s --project="$PROJECT_ID"
```

Depois configure o webhook com `setWebhook` (Etapa 6 do roteiro). O token nunca
deve aparecer em log ou commit.

## Painel web

O painel é servido pelo mesmo serviço, em `https://.../painel`. Antes do login
ele não mostra nenhum valor. A senha vem do secret `panel-password`; a sessão é
assinada com `panel-session-secret`.

Para criar os segredos do painel:

```bash
read -s -p "Senha do painel (mínimo 12 caracteres): " PANEL_PASSWORD
echo
printf '%s' "$PANEL_PASSWORD" > /tmp/parla-panel-password.txt
gcloud secrets create panel-password \
  --data-file=/tmp/parla-panel-password.txt \
  --replication-policy=automatic --project="$PROJECT_ID"
rm /tmp/parla-panel-password.txt
unset PANEL_PASSWORD

openssl rand -hex 32 | gcloud secrets create panel-session-secret \
  --data-file=- --replication-policy=automatic --project="$PROJECT_ID"
```

Se os secrets já existirem, use `gcloud secrets versions add` para a senha e
`gcloud secrets versions add panel-session-secret --data-file=-` para rotacionar
a sessão. Depois atualize o Cloud Run para carregar `latest`.

Valide:

```bash
SERVICE_URL=$(gcloud run services describe parla-selfhost \
  --region="$REGION" --format='value(status.url)' --project="$PROJECT_ID")
curl -s "$SERVICE_URL/health"
curl -s -o /dev/null -w "%{http_code}\n" "$SERVICE_URL/painel"
```

O `/health` responde 200. O `/painel` responde 200 com a tela de senha ou 503 se
o painel ainda não estiver configurado. Nenhum valor financeiro deve aparecer
sem login.

## Relatório mensal opcional

O job lê o Firestore e envia um resumo no Telegram no dia 5. Ele não é
necessário para o bot funcionar. Use `ENABLE_REPORT=1 ./infra/deploy.sh ...` ou
siga os comandos da Etapa 10 do roteiro.

## Custo mínimo

- Cloud Run: `min-instances=0`, `max-instances=3`, CPU throttling ligado por
  padrão no serviço sem CPU sempre alocada.
- Firestore: uma coleção pequena; o uso pessoal fica no nível gratuito.
- Vertex AI: cobrado por token. O modelo 3.1 Flash-Lite custa cerca de
  US$ 0,25 por milhão de tokens de entrada e US$ 1,50 por milhão de saída.
- O painel é HTML/CSS/JavaScript estático servido pelo mesmo Cloud Run; não cria
  outro serviço, banco ou CDN.
- Sem BigQuery, sem painel comercial, sem NAT, sem Redis e sem VM.

Configure um orçamento com alerta no Console de Faturamento. Alerta não bloqueia
o serviço; apenas avisa.

## Windows

Os comandos `gcloud` funcionam no PowerShell. Para o script bash, use Git Bash ou
WSL. Para criar arquivos de secret sem quebrar linha:

```powershell
Set-Content -NoNewline -Path "$env:TEMP\parla-token.txt" -Value "TOKEN"
gcloud secrets create telegram-bot-token --data-file="$env:TEMP\parla-token.txt" --project=MEU_PROJETO
Remove-Item "$env:TEMP\parla-token.txt"
```

Para a senha do painel no PowerShell, leia sem mostrar e converta apenas em
memória:

```powershell
$segura = Read-Host "Senha do painel (mínimo 12 caracteres)" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($segura)
$texto = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
Set-Content -NoNewline -Path "$env:TEMP\parla-panel.txt" -Value $texto
gcloud secrets create panel-password --data-file="$env:TEMP\parla-panel.txt" --project=MEU_PROJETO
Remove-Item "$env:TEMP\parla-panel.txt"
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
Remove-Variable texto, segura
```

O segredo de sessão pode ser criado no Git Bash com `openssl rand -hex 32`.
