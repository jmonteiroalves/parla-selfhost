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
