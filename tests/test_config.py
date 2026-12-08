"""Configuração padrão do selfhost."""

from app.config import Settings


def test_modelo_e_endpoint_atuais():
    settings = Settings(google_cloud_project="projeto-teste")
    assert settings.ai_model == "gemini-3.1-flash-lite"
    assert settings.ai_region == "global"
    assert settings.project == "projeto-teste"


def test_nao_tem_configuracao_comercial():
    settings = Settings()
    assert not hasattr(settings, "bq_dataset")
    assert not hasattr(settings, "stripe_secret_key")


def test_painel_desativado_por_padrao():
    settings = Settings()
    assert settings.panel_password == ""
    assert settings.panel_session_days == 30


def test_painel_aceita_senha_pessoal():
    settings = Settings(panel_password="senha-forte-123", panel_session_secret="x" * 32)
    assert settings.panel_password == "senha-forte-123"
    assert settings.panel_session_secret == "x" * 32
