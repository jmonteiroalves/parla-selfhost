"""Autenticação simples e segura do painel pessoal.

O painel é single-user. A senha fica no Secret Manager (ou em `.env` local) e
nunca no código. O acesso é mantido por um cookie assinado (HMAC-SHA256), com
`HttpOnly`, `SameSite=Lax`, validade curta e sem estado no servidor.

Não há cadastro: quem não tem a senha não vê nenhum dado financeiro.
"""

import hashlib
import hmac
import secrets
import threading
import time

from app.config import Settings

NOME_COOKIE = "parla_painel"
MIN_SENHA = 12
DIAS_SESSAO_PADRAO = 30
_VERSAO = "v1"


def senha_configurada(settings: Settings) -> bool:
    """O painel só existe quando há uma senha pessoal forte configurada."""
    return len(settings.panel_password or "") >= MIN_SENHA


def verificar_senha(settings: Settings, senha: str) -> bool:
    """Compara a senha em tempo constante, sem revelar o tamanho correto.

    As duas entradas passam por SHA-256 antes da comparação: o tempo não
    depende do tamanho da senha digitada nem da senha guardada.
    """
    if not senha_configurada(settings):
        return False
    digitada = hashlib.sha256((senha or "").encode("utf-8")).digest()
    guardada = hashlib.sha256(settings.panel_password.encode("utf-8")).digest()
    return secrets.compare_digest(digitada, guardada)


def _chave_assinatura(settings: Settings) -> bytes:
    """Deriva a chave da senha e do segredo de sessão.

    Trocar a senha (ou o segredo) invalida imediatamente os cookies antigos.
    """
    base = f"parla-painel-sessao:{settings.panel_password}".encode()
    if settings.panel_session_secret:
        return hmac.new(
            settings.panel_session_secret.encode("utf-8"), base, hashlib.sha256
        ).digest()
    return hashlib.sha256(base).digest()


def _assinar(settings: Settings, payload: str) -> str:
    return hmac.new(_chave_assinatura(settings), payload.encode(), hashlib.sha256).hexdigest()


def criar_cookie(settings: Settings, agora: float | None = None) -> str:
    """Cria o valor do cookie de sessão: versão, emissão e assinatura."""
    emitido = int(agora if agora is not None else time.time())
    payload = f"{_VERSAO}.{emitido}"
    return f"{payload}.{_assinar(settings, payload)}"


def cookie_valido(settings: Settings, valor: str | None, agora: float | None = None) -> bool:
    """Valida assinatura e validade do cookie sem consultar o banco."""
    if not valor or not senha_configurada(settings):
        return False
    partes = valor.split(".")
    if len(partes) != 3 or partes[0] != _VERSAO:
        return False
    try:
        emitido = int(partes[1])
    except ValueError:
        return False

    payload = f"{partes[0]}.{partes[1]}"
    esperado = _assinar(settings, payload)
    if not secrets.compare_digest(partes[2], esperado):
        return False

    momento = agora if agora is not None else time.time()
    dias = max(1, int(settings.panel_session_days or DIAS_SESSAO_PADRAO))
    idade = momento - emitido
    # Um minuto de tolerância cobre relógios levemente adiantados.
    return -60 <= idade <= dias * 86400


def autenticado(settings: Settings, valor_cookie: str | None) -> bool:
    """Atalho usado pelo painel."""
    return cookie_valido(settings, valor_cookie)


class LimitadorTentativas:
    """Limita tentativas de senha por origem, em memória e por instância.

    Cloud Run tem no máximo 3 instâncias; o limite por instância ainda torna a
    força bruta inviável e não exige banco nem Redis.
    """

    def __init__(self, max_tentativas: int = 5, janela_segundos: int = 600):
        self.max_tentativas = max_tentativas
        self.janela_segundos = janela_segundos
        self._falhas: dict[str, list[float]] = {}
        self._trava = threading.Lock()

    def _recentes(self, chave: str, agora: float) -> list[float]:
        limite = agora - self.janela_segundos
        return [instante for instante in self._falhas.get(chave, []) if instante > limite]

    def bloqueado(self, chave: str, agora: float | None = None) -> bool:
        momento = agora if agora is not None else time.time()
        with self._trava:
            recentes = self._recentes(chave, momento)
            if recentes:
                self._falhas[chave] = recentes
            else:
                self._falhas.pop(chave, None)
            return len(recentes) >= self.max_tentativas

    def registrar_falha(self, chave: str, agora: float | None = None) -> None:
        momento = agora if agora is not None else time.time()
        with self._trava:
            self._falhas[chave] = self._recentes(chave, momento) + [momento]
            # Evita crescimento sem limite em um serviço de longa duração.
            if len(self._falhas) > 1000:
                self._falhas = {
                    origem: instantes
                    for origem, instantes in self._falhas.items()
                    if self._recentes(origem, momento)
                }

    def limpar(self, chave: str) -> None:
        with self._trava:
            self._falhas.pop(chave, None)
