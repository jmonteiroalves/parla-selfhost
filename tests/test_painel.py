"""Testes do painel web single-user e dos arquivos de instalação (PWA)."""

import time
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.domain.models import Lancamento, StatusLancamento
from app.main import create_app
from app.services.report_service import ReportService
from app.web.auth import NOME_COOKIE, criar_cookie

SENHA = "senha-pessoal-forte-123"
MES = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%Y-%m")


class RepositorioFalso:
    """Repositório em memória com o mesmo contrato usado pelo painel."""

    def __init__(self, itens):
        self.itens = itens

    def listar_por_mes(self, user_id, mes, tipo=None, limite=100):
        resultado = [
            item
            for item in self.itens
            if item.user_id == str(user_id)
            and item.mes_referencia == mes
            and item.status == StatusLancamento.CONFIRMADO
        ]
        if tipo:
            resultado = [item for item in resultado if item.tipo == tipo]
        return resultado[:limite]

    def agregar_por_mes(self, user_id, mes):
        itens = self.listar_por_mes(user_id, mes, limite=10000)
        despesa = sum(i.valor_centavos for i in itens if i.tipo == "DESPESA")
        receita = sum(i.valor_centavos for i in itens if i.tipo == "RECEITA")
        aporte = sum(i.valor_centavos for i in itens if i.tipo == "APORTE")
        resgate = sum(i.valor_centavos for i in itens if i.tipo == "RESGATE")
        return {
            "despesa_centavos": despesa,
            "receita_centavos": receita,
            "saldo_centavos": receita - despesa,
            "aporte_centavos": aporte,
            "resgate_centavos": resgate,
            "aporte_liquido_centavos": aporte - resgate,
            "quantidade_aportes": sum(1 for i in itens if i.tipo == "APORTE"),
            "quantidade_resgates": sum(1 for i in itens if i.tipo == "RESGATE"),
            "quantidade": len(itens),
        }

    def saldo_investimentos(self, user_id):
        saldo = 0
        for item in self.itens:
            if item.user_id != str(user_id):
                continue
            if item.tipo == "APORTE":
                saldo += item.valor_centavos
            elif item.tipo == "RESGATE":
                saldo -= item.valor_centavos
        return saldo


def _lancamento(
    descricao="Almoço",
    valor=2500,
    tipo="DESPESA",
    user_id="123456789",
    mes=MES,
):
    return Lancamento(
        id=f"id-{descricao}",
        user_id=user_id,
        tipo=tipo,
        grupo="ALIMENTACAO" if tipo == "DESPESA" else "SALARIO",
        descricao=descricao,
        valor_centavos=valor,
        data_lancamento=f"{mes}-10",
        data_hora_criacao=datetime.now(),
        status=StatusLancamento.CONFIRMADO,
    )


def _app(itens=None, senha=SENHA):
    app = create_app()
    settings = Settings(
        telegram_bot_token="test-token",
        telegram_webhook_secret="test-secret",
        telegram_user_id=123456789,
        google_cloud_project="test-project",
        ai_model="test-model",
        panel_password=senha,
        panel_session_secret="segredo-de-sessao-de-teste-123456",
    )
    repositorio = RepositorioFalso(itens or [])
    app.state.settings = settings
    app.state.repository = repositorio
    app.state.report_service = ReportService(settings, repositorio)
    return app


@pytest.fixture
def client():
    itens = [
        _lancamento("Almoço", 2500),
        _lancamento("Salário", 450000, tipo="RECEITA"),
        _lancamento("Internet", 12000),
        _lancamento("De outro usuário", 999999, user_id="999"),
    ]
    return TestClient(_app(itens))


def _entrar(client, senha=SENHA, **kwargs):
    return client.post("/painel/entrar", data={"senha": senha}, **kwargs)


class TestAcesso:
    def test_sem_senha_configurada_nao_expoe_nada(self):
        client = TestClient(_app([_lancamento()], senha=""))
        resposta = client.get("/painel")
        assert resposta.status_code == 503
        assert "ainda não ativado" in resposta.text
        assert "Almoço" not in resposta.text

    def test_login_obrigatorio(self, client):
        resposta = client.get("/painel")
        assert resposta.status_code == 200
        assert "Sua senha pessoal" in resposta.text
        assert "Almoço" not in resposta.text
        assert "450.000" not in resposta.text

    def test_senha_errada_nao_cria_sessao(self, client):
        resposta = _entrar(client, "senha-errada")
        assert resposta.status_code == 401
        assert "incorreta" in resposta.text
        assert NOME_COOKIE not in client.cookies

    def test_senha_correta_cria_cookie_seguro(self, client):
        resposta = _entrar(client, follow_redirects=False)
        assert resposta.status_code == 303
        assert resposta.headers["location"] == "/painel"
        cookie = resposta.headers["set-cookie"].lower()
        assert "httponly" in cookie
        assert "samesite=lax" in cookie
        assert "path=/" in cookie

        painel = client.get("/painel")
        assert painel.status_code == 200
        assert "Almoço" in painel.text
        assert "R$ 25,00" in painel.text
        assert "R$ 4.500,00" in painel.text
        assert "R$ 145,00" in painel.text
        assert "R$ 4.355,00" in painel.text
        assert "De outro usuário" not in painel.text

    def test_cookie_em_https_tem_secure(self, client):
        resposta = _entrar(client, follow_redirects=False, headers={"x-forwarded-proto": "https"})
        assert "secure" in resposta.headers["set-cookie"].lower()

    def test_cookie_adulterado_e_rejeitado(self, client):
        client.cookies.set(NOME_COOKIE, "v1.1700000000.assinatura-falsa")
        resposta = client.get("/painel")
        assert "Sua senha pessoal" in resposta.text
        assert "Almoço" not in resposta.text

    def test_cookie_expirado_e_rejeitado(self, client):
        settings = client.app.state.settings
        antigo = criar_cookie(settings, agora=time.time() - 31 * 86400)
        client.cookies.set(NOME_COOKIE, antigo)
        resposta = client.get("/painel")
        assert "Sua senha pessoal" in resposta.text

    def test_trocar_senha_invalida_sessoes_antigas(self, client):
        _entrar(client)
        assert "Almoço" in client.get("/painel").text
        client.app.state.settings.panel_password = "outra-senha-forte-456"
        resposta = client.get("/painel")
        assert "Sua senha pessoal" in resposta.text
        assert "Almoço" not in resposta.text

    def test_sair_apaga_cookie(self, client):
        _entrar(client)
        resposta = client.post("/painel/sair", follow_redirects=False)
        assert resposta.status_code == 303
        assert NOME_COOKIE not in client.cookies
        assert "Sua senha pessoal" in client.get("/painel").text

    def test_muitas_tentativas_bloqueiam(self, client):
        for _ in range(5):
            assert _entrar(client, "errada").status_code == 401
        resposta = _entrar(client, "errada")
        assert resposta.status_code == 429
        assert "Muitas tentativas" in resposta.text

    def test_entrar_autenticado_redireciona(self, client):
        _entrar(client)
        resposta = client.get("/painel/entrar", follow_redirects=False)
        assert resposta.status_code == 303
        assert resposta.headers["location"] == "/painel"


class TestPainel:
    def test_mes_invalido_nao_quebra(self, client):
        _entrar(client)
        resposta = client.get("/painel?mes=invalido")
        assert resposta.status_code == 200
        assert "Almoço" in resposta.text

    def test_escapa_descricao_maliciosa(self, client):
        client.app.state.repository.itens.append(_lancamento("<script>alert('xss')</script>", 1000))
        _entrar(client)
        resposta = client.get("/painel")
        assert "<script>alert" not in resposta.text
        assert "&lt;script&gt;" in resposta.text

    def test_cabecalhos_de_seguranca(self, client):
        resposta = client.get("/painel")
        assert resposta.headers["cache-control"] == "no-store"
        assert resposta.headers["x-frame-options"] == "DENY"
        assert resposta.headers["referrer-policy"] == "no-referrer"
        assert "default-src 'self'" in resposta.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in resposta.headers["content-security-policy"]
        assert "max-age=31536000" in resposta.headers["strict-transport-security"]
        assert resposta.headers["x-robots-tag"] == "noindex, nofollow"

    def test_raiz_leva_ao_painel(self, client):
        resposta = client.get("/", follow_redirects=False)
        assert resposta.status_code == 307
        assert resposta.headers["location"] == "/painel"

    def test_health_continua_publico(self, client):
        resposta = client.get("/health")
        assert resposta.status_code == 200
        assert resposta.json()["status"] == "ok"


class TestPwa:
    def test_metatags_de_aplicativo(self, client):
        html = client.get("/painel").text
        assert 'rel="manifest"' in html
        assert 'name="theme-color"' in html
        assert 'name="mobile-web-app-capable"' in html
        assert 'name="apple-mobile-web-app-capable"' in html
        assert 'name="apple-mobile-web-app-title"' in html
        assert 'rel="apple-touch-icon"' in html

    def test_manifest(self, client):
        resposta = client.get("/manifest.webmanifest")
        assert resposta.status_code == 200
        assert resposta.headers["content-type"].startswith("application/manifest+json")
        dados = resposta.json()
        assert dados["start_url"] == "/painel"
        assert dados["scope"] == "/"
        assert dados["display"] == "standalone"
        assert dados["lang"] == "pt-BR"
        tamanhos = {icone["sizes"] for icone in dados["icons"]}
        assert {"192x192", "512x512"} <= tamanhos

    def test_service_worker_na_raiz(self, client):
        resposta = client.get("/sw.js")
        assert resposta.status_code == 200
        assert resposta.headers["service-worker-allowed"] == "/"
        assert "javascript" in resposta.headers["content-type"]
        assert "parla-casco" in resposta.text
        assert 'requisicao.mode === "navigate"' in resposta.text

    @pytest.mark.parametrize(
        "arquivo",
        [
            "/static/favicon-32.png",
            "/static/icon-192.png",
            "/static/icon-512.png",
            "/static/icon-maskable-512.png",
            "/static/apple-touch-icon.png",
            "/static/painel.css",
            "/static/painel.js",
        ],
    )
    def test_arquivos_do_aplicativo(self, client, arquivo):
        resposta = client.get(arquivo)
        assert resposta.status_code == 200
        assert len(resposta.content) > 100
