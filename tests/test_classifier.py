"""Testes do classificador de IA (com modelo mockado, sem chamadas pagas)."""

import json
from datetime import datetime

from app.ai.classifier import AIClassificador


class FakeResponse:
    """Resposta simulada do Vertex AI."""

    def __init__(self, text: str):
        self.text = text


class FakeModel:
    """Modelo simulado que retorna respostas pré-definidas."""

    def __init__(self, responses: list[str]):
        self.responses = responses
        self.chamadas = 0

    def generate_content(self, prompt, generation_config=None):
        idx = min(self.chamadas, len(self.responses) - 1)
        self.chamadas += 1
        return FakeResponse(self.responses[idx])


class TestClassificador:
    """Testes de parsing e validação da saída da IA."""

    def _classificador_com_resposta(self, settings, texto: str) -> AIClassificador:
        clf = AIClassificador(settings)
        clf._model = FakeModel([texto])
        return clf

    def test_parsing_resposta_valida(self, settings):
        """Testa parsing de resposta JSON válida da IA."""
        resposta = json.dumps(
            {
                "tipo": "DESPESA",
                "grupo": "ALIMENTACAO",
                "subgrupo": "REFEICOES",
                "descricao": "Almoço",
                "valor_centavos": 2500,
                "moeda": "BRL",
                "data_lancamento": "2026-10-15",
                "confianca": 0.95,
                "precisa_confirmacao": False,
            }
        )
        clf = self._classificador_com_resposta(settings, resposta)
        resultado = clf.classificar("Gastei R$ 25 no almoço.", datetime(2026, 10, 15, 12, 0))

        assert resultado is not None
        assert resultado.tipo == "DESPESA"
        assert resultado.grupo == "ALIMENTACAO"
        assert resultado.valor_centavos == 2500

    def test_parsing_json_com_markdown(self, settings):
        """Testa parsing quando a IA envolve o JSON em code block."""
        payload = json.dumps(
            {
                "tipo": "RECEITA",
                "grupo": "SALARIO",
                "descricao": "Salário",
                "valor_centavos": 450000,
                "moeda": "BRL",
                "data_lancamento": "2026-10-05",
                "confianca": 0.9,
                "precisa_confirmacao": False,
            }
        )
        resposta = f"```json\n{payload}\n```"
        clf = self._classificador_com_resposta(settings, resposta)
        resultado = clf.classificar("Recebi salário", datetime(2026, 10, 15))

        assert resultado is not None
        assert resultado.tipo == "RECEITA"
        assert resultado.valor_centavos == 450000

    def test_json_invalido_retorna_none(self, settings):
        """Testa que JSON inválido retorna None (não levanta exceção)."""
        clf = self._classificador_com_resposta(settings, "isto não é json")
        resultado = clf.classificar("mensagem", datetime(2026, 10, 15))
        assert resultado is None

    def test_aporte_valido(self, settings):
        """Testa que a IA pode classificar um aporte."""
        resposta = json.dumps(
            {
                "tipo": "APORTE",
                "grupo": "INVESTIMENTOS",
                "descricao": "Aporte",
                "valor_centavos": 100000,
                "moeda": "BRL",
                "data_lancamento": "2026-10-15",
                "confianca": 0.95,
                "precisa_confirmacao": False,
            }
        )
        clf = self._classificador_com_resposta(settings, resposta)
        resultado = clf.classificar("Investi R$ 1.000.", datetime(2026, 10, 15))

        assert resultado is not None
        assert resultado.tipo == "APORTE"
        assert resultado.grupo == "INVESTIMENTOS"

    def test_resgate_valido(self, settings):
        """Testa que a IA pode classificar um resgate."""
        resposta = json.dumps(
            {
                "tipo": "RESGATE",
                "grupo": "INVESTIMENTOS",
                "descricao": "Resgate",
                "valor_centavos": 10000,
                "moeda": "BRL",
                "data_lancamento": "2026-10-15",
                "confianca": 0.95,
                "precisa_confirmacao": False,
            }
        )
        clf = self._classificador_com_resposta(settings, resposta)
        resultado = clf.classificar("Saquei R$ 100 do investimento.", datetime(2026, 10, 15))

        assert resultado is not None
        assert resultado.tipo == "RESGATE"
        assert resultado.grupo == "INVESTIMENTOS"

    def test_aporte_com_grupo_invalido_retorna_none(self, settings):
        """Aporte fora de INVESTIMENTOS é rejeitado."""
        resposta = json.dumps(
            {
                "tipo": "APORTE",
                "grupo": "OUTROS",
                "descricao": "Aporte",
                "valor_centavos": 100000,
                "moeda": "BRL",
                "data_lancamento": "2026-10-15",
                "confianca": 0.9,
                "precisa_confirmacao": False,
            }
        )
        clf = self._classificador_com_resposta(settings, resposta)
        resultado = clf.classificar("Investi R$ 1.000.", datetime(2026, 10, 15))

        assert resultado is None

    def test_investimento_como_receita_retorna_none(self, settings):
        """Investimento não pode ser classificado como receita."""
        resposta = json.dumps(
            {
                "tipo": "RECEITA",
                "grupo": "INVESTIMENTOS",
                "descricao": "Aporte",
                "valor_centavos": 100000,
                "moeda": "BRL",
                "data_lancamento": "2026-10-15",
                "confianca": 0.9,
                "precisa_confirmacao": False,
            }
        )
        clf = self._classificador_com_resposta(settings, resposta)
        resultado = clf.classificar("Investi R$ 1.000.", datetime(2026, 10, 15))

        assert resultado is None

    def test_grupo_invalido_retorna_none(self, settings):
        """Testa que grupo fora da lista de categorias é rejeitado."""
        resposta = json.dumps(
            {
                "tipo": "DESPESA",
                "grupo": "CATEGORIA_INVENTADA",
                "descricao": "Teste",
                "valor_centavos": 1000,
                "moeda": "BRL",
                "data_lancamento": "2026-10-15",
                "confianca": 0.9,
                "precisa_confirmacao": False,
            }
        )
        clf = self._classificador_com_resposta(settings, resposta)
        resultado = clf.classificar("teste", datetime(2026, 10, 15))
        assert resultado is None

    def test_retry_apos_falha(self, settings):
        """Testa retry quando a primeira resposta é inválida."""
        clf = AIClassificador(settings)
        clf._model = FakeModel(
            [
                "resposta inválida",
                json.dumps(
                    {
                        "tipo": "DESPESA",
                        "grupo": "OUTROS",
                        "descricao": "Teste",
                        "valor_centavos": 500,
                        "moeda": "BRL",
                        "data_lancamento": "2026-10-15",
                        "confianca": 0.8,
                        "precisa_confirmacao": False,
                    }
                ),
            ]
        )
        resultado = clf.classificar_com_retry("teste", datetime(2026, 10, 15))
        assert resultado is not None
        assert resultado.valor_centavos == 500

    def test_precisa_confirmacao_preservado(self, settings):
        """Testa que flag de confirmação é preservada no parsing."""
        resposta = json.dumps(
            {
                "tipo": "DESPESA",
                "grupo": "OUTROS",
                "descricao": "Despesa",
                "valor_centavos": 2500,
                "moeda": "BRL",
                "data_lancamento": "2026-10-15",
                "confianca": 0.5,
                "precisa_confirmacao": True,
                "motivo_confirmacao": "Descrição ausente",
            }
        )
        clf = self._classificador_com_resposta(settings, resposta)
        resultado = clf.classificar("Paguei 25.", datetime(2026, 10, 15))

        assert resultado is not None
        assert resultado.precisa_confirmacao is True
        assert resultado.motivo_confirmacao == "Descrição ausente"
