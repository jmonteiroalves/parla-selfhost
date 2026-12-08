#!/usr/bin/env bash
# Instala o Parla Selfhost em um projeto Google Cloud.
# Uso: ./infra/deploy.sh MEU_PROJETO [REGIAO]
# Opcional: ENABLE_REPORT=1 ./infra/deploy.sh MEU_PROJETO

set -euo pipefail

PROJECT_ID="${1:?Uso: ./infra/deploy.sh MEU_PROJETO [REGIAO]}"
REGION="${2:-southamerica-east1}"
SERVICE="parla-selfhost"
SA_NAME="parla-selfhost-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
REPORT_SERVICE="parla-relatorio-mensal"

echo "Projeto: ${PROJECT_ID}"
echo "Região:  ${REGION}"
echo "Serviço: ${SERVICE}"
echo

command -v gcloud >/dev/null || {
  echo "ERRO: instale o Google Cloud CLI: https://cloud.google.com/sdk/docs/install"
  exit 1
}

command -v openssl >/dev/null || {
  echo "ERRO: instale o OpenSSL (necessário para a chave de sessão do painel)."
  exit 1
}

echo "[1/7] Configurando projeto e APIs..."
gcloud config set project "$PROJECT_ID" --quiet
gcloud services enable \
  run.googleapis.com \
  firestore.googleapis.com \
  aiplatform.googleapis.com \
  secretmanager.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  logging.googleapis.com \
  monitoring.googleapis.com \
  --project="$PROJECT_ID" --quiet

echo "[2/7] Criando Firestore (se necessário)..."
if ! gcloud firestore databases list --project="$PROJECT_ID" \
  --format="value(name)" 2>/dev/null | grep -q "(default)"; then
  gcloud firestore databases create \
    --location="$REGION" --type=firestore-native --project="$PROJECT_ID"
else
  echo "  Firestore já existe."
fi

echo "[3/7] Criando service account e permissões..."
if ! gcloud iam service-accounts describe "$SA_EMAIL" \
  --project="$PROJECT_ID" >/dev/null 2>&1; then
  gcloud iam service-accounts create "$SA_NAME" \
    --display-name="Parla Selfhost" --project="$PROJECT_ID"
fi
for role in roles/datastore.user roles/aiplatform.user \
            roles/secretmanager.secretAccessor roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:${SA_EMAIL}" --role="$role" \
    --condition=None --quiet >/dev/null
done

echo "[4/7] Verificando secrets..."
for secret in telegram-bot-token telegram-webhook-secret telegram-user-id panel-password; do
  if ! gcloud secrets describe "$secret" --project="$PROJECT_ID" >/dev/null 2>&1; then
    echo "ERRO: crie o secret '$secret' antes de continuar."
    echo "Veja docs/ai-setup-guide.md, Etapa 4."
    exit 1
  fi
done

if ! gcloud secrets describe panel-session-secret --project="$PROJECT_ID" >/dev/null 2>&1; then
  echo "  Criando panel-session-secret (chave aleatória de sessão)..."
  openssl rand -hex 32 | gcloud secrets create panel-session-secret \
    --data-file=- --replication-policy=automatic --project="$PROJECT_ID" --quiet
fi

PANEL_LEN=$(gcloud secrets versions access latest --secret=panel-password \
  --project="$PROJECT_ID" --format='get(payload.data)' | base64 -d | tr -d '\n' | wc -c)
if [[ "$PANEL_LEN" -lt 12 ]]; then
  echo "ERRO: a senha do painel precisa ter pelo menos 12 caracteres."
  echo "Crie uma nova versão de panel-password e rode o deploy de novo."
  exit 1
fi

echo "[5/7] Publicando Cloud Run..."
gcloud run deploy "$SERVICE" \
  --source . \
  --region="$REGION" \
  --service-account="$SA_EMAIL" \
  --allow-unauthenticated \
  --set-secrets="TELEGRAM_BOT_TOKEN=telegram-bot-token:latest,TELEGRAM_WEBHOOK_SECRET=telegram-webhook-secret:latest,TELEGRAM_USER_ID=telegram-user-id:latest,PANEL_PASSWORD=panel-password:latest,PANEL_SESSION_SECRET=panel-session-secret:latest" \
  --set-env-vars="GOOGLE_CLOUD_PROJECT=${PROJECT_ID},AI_MODEL=gemini-3.1-flash-lite,AI_REGION=global" \
  --min-instances=0 \
  --max-instances=3 \
  --concurrency=1 \
  --memory=512Mi \
  --timeout=60s \
  --project="$PROJECT_ID" --quiet

SERVICE_URL=$(gcloud run services describe "$SERVICE" \
  --region="$REGION" --format='value(status.url)' --project="$PROJECT_ID")

echo "[6/7] Configurando webhook..."
TOKEN=$(gcloud secrets versions access latest --secret=telegram-bot-token \
  --project="$PROJECT_ID" --format='get(payload.data)' | base64 -d)
SECRET=$(gcloud secrets versions access latest --secret=telegram-webhook-secret \
  --project="$PROJECT_ID" --format='get(payload.data)' | base64 -d)
curl -s -X POST "https://api.telegram.org/bot${TOKEN}/setWebhook" \
  --data-urlencode "url=${SERVICE_URL}/webhook" \
  --data-urlencode "secret_token=${SECRET}" \
  -d "max_connections=10" \
  -d 'allowed_updates=["message"]' >/tmp/parla-webhook-response.json

echo "[7/7] Health check..."
curl -s "${SERVICE_URL}/health"
echo

if [[ "${ENABLE_REPORT:-0}" == "1" ]]; then
  echo "Criando relatório mensal opcional..."
  REPORT_SA_NAME="parla-relatorio-sa"
  REPORT_SA_EMAIL="${REPORT_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
  if ! gcloud iam service-accounts describe "$REPORT_SA_EMAIL" \
    --project="$PROJECT_ID" >/dev/null 2>&1; then
    gcloud iam service-accounts create "$REPORT_SA_NAME" \
      --display-name="Parla Relatório" --project="$PROJECT_ID"
  fi
  for role in roles/datastore.viewer roles/secretmanager.secretAccessor \
              roles/logging.logWriter roles/run.developer; do
    gcloud projects add-iam-policy-binding "$PROJECT_ID" \
      --member="serviceAccount:${REPORT_SA_EMAIL}" --role="$role" \
      --condition=None --quiet >/dev/null
  done
  gcloud run jobs deploy "$REPORT_SERVICE" \
    --source . \
    --region="$REGION" \
    --service-account="$REPORT_SA_EMAIL" \
    --command=python \
    --args=-m,app.jobs.relatorio_mensal \
    --set-secrets="TELEGRAM_BOT_TOKEN=telegram-bot-token:latest,TELEGRAM_USER_ID=telegram-user-id:latest" \
    --set-env-vars="GOOGLE_CLOUD_PROJECT=${PROJECT_ID},REPORT_TIMEZONE=America/Sao_Paulo" \
    --max-retries=1 --task-timeout=300 --memory=512Mi \
    --project="$PROJECT_ID" --quiet
  gcloud scheduler jobs create http "$REPORT_SERVICE" \
    --location="$REGION" \
    --schedule="0 9 5 * *" \
    --time-zone="America/Sao_Paulo" \
    --uri="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${REPORT_SERVICE}:run" \
    --http-method=POST \
    --oauth-service-account-email="$REPORT_SA_EMAIL" \
    --project="$PROJECT_ID" --quiet 2>/dev/null || \
  gcloud scheduler jobs update http "$REPORT_SERVICE" \
    --location="$REGION" \
    --schedule="0 9 5 * *" \
    --time-zone="America/Sao_Paulo" \
    --uri="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${REPORT_SERVICE}:run" \
    --http-method=POST \
    --oauth-service-account-email="$REPORT_SA_EMAIL" \
    --project="$PROJECT_ID" --quiet
fi

echo
echo "Pronto."
echo "URL: ${SERVICE_URL}"
echo "Painel: ${SERVICE_URL}/painel (senha pessoal definida por você)"
echo "Health: ${SERVICE_URL}/health"
echo "Teste no Telegram: envie /start e depois 'Gastei R\$ 25 no almoço'."
echo "Depois conduza o Tour de Configuração e Uso (docs/ai-setup-guide.md, Etapa 8)."
echo "Configure um orçamento em https://console.cloud.google.com/billing/budgets"
