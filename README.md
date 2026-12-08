# Parla Selfhost

Um assistente financeiro pessoal no Telegram, para **uma pessoa**, rodando na
sua própria conta Google Cloud. Você conversa com o bot, ele entende frases como
“Gastei R$ 25 no almoço” e guarda tudo no Firestore. Sem painel comercial, sem
assinatura e sem multi-tenant.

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

Nunca grave .env, token do Telegram, chave do Google ou qualquer segredo no Git.
Valide o .gitignore antes de qualquer commit.

No fim, teste de verdade: eu envio "Gastei R$ 25 no almoço" no Telegram e você
confirma que o bot respondeu e que o lançamento apareceu no Firestore. Depois me
mostre como configurar um alerta de orçamento no GCP.
```

O agente vai pedir suas decisões (projeto, região, orçamento) e executar os
comandos. Você não precisa entender os detalhes técnicos.

## O que ele instala

```text
Telegram  →  Cloud Run (FastAPI)  →  Gemini 3.1 Flash-Lite
                    ↓
                Firestore Native
```

- **Cloud Run** com escala para zero: você paga só quando o bot recebe mensagem.
- **Firestore** para os lançamentos.
- **Secret Manager** para o token do bot e o segredo do webhook.
- **Vertex AI** no endpoint `global`, modelo `gemini-3.1-flash-lite`.

## Custo e segurança

- Configure um **orçamento com alerta** no GCP (o guia mostra onde). Alerta não
  bloqueia o serviço; ele avisa.
- O token do bot é uma credencial total. Nunca cole em chat, issue, print ou
  commit. O guia usa o Secret Manager.
- O bot só responde ao seu `TELEGRAM_USER_ID`; qualquer outra pessoa recebe
  “não autorizado”.
- Não há dashboard web neste repositório. O Telegram é a interface, o que
  mantém o custo mínimo. Para um painel, use o Parla comercial.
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

O webhook precisa de uma URL pública (Cloud Run ou um túnel) para o Telegram
entregar mensagens. Para testar o classificador sem Telegram, rode os testes.

## Documentos

- [Roteiro para o agente de IA](docs/ai-setup-guide.md)
- [Implantação manual](docs/deployment.md)
- [Arquitetura](docs/architecture.md)
- [Segurança](docs/security.md)
- [Custos](docs/cost-estimate.md)
- [Problemas comuns](docs/troubleshooting.md)

## Licença

MIT. Use, altere e hospede para você.
