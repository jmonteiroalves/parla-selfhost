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
é bash; rode no Git Bash/WSL ou execute os comandos equivalentes deste guia.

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

**Nunca peça o token nem a senha do painel no chat.** Oriente a gravar em um
arquivo temporário local e criar o secret. No macOS/Linux/Git Bash:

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

### Senha do painel

Peça ao usuário para **escolher uma senha só dele**, com pelo menos 12
caracteres, e guardá-la no gerenciador de senhas. A senha não vai para o chat, o
Git ou os logs. Ela é digitada no terminal com eco desligado:

```bash
read -s -p "Senha do painel (mínimo 12 caracteres): " PANEL_PASSWORD
echo
if [ "${#PANEL_PASSWORD}" -lt 12 ]; then
  echo "A senha precisa ter pelo menos 12 caracteres."
else
  printf '%s' "$PANEL_PASSWORD" > /tmp/parla-panel-password.txt
  gcloud secrets create panel-password \
    --data-file=/tmp/parla-panel-password.txt \
    --replication-policy=automatic --project=MEU_PROJETO
  rm /tmp/parla-panel-password.txt
fi
unset PANEL_PASSWORD
```

Crie também a chave que assina a sessão do painel. Ela é aleatória e o usuário
não precisa conhecê-la:

```bash
openssl rand -hex 32 | gcloud secrets create panel-session-secret \
  --data-file=- --replication-policy=automatic --project=MEU_PROJETO
```

No PowerShell, use `Read-Host -AsSecureString`, converta para texto apenas em
memória e grave com `Set-Content -NoNewline` antes de chamar `gcloud secrets`.
Alternativa mais simples: rode esses dois blocos no Git Bash.

Confirme que os cinco secrets existem **sem mostrar os valores**:

```bash
gcloud secrets list --project=MEU_PROJETO
```

Devem aparecer `telegram-bot-token`, `telegram-user-id`,
`telegram-webhook-secret`, `panel-password` e `panel-session-secret`.

Se o secret `panel-password` já existir e o usuário quiser trocar a senha:

```bash
read -s -p "Nova senha do painel: " PANEL_PASSWORD
echo
printf '%s' "$PANEL_PASSWORD" | gcloud secrets versions add panel-password \
  --data-file=- --project=MEU_PROJETO
unset PANEL_PASSWORD
```

Depois atualize o Cloud Run para carregar a versão nova. A troca da senha já
invalida todas as sessões antigas; se quiser reforçar, rotacione também o
`panel-session-secret`.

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

Faça o deploy. O comando abaixo compila a imagem no Cloud Build, publica o Cloud
Run com escala para zero e monta os segredos do bot e do painel:

```bash
gcloud run deploy parla-selfhost \
  --source . \
  --region=southamerica-east1 \
  --service-account="$SA" \
  --allow-unauthenticated \
  --set-secrets="TELEGRAM_BOT_TOKEN=telegram-bot-token:latest,TELEGRAM_WEBHOOK_SECRET=telegram-webhook-secret:latest,TELEGRAM_USER_ID=telegram-user-id:latest,PANEL_PASSWORD=panel-password:latest,PANEL_SESSION_SECRET=panel-session-secret:latest" \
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

Abra `$SERVICE_URL` no navegador: deve aparecer a tela de senha do painel, sem
nenhum valor financeiro. Se aparecer “Painel ainda não ativado”, falta o secret
`panel-password` ou ele tem menos de 12 caracteres. Corrija e faça o deploy de
novo.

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
6. Abra `$SERVICE_URL`, entre com a senha pessoal e confirme que o lançamento de
   R$ 25,00 aparece no mês atual. Depois saia do painel.

Se a IA falhar, veja `docs/troubleshooting.md`. O endpoint do modelo precisa ser
`global`; `us-central1` pode retornar 404 para o Gemini 3.1 Flash-Lite.

## Etapa 8 — Tour de Configuração e Uso (obrigatório, 100% guiado para leigos)

Esta etapa é **obrigatória** e é a última antes de encerrar a instalação. Ela é
100% guiada, para uma pessoa sem conhecimento técnico. Não entregue apenas um
link de documentação e não pule nenhuma parte.

### Regras de condução

- Linguagem cotidiana e frases curtas. **Não use** as palavras *PWA*,
  *manifest*, *endpoint*, *webhook* ou *token* com o usuário.
- **Um passo por vez.** Dê uma instrução ou faça uma pergunta, espere o usuário
  confirmar que fez ou entendeu, e só então siga para o próximo passo.
- Se o usuário não achar um botão, peça uma captura de tela ou descreva onde ele
  costuma ficar. Não repita a mesma frase; tente outras palavras.
- Nunca peça a senha do painel. Se ele tiver perdido a senha, oriente a criar uma
  nova com segurança, sem que ele a mostre no chat.
- Se o usuário quiser ver antes como fica, as telas de exemplo estão em
  `docs/exemplos.md`. Use como referência, sem prometer que o nome do bot ou os
  valores serão iguais.

### Parte A — Telegram passo a passo no celular

1. Pergunte: **“Você já tem o Telegram instalado no celular?”**
   - Se **não**: explique que é um aplicativo de mensagens gratuito e oriente a
     baixar na **Play Store** (Android) ou na **App Store** (iPhone). Espere a
     instalação e confirme que ele abriu.
   - Se **sim**: siga para o passo 2.
2. Peça para abrir a conversa com o bot recém-criado. Se precisar, envie o link
   `https://t.me/NOME_DO_BOT`, usando o nome de usuário que ele escolheu
   (não invente).
3. Peça para tocar em **Começar** ou **Iniciar** e confirmar que o bot respondeu.
4. Peça para **fixar a conversa no topo**:
   - Android: toque e segure a conversa na lista e escolha **Fixar**.
   - iPhone: deslize a conversa para a esquerda e toque em Fixar.
5. Peça para enviar o primeiro gasto de teste, exatamente:
   **“Gastei R$ 25 no almoço”**.
6. Confirme que o bot respondeu com o lançamento. Depois peça **`/resumo`** e
   explique em uma frase o que os números significam (receitas, despesas e saldo
   do mês).
7. Só avance para a Parte B depois que o usuário confirmar que viu a resposta.

### Parte B — Criar o aplicativo da web no celular

1. **Pergunte explicitamente:** **“Seu celular é Android ou iPhone?”** Não dê as
   instruções antes da resposta.
2. Entregue o link do painel (o endereço que começa com `https://`). Explique
   em uma frase: “É o seu resumo, protegido por uma senha só sua.” Na primeira
   abertura, peça para
   digitar a **senha que ele criou na instalação**. O celular lembra por 30 dias;
   não peça a senha de volta.
3. **Se Android**, um passo por vez:
   1. Abrir o link no **Google Chrome**.
   2. Tocar no menu **⋮** no canto superior direito.
   3. Escolher **Adicionar à tela inicial** ou **Instalar aplicativo**.
   4. Confirmar. O ícone do Parla aparece na tela inicial.
4. **Se iPhone (iOS)**, um passo por vez:
   1. Abrir o link no **Safari**. Avise: “precisa ser no Safari; em outro
      navegador essa opção não aparece”.
   2. Tocar no botão **Compartilhar** (quadrado com a seta para cima).
   3. Escolher **Adicionar à Tela de Início**.
   4. Tocar em **Adicionar**. O ícone do Parla aparece na tela inicial.
5. Peça para **abrir o ícone criado na tela inicial**, não o link do navegador.
6. Peça para confirmar que o aplicativo mostra o lançamento de teste
   **“Almoço — R$ 25,00”**. Se não aparecer:
   - confira se o mês exibido é o mês atual;
   - confirme que ele entrou com a mesma senha;
   - confirme no Telegram que o lançamento foi registrado.
7. Só encerre quando o usuário confirmar que viu o lançamento dentro do
   aplicativo aberto pelo ícone.

### Fechamento

Confirme em linguagem simples que:

- o bot está fixado no topo do Telegram;
- o primeiro gasto aparece no `/resumo`;
- o aplicativo do Parla está na tela inicial;
- o lançamento de teste aparece dentro do aplicativo.

Depois entregue a URL do painel, o teste realizado, o custo estimado e o que
ficou opcional. Nunca inclua senha ou segredo no resumo.

## Etapa 9 — Orçamento e alerta

No Console do Google Cloud, abra **Faturamento → Orçamentos e alertas** e crie
um orçamento mensal baixo (por exemplo, US$ 5) com alertas em 50%, 90% e 100%.
O alerta **não bloqueia** o serviço; ele avisa por e-mail.

## Etapa 10 — Opcional: relatório mensal

O relatório é um Cloud Run Job disparado pelo Scheduler no dia 5. Ele lê o
Firestore e envia um resumo no Telegram. Se o usuário quiser, siga
`docs/deployment.md`. Se não quiser, não crie o job: o bot funciona sem ele e o
custo fica menor.

## Etapa 11 — Limpeza

Só faça com confirmação explícita. A ordem segura é:

```bash
gcloud run services delete parla-selfhost --region=southamerica-east1 --project=MEU_PROJETO
gcloud run jobs delete parla-relatorio-mensal --region=southamerica-east1 --project=MEU_PROJETO 2>/dev/null || true
gcloud scheduler jobs delete parla-relatorio-mensal --location=southamerica-east1 --project=MEU_PROJETO 2>/dev/null || true
gcloud iam service-accounts delete "parla-selfhost-sa@MEU_PROJETO.iam.gserviceaccount.com" --project=MEU_PROJETO
```

Não apague o Firestore nem o projeto sem confirmar que o usuário quer perder os
lançamentos. Secrets podem ser apagados depois, incluindo `panel-password` e
`panel-session-secret`.

## Troubleshooting rápido

| Sintoma | Causa provável | Correção |
|---|---|---|
| `PERMISSION_DENIED` ao criar recurso | faturamento ou API desativada | confira `gcloud billing projects describe` e a lista de APIs |
| bot não responde | webhook não configurado ou token inválido | rode `getWebhookInfo` e `setWebhook` de novo |
| `404` do modelo | região errada | use `AI_REGION=global` |
| `403` ao acessar Firestore | service account sem papel | conceda `roles/datastore.user` |
| `409`/duplicado | duas instâncias processando | mantenha `--concurrency=1` |
| painel diz “ainda não ativado” | secret `panel-password` ausente ou curto | crie com 12+ caracteres e refaça o deploy |
| painel recusa a senha | senha diferente da gravada | crie uma nova versão do secret e atualize o Cloud Run |
| “Muitas tentativas” | limite de segurança | espere alguns minutos e tente de novo |
| ícone não instala no iPhone | navegador diferente do Safari | abra o link no Safari |
| lançamento não aparece no app | mês errado ou usuário diferente | confira o mês no topo e o `TELEGRAM_USER_ID` |
| e-mail de cobrança | uso acima do gratuito | veja o orçamento e o Cost Explorer |

## Critério de sucesso

- `/health` responde 200.
- O bot responde somente ao `TELEGRAM_USER_ID` configurado.
- “Gastei R$ 25 no almoço” cria um documento em `lancamentos`.
- `/resumo` mostra o valor.
- O painel abre com a senha pessoal, mostra o resumo do mês e não exibe dados
  antes do login.
- O tour das Partes A e B foi concluído, com o bot fixado, o aplicativo na tela
  inicial e o lançamento de teste visível dentro do aplicativo.
- O orçamento está configurado.
