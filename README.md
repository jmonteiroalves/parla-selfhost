# Parla Selfhost

Um assistente financeiro pessoal no Telegram, para **uma pessoa**, rodando na
sua própria conta Google Cloud. Você conversa com o bot, ele entende frases como
“Gastei R$ 25 no almoço” e guarda tudo no Firestore. Inclui um **painel web
pessoal** que pode ser instalado na tela inicial do celular, como um aplicativo.
Sem assinatura, sem multi-tenant e sem painel comercial.

> **Custo esperado:** centavos por mês no uso pessoal. Cloud Run e Firestore
> cabem no nível gratuito; a IA é cobrada por uso (cerca de US$ 0,38 por 1.000
> lançamentos no Gemini 3.1 Flash-Lite). O valor real aparece na fatura do GCP.

## O que você precisa

- Uma conta Google com **faturamento ativo** no Google Cloud (o cartão só é
  cobrado pelo uso; os níveis gratuitos cobrem o volume pessoal).
- Telegram no celular.
- Uma conta GitHub para clonar este repositório.
- Um terminal (Prompt de Comando/PowerShell no Windows, Terminal no macOS/Linux).
- Git e Python 3.12 ou mais novo.
- Uma senha pessoal para o painel, com pelo menos 12 caracteres. Você a escolhe
  e digita no terminal durante a instalação; ela não vai para o chat nem para o
  Git.

## Passo 1: instale um agente de IA no terminal

O agente conduz a configuração com você, uma etapa por vez.

**OpenCode (recomendado):** siga a instalação em
[opencode.ai](https://opencode.ai) e depois abra o terminal na pasta do projeto
e rode:

```bash
opencode
```

**Alternativas equivalentes:**

- **Claude Code:** `npm install -g @anthropic-ai/claude-code` e depois `claude`.
- **CommandCode:** instale pela página oficial e abra na pasta do projeto.

Se `npm` não existir, instale o Node.js LTS em [nodejs.org](https://nodejs.org).

## Passo 2: clone o repositório e envie o prompt

```bash
git clone https://github.com/jmonteiroalves/parla-selfhost.git
cd parla-selfhost
```

Abra o agente na pasta e cole **exatamente** este texto:

```text
Leia AGENTS.md e docs/ai-setup-guide.md deste repositório.

Conduza comigo a instalação do Parla Selfhost, uma etapa por vez, explicando em
linguagem simples. Antes de criar projeto no Google Cloud, ativar faturamento,
criar recursos ou apagar qualquer coisa, peça minha confirmação explícita.

Nunca grave .env, token do Telegram, senha do painel, chave do Google ou qualquer
segredo no Git. Valide o .gitignore antes de qualquer commit.

No fim, teste de verdade: eu envio "Gastei R$ 25 no almoço" no Telegram e você
confirma que o bot respondeu, que o lançamento apareceu no Firestore e que ele
aparece no painel.

Depois faça comigo o Tour de Configuração e Uso completo, uma etapa por vez:
primeiro o Telegram (instalar se eu não tiver, tocar em Começar, fixar a conversa
no topo, enviar o gasto de teste e ver o /resumo); depois o aplicativo na tela
inicial do celular. Pergunte se meu celular é Android ou iPhone antes de dar as
instruções e me guie até eu abrir o ícone criado e ver o lançamento de teste.
```

O agente vai pedir suas decisões (projeto, região, senha do painel, orçamento) e
executar os comandos. Você não precisa entender os detalhes técnicos. No final,
ele conduz o tour completo do Telegram e da criação do aplicativo na tela
inicial do celular, seja Android ou iPhone.

## O que ele instala

```text
Telegram  →  Cloud Run (FastAPI)  →  Gemini 3.1 Flash-Lite
                    ↓
                Firestore Native
                    ↓
        Painel web pessoal (celular)
```

- **Cloud Run** com escala para zero: você paga só quando o bot recebe mensagem
  ou alguém abre o painel.
- **Firestore** para os lançamentos.
- **Secret Manager** para o token do bot, o segredo do webhook, a senha do painel
  e a chave de sessão.
- **Vertex AI** no endpoint `global`, modelo `gemini-3.1-flash-lite`.
- **Painel web/PWA** servido pelo próprio serviço: resumo do mês, lançamentos e
  gráfico simples por categoria. Instalável no Android (Chrome) e no iPhone
  (Safari), sem loja de aplicativos.

## O painel pessoal

- Abra a URL do serviço no navegador. Antes do login, nenhum dado financeiro é
  exibido.
- Entre com a **senha pessoal** escolhida na instalação. O acesso fica salvo por
  30 dias naquele aparelho, em um cookie protegido.
- O painel é **somente leitura** e mostra apenas os lançamentos do seu
  `TELEGRAM_USER_ID`.
- Para instalar no celular: no Android, menu **⋮ → Adicionar à tela inicial**; no
  iPhone, **Safari → Compartilhar → Adicionar à Tela de Início**.
- O guia da IA conduz essa instalação passo a passo no final.

| Tela de entrada | Painel no celular |
|---|---|
| <img src="docs/screenshots/painel-login.png" width="260" alt="Tela de senha do painel"> | <img src="docs/screenshots/painel-mobile.png" width="260" alt="Painel com resumo do mês"> |

Veja mais exemplos, incluindo as mensagens do Telegram, em
[Exemplos visuais](docs/exemplos.md).

## Custo e segurança

- Configure um **orçamento com alerta** no GCP (o guia mostra onde). Alerta não
  bloqueia o serviço; ele avisa.
- O token do bot é uma credencial total. Nunca cole em chat, issue, print ou
  commit. O guia usa o Secret Manager.
- A senha do painel também é um segredo. Ela é digitada com eco desligado e
  gravada apenas no Secret Manager. Para trocar, crie uma nova versão do secret
  e atualize o Cloud Run.
- O bot só responde ao seu `TELEGRAM_USER_ID`; qualquer outra pessoa recebe
  “não autorizado”.
- O painel tem limite de tentativas de senha, cookie `HttpOnly`, cabeçalhos de
  segurança e nenhum cache de páginas com dados financeiros.
- Para apagar tudo, o guia tem uma seção de limpeza com confirmação.

## Desenvolvimento local

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # preencha apenas localmente
pytest -q
ruff check .
uvicorn app.main:app --reload
```

Para testar o painel localmente, defina `PANEL_PASSWORD` com 12+ caracteres no
`.env` e abra `http://localhost:8000/painel`. Sem a senha, o painel mostra
“ainda não ativado” e o bot continua funcionando.

O webhook precisa de uma URL pública (Cloud Run ou um túnel) para o Telegram
entregar mensagens. Para testar o classificador sem Telegram, rode os testes.

## Documentos

- [Roteiro para o agente de IA](docs/ai-setup-guide.md)
- [Painel web pessoal](docs/web-panel.md)
- [Exemplos visuais do painel e do Telegram](docs/exemplos.md)
- [Implantação manual](docs/deployment.md)
- [Arquitetura](docs/architecture.md)
- [Segurança](docs/security.md)
- [Custos](docs/cost-estimate.md)
- [Problemas comuns](docs/troubleshooting.md)

## Licença

MIT. Use, altere e hospede para você.
