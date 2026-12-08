"""Painel web pessoal: resumo do mês, lançamentos e instalação no celular."""

import html
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse

from app.config import Settings
from app.domain.categories import grupo_para_display
from app.domain.models import Lancamento
from app.domain.periodos import nome_mes, validar_mes_referencia
from app.web.auth import (
    DIAS_SESSAO_PADRAO,
    NOME_COOKIE,
    LimitadorTentativas,
    autenticado,
    criar_cookie,
    senha_configurada,
    verificar_senha,
)

logger = logging.getLogger(__name__)

router = APIRouter(include_in_schema=False)

STATIC_DIR = Path(__file__).parent / "static"

CABECALHOS_SEGURANCA = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Robots-Tag": "noindex, nofollow",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "connect-src 'self'; manifest-src 'self'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    ),
}

TIPOS = {
    "DESPESA": ("Despesa", "despesa", "-"),
    "RECEITA": ("Receita", "receita", "+"),
    "APORTE": ("Investimento", "aporte", ""),
    "RESGATE": ("Resgate", "resgate", ""),
}


def _e(valor: object) -> str:
    """Escapa qualquer texto vindo do banco antes de entrar no HTML."""
    return html.escape(str(valor), quote=True)


def _brl(centavos: int) -> str:
    sinal = "-" if centavos < 0 else ""
    numero = f"{abs(int(centavos)) / 100:,.2f}"
    numero = numero.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sinal}R$ {numero}"


def _mes_atual(settings: Settings) -> str:
    return datetime.now(ZoneInfo(settings.report_timezone)).strftime("%Y-%m")


def _deslocar_mes(mes: str, delta: int) -> str:
    ano, numero = (int(parte) for parte in mes.split("-"))
    indice = ano * 12 + (numero - 1) + delta
    return f"{indice // 12:04d}-{indice % 12 + 1:02d}"


def _mes_valido(mes: str | None, padrao: str) -> str:
    if not mes or not validar_mes_referencia(mes):
        return padrao
    ano = int(mes[:4])
    return mes if 2000 <= ano <= 2100 else padrao


def _rotulo_mes(mes: str) -> str:
    nome = nome_mes(mes).split("/")[0]
    return f"{nome.capitalize()} de {mes[:4]}"


def _data_curta(data_iso: str) -> str:
    try:
        return datetime.strptime(data_iso, "%Y-%m-%d").strftime("%d/%m")
    except (TypeError, ValueError):
        return data_iso


def _cabecalho(titulo: str) -> str:
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="theme-color" content="#0c1f1a">
<meta name="color-scheme" content="dark">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Parla">
<meta name="application-name" content="Parla">
<meta name="format-detection" content="telephone=no">
<title>{_e(titulo)}</title>
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" type="image/png" sizes="32x32" href="/static/favicon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/static/icon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="/static/apple-touch-icon.png">
<link rel="stylesheet" href="/static/painel.css">
</head>
<body>
"""


def _rodape(autenticado_: bool) -> str:
    sair = ""
    if autenticado_:
        sair = """
<form class="sair" method="post" action="/painel/sair">
  <button type="submit">Sair do painel</button>
</form>"""
    return f"""
<footer>
  <p>Seus lançamentos ficam na sua própria conta do Google Cloud.</p>
  {sair}
</footer>
<script src="/static/painel.js" defer></script>
</body>
</html>
"""


def _pagina_login(erro: str | None = None, status: int = 200) -> HTMLResponse:
    mensagem = ""
    if erro:
        mensagem = f'<p class="aviso" role="alert">{_e(erro)}</p>'
    corpo = f"""{_cabecalho("Entrar · Parla")}
<main class="entrar">
  <div class="marca" aria-hidden="true"><span></span></div>
  <h1>Parla</h1>
  <p class="sub">Seu resumo financeiro, só para você.</p>
  {mensagem}
  <form method="post" action="/painel/entrar" class="cartao formulario">
    <label for="senha">Sua senha pessoal</label>
    <input id="senha" name="senha" type="password" autocomplete="current-password"
           autofocus required>
    <button type="submit">Entrar</button>
  </form>
  <p class="dica">A senha foi escolhida por você durante a instalação e guardada
  no seu Google Cloud. Ela não aparece em nenhum lugar deste site.</p>
</main>
{_rodape(False)}"""
    return HTMLResponse(corpo, status_code=status, headers=CABECALHOS_SEGURANCA)


def _pagina_painel_desativado() -> HTMLResponse:
    corpo = f"""{_cabecalho("Painel · Parla")}
<main class="entrar">
  <div class="marca" aria-hidden="true"><span></span></div>
  <h1>Painel ainda não ativado</h1>
  <p class="sub">O bot continua funcionando no Telegram.</p>
  <div class="cartao">
    <p>Falta definir a senha pessoal do painel no Google Cloud. Peça ao seu
    agente de IA para concluir esta etapa da instalação.</p>
  </div>
</main>
{_rodape(False)}"""
    return HTMLResponse(corpo, status_code=503, headers=CABECALHOS_SEGURANCA)


def _cartoes(resumo: dict) -> str:
    saldo = resumo["saldo"]
    classe_saldo = "positivo" if saldo >= 0 else "negativo"
    return f"""
<section class="resumo" aria-label="Resumo do mês">
  <article class="cartao numero receita">
    <p class="rotulo">Receitas</p>
    <p class="valor">{_brl(resumo["total_receitas"])}</p>
  </article>
  <article class="cartao numero despesa">
    <p class="rotulo">Despesas</p>
    <p class="valor">{_brl(resumo["total_despesas"])}</p>
  </article>
  <article class="cartao numero saldo {classe_saldo}">
    <p class="rotulo">Saldo do mês</p>
    <p class="valor">{_brl(saldo)}</p>
  </article>
</section>"""


def _frase_do_mes(resumo: dict) -> str:
    receitas = resumo["total_receitas"]
    despesas = resumo["total_despesas"]
    if receitas <= 0:
        if despesas > 0:
            return "Ainda não há receitas registradas neste mês."
        return "Nenhum movimento neste mês ainda."
    percentual = round(despesas / receitas * 100)
    if percentual > 100:
        return f"As despesas passaram das receitas em {percentual - 100}%."
    return f"As despesas usaram {percentual}% das receitas do mês."


def _barras(lancamentos: list[Lancamento]) -> str:
    por_grupo: dict[str, int] = {}
    for lanc in lancamentos:
        if lanc.tipo == "DESPESA":
            por_grupo[lanc.grupo] = por_grupo.get(lanc.grupo, 0) + lanc.valor_centavos

    if not por_grupo:
        return '<p class="vazio">Nenhuma despesa neste mês.</p>'

    itens = sorted(por_grupo.items(), key=lambda item: item[1], reverse=True)[:6]
    maior = max(1, max(valor for _, valor in itens))
    linhas = []
    for grupo, valor in itens:
        linhas.append(
            f"""<li>
  <div class="barra-topo">
    <span>{_e(grupo_para_display(grupo))}</span>
    <strong>{_brl(valor)}</strong>
  </div>
  <progress class="barra" value="{valor}" max="{maior}"
            aria-label="{_e(grupo_para_display(grupo))}"></progress>
</li>"""
        )
    return f'<ul class="barras">{"".join(linhas)}</ul>'


def _lista(lancamentos: list[Lancamento]) -> str:
    if not lancamentos:
        return (
            '<p class="vazio">Nenhum lançamento neste mês. Envie um gasto no '
            "Telegram e ele aparece aqui.</p>"
        )

    linhas = []
    for lanc in lancamentos[:60]:
        rotulo, classe, sinal = TIPOS.get(lanc.tipo, ("Lançamento", "outro", ""))
        descricao = lanc.descricao.strip() or grupo_para_display(lanc.grupo)
        linhas.append(
            f"""<li class="item">
  <span class="ponto {classe}" aria-hidden="true"></span>
  <div class="item-texto">
    <strong>{_e(descricao)}</strong>
    <span>{_e(rotulo)} · {_e(grupo_para_display(lanc.grupo))} ·
    {_e(_data_curta(lanc.data_lancamento))}</span>
  </div>
  <span class="item-valor {classe}">{sinal}{_brl(lanc.valor_centavos)}</span>
</li>"""
        )
    return f'<ul class="lancamentos">{"".join(linhas)}</ul>'


def _instalar() -> str:
    return """
<section class="bloco">
  <details>
    <summary>Adicionar à tela inicial do celular</summary>
    <div class="passos">
      <h3>Android</h3>
      <ol>
        <li>Abra esta página no <strong>Google Chrome</strong>.</li>
        <li>Toque no menu <strong>⋮</strong> no canto superior direito.</li>
        <li>Escolha <strong>Adicionar à tela inicial</strong> ou
            <strong>Instalar aplicativo</strong> e confirme.</li>
      </ol>
      <h3>iPhone</h3>
      <ol>
        <li>Abra esta página no <strong>Safari</strong>. Precisa ser o Safari.</li>
        <li>Toque no botão <strong>Compartilhar</strong> (quadrado com a seta
            para cima).</li>
        <li>Escolha <strong>Adicionar à Tela de Início</strong> e toque em
            <strong>Adicionar</strong>.</li>
      </ol>
      <p class="dica">Depois é só abrir o ícone do Parla na tela inicial.</p>
    </div>
  </details>
</section>"""


def _pagina_painel(
    settings: Settings,
    mes: str,
    resumo: dict,
    lancamentos: list[Lancamento],
) -> HTMLResponse:
    anterior = _deslocar_mes(mes, -1)
    proximo = _deslocar_mes(mes, 1)
    hoje = _mes_atual(settings)

    if mes >= hoje:
        link_proximo = '<span class="seta desativada" aria-hidden="true">›</span>'
    else:
        link_proximo = f'<a href="/painel?mes={proximo}" aria-label="Próximo mês">›</a>'

    aporte = resumo.get("aporte_liquido", 0)
    linha_aporte = (
        f'<p class="investido">Investido no mês: <strong>{_brl(aporte)}</strong></p>'
        if aporte
        else ""
    )
    quantidade = resumo.get("quantidade_lancamentos", 0)
    contagem = (
        f'<span class="contagem">{quantidade} lançamento{"s" if quantidade != 1 else ""}</span>'
        if quantidade
        else ""
    )

    corpo = f"""{_cabecalho("Parla · Seu mês")}
<main class="painel">
  <header class="topo">
    <div class="topo-marca">
      <div class="marca pequena" aria-hidden="true"><span></span></div>
      <span>Parla</span>
    </div>
    <button type="button" class="instalar" data-instalar hidden>Instalar aplicativo</button>
  </header>

  <nav class="mes" aria-label="Escolher mês">
    <a href="/painel?mes={anterior}" aria-label="Mês anterior">‹</a>
    <h1>{_e(_rotulo_mes(mes))}</h1>
    {link_proximo}
  </nav>

  {_cartoes(resumo)}
  <p class="frase">{_e(_frase_do_mes(resumo))}</p>
  {linha_aporte}

  <section class="bloco">
    <div class="bloco-topo">
      <h2>Onde o dinheiro foi</h2>
      {contagem}
    </div>
    {_barras(lancamentos)}
  </section>

  <section class="bloco">
    <h2>Lançamentos do mês</h2>
    {_lista(lancamentos)}
  </section>

  {_instalar()}
</main>
{_rodape(True)}"""
    return HTMLResponse(corpo, status_code=200, headers=CABECALHOS_SEGURANCA)


def _limiter(request: Request) -> LimitadorTentativas:
    return request.app.state.login_limiter


def _origem(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    encaminhado = request.headers.get("x-forwarded-for", "")
    return encaminhado.split(",")[0].strip() or "desconhecido"


def _cookie_seguro(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return proto.split(",")[0].strip().lower() == "https"


@router.get("/")
async def raiz():
    """A raiz leva ao painel, que decide entre login e resumo."""
    return RedirectResponse("/painel", status_code=307)


@router.get("/painel")
async def painel(request: Request, mes: str | None = None):
    """Mostra o resumo do mês para o dono autenticado."""
    settings: Settings = request.app.state.settings

    if not senha_configurada(settings):
        return _pagina_painel_desativado()

    if not autenticado(settings, request.cookies.get(NOME_COOKIE)):
        return _pagina_login()

    mes_escolhido = _mes_valido(mes, _mes_atual(settings))

    try:
        resumo = request.app.state.report_service.resumo_mensal(
            str(settings.telegram_user_id), mes_escolhido
        )
        lancamentos = request.app.state.repository.listar_por_mes(
            str(settings.telegram_user_id), mes_escolhido, limite=200
        )
    except Exception:
        logger.exception("Falha ao carregar o painel")
        return HTMLResponse(
            f"""{_cabecalho("Parla · Indisponível")}
<main class="entrar">
  <h1>Não consegui carregar agora</h1>
  <p class="sub">Seus dados continuam salvos. Tente de novo em alguns instantes.</p>
  <p><a class="link" href="/painel">Tentar de novo</a></p>
</main>
{_rodape(True)}""",
            status_code=503,
            headers=CABECALHOS_SEGURANCA,
        )

    return _pagina_painel(settings, mes_escolhido, resumo, lancamentos)


@router.get("/painel/entrar")
async def entrar_get(request: Request):
    settings: Settings = request.app.state.settings
    if autenticado(settings, request.cookies.get(NOME_COOKIE)):
        return RedirectResponse("/painel", status_code=303)
    return _pagina_login()


@router.post("/painel/entrar")
async def entrar(request: Request):
    """Valida a senha pessoal, com limite de tentativas, e cria a sessão."""
    settings: Settings = request.app.state.settings

    if not senha_configurada(settings):
        return _pagina_painel_desativado()

    origem = _origem(request)
    limitador = _limiter(request)
    if limitador.bloqueado(origem):
        logger.warning("Muitas tentativas de acesso ao painel")
        return _pagina_login(
            "Muitas tentativas seguidas. Espere alguns minutos e tente de novo.",
            status=429,
        )

    formulario = await request.form()
    senha = str(formulario.get("senha", ""))

    if not verificar_senha(settings, senha):
        limitador.registrar_falha(origem)
        logger.warning("Senha incorreta no painel")
        return _pagina_login("Senha incorreta. Tente de novo.", status=401)

    limitador.limpar(origem)
    dias = max(1, int(settings.panel_session_days or DIAS_SESSAO_PADRAO))
    resposta = RedirectResponse("/painel", status_code=303)
    resposta.set_cookie(
        NOME_COOKIE,
        criar_cookie(settings),
        max_age=dias * 86400,
        httponly=True,
        secure=_cookie_seguro(request),
        samesite="lax",
        path="/",
    )
    return resposta


@router.post("/painel/sair")
async def sair():
    resposta = RedirectResponse("/painel", status_code=303)
    resposta.delete_cookie(NOME_COOKIE, path="/")
    return resposta


@router.get("/manifest.webmanifest")
async def manifest():
    """Manifesto de instalação para Android, Chrome e navegadores compatíveis."""
    dados = {
        "id": "/painel",
        "name": "Parla · Finanças pessoais",
        "short_name": "Parla",
        "description": "Seu resumo financeiro pessoal, direto do seu Telegram.",
        "lang": "pt-BR",
        "dir": "ltr",
        "start_url": "/painel",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait-primary",
        "background_color": "#0c1f1a",
        "theme_color": "#0c1f1a",
        "categories": ["finance", "productivity"],
        "icons": [
            {
                "src": "/static/icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": "/static/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": "/static/icon-maskable-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
    }
    return JSONResponse(
        dados,
        media_type="application/manifest+json",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/sw.js")
async def service_worker():
    """Service worker na raiz para poder controlar o escopo do painel."""
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={
            "Cache-Control": "no-cache",
            "Service-Worker-Allowed": "/",
        },
    )
