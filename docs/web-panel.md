# Painel web pessoal

O Parla Selfhost inclui um painel leve, servido pelo mesmo Cloud Run do bot. Ele
foi feito para **um único dono** e pode ser instalado na tela inicial do celular
como um aplicativo. Não há cadastro, multi-tenant, painel comercial nem escrita
de dados pelo navegador.

![Painel no celular](screenshots/painel-mobile.png)

Mais telas, do login ao relatório do Telegram, estão em
[Exemplos visuais](exemplos.md).

## O que o painel mostra

- Receitas, despesas e saldo do mês.
- Quanto foi investido no mês, quando houver aporte ou resgate.
- Despesas agrupadas por categoria, em barras simples.
- Os lançamentos do mês, com descrição, categoria, data e valor.
- Navegação para meses anteriores.
- Instruções de instalação no Android e no iPhone.

O painel lê apenas os lançamentos do `TELEGRAM_USER_ID` configurado. Não existe
seletor de usuário nem parâmetro de conta na URL.

## Rotas

| Rota | Função |
|---|---|
| `/` | Redireciona para `/painel` |
| `/painel` | Resumo do mês, após login |
| `/painel/entrar` | Formulário de senha (POST) |
| `/painel/sair` | Encerra a sessão (POST) |
| `/manifest.webmanifest` | Dados de instalação do aplicativo |
| `/sw.js` | Service worker que guarda apenas o “casco” visual |
| `/static/*` | CSS, JavaScript e ícones |
| `/health` | Verificação de saúde, pública |

## Autenticação

O acesso usa **senha pessoal + cookie de sessão assinado**, sem banco de sessão:

1. A senha fica no secret `panel-password` e chega ao serviço pela variável
   `PANEL_PASSWORD`.
2. A comparação usa `secrets.compare_digest`, em tempo constante.
3. A senha precisa ter pelo menos **12 caracteres**. Com menos, o painel fica
   desativado e mostra “Painel ainda não ativado”; o bot continua funcionando.
4. Após o login, o serviço grava um cookie `HttpOnly`, `SameSite=Lax`, `Secure`
   quando a conexão é HTTPS, com validade padrão de 30 dias.
5. O cookie contém versão, data de emissão e uma assinatura HMAC-SHA256 derivada
   da senha e de `PANEL_SESSION_SECRET`. Sem esses valores, ninguém consegue
   forjar a sessão.
6. A assinatura e a idade são validadas a cada acesso. Sessões expiradas voltam
   para a tela de senha. Trocar a senha ou o segredo invalida os cookies antigos.
7. Após 5 tentativas erradas em 10 minutos, a origem recebe “Muitas tentativas” e
   precisa esperar. O limite é em memória, por instância; com `max-instances=3`
   ele continua tornando a força bruta inviável para uma senha forte.

O formulário não informa se a senha existe, se está perto da correta ou se o
usuário errou apenas um caractere. A resposta é sempre genérica.

## Segredos

| Secret | Variável | Para que serve |
|---|---|---|
| `panel-password` | `PANEL_PASSWORD` | Senha pessoal do painel |
| `panel-session-secret` | `PANEL_SESSION_SECRET` | Assina o cookie de sessão |

Crie os dois no Secret Manager. O script `infra/deploy.sh` cria
`panel-session-secret` automaticamente se ele não existir; a senha é sempre
escolhida pelo usuário. O deploy monta os dois no Cloud Run.

Comandos manuais (macOS/Linux/Git Bash):

```bash
read -s -p "Senha do painel (mínimo 12 caracteres): " PANEL_PASSWORD
echo
printf '%s' "$PANEL_PASSWORD" > /tmp/parla-panel-password.txt
gcloud secrets create panel-password \
  --data-file=/tmp/parla-panel-password.txt \
  --replication-policy=automatic --project=MEU_PROJETO
rm /tmp/parla-panel-password.txt
unset PANEL_PASSWORD

openssl rand -hex 32 | gcloud secrets create panel-session-secret \
  --data-file=- --replication-policy=automatic --project=MEU_PROJETO
```

O deploy precisa das duas variáveis:

```bash
--set-secrets="...,PANEL_PASSWORD=panel-password:latest,PANEL_SESSION_SECRET=panel-session-secret:latest"
```

`PANEL_SESSION_DAYS` é opcional e vale 30 por padrão.

## Segurança aplicada

- Nenhum dado financeiro aparece antes do login.
- Todas as respostas do painel usam `Cache-Control: no-store`.
- Cabeçalhos: `Content-Security-Policy` restritiva, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, `X-Content-Type-Options: nosniff` e
  `Permissions-Policy` sem câmera, microfone ou localização.
- Não há JavaScript inline nem CSS inline; a política de conteúdo permite apenas
  arquivos do próprio site.
- Descrições e categorias são escapadas antes de entrar no HTML.
- O service worker **não guarda páginas** com dados financeiros. Ele armazena só
  CSS, JavaScript, ícones e o manifesto. Ao abrir o painel, a página sempre vem
  da rede.
- O painel é somente leitura: não há rota para criar, editar ou apagar
  lançamentos pelo navegador.
- O `PANEL_PASSWORD` e o `PANEL_SESSION_SECRET` nunca são escritos em log,
  commit ou resposta HTTP.
- O `/docs` e o `/openapi.json` do FastAPI ficam desativados no serviço.

## Instalação no celular

**Android (Chrome):** abra o link, toque no menu `⋮`, escolha **Adicionar à tela
inicial** ou **Instalar aplicativo** e confirme.

**iPhone (Safari):** abra o link no Safari, toque em **Compartilhar** (quadrado
com a seta para cima), escolha **Adicionar à Tela de Início** e toque em
**Adicionar**. Precisa ser o Safari.

Depois de instalar, abra pelo ícone. O painel usa a sessão salva no aparelho; se
expirar, pede a senha novamente.

## Trocar ou recuperar a senha

1. Crie uma nova versão do secret com a senha nova, sem mostrá-la no chat.
2. Atualize o Cloud Run para carregar `panel-password:latest`.
3. A troca da senha já encerra todas as sessões antigas. Se quiser reforçar,
   crie também uma nova versão de `panel-session-secret` e atualize o serviço.
   Todos os aparelhos voltam para a tela de senha.

Não existe “esqueci minha senha” por e-mail: o painel é single-user e não tem
cadastro. A recuperação é feita pelo Secret Manager, com o agente de IA guiando
o usuário.

## Limitações conhecidas

- O painel é somente leitura nesta versão. Para lançar, editar ou apagar, use o
  Telegram.
- Não há login com Google, MFA ou múltiplos usuários. É uma escolha de escopo
  para manter o custo e a superfície de ataque pequenos.
- O limite de tentativas é por instância do Cloud Run, não global.
- O service worker deixa o aplicativo instalável, mas não permite abrir o resumo
  offline; os dados financeiros não são armazenados no aparelho.
- O layout foi testado em navegador de desktop e por testes de DOM; uma revisão
  visual em aparelhos físicos ainda é recomendada.

## Desenvolvimento e testes

```bash
PANEL_PASSWORD="senha-local-com-12" \
PANEL_SESSION_SECRET="segredo-local-de-teste-123456" \
uvicorn app.main:app --reload
```

Abra `http://localhost:8000/painel`.

Os testes cobrem senha ausente, login correto e incorreto, cookie adulterado e
expirado, limite de tentativas, logout, isolamento por usuário, escape de HTML,
cabeçalhos de segurança, manifesto, service worker e ícones:

```bash
pytest -q tests/test_painel.py
```
