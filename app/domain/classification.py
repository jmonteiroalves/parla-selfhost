"""Schema de saída da IA para classificação de lançamentos."""

from pydantic import BaseModel, Field, field_validator, model_validator


class ClassificacaoLancamento(BaseModel):
    """Output estruturado do classificador de IA."""

    tipo: str = Field(..., description="DESPESA, RECEITA, APORTE ou RESGATE")
    grupo: str = Field(..., description="Categoria principal do lançamento")
    subgrupo: str | None = Field(None, description="Subcategoria opcional")
    descricao: str = Field(..., description="Descrição normalizada do lançamento")
    valor_centavos: int = Field(..., description="Valor em centavos (inteiro)")
    moeda: str = Field(default="BRL", description="Moeda do lançamento")
    data_lancamento: str = Field(..., description="Data no formato YYYY-MM-DD")
    confianca: float = Field(default=0.9, ge=0.0, le=1.0)
    precisa_confirmacao: bool = Field(default=False)
    motivo_confirmacao: str | None = None
    multiplos_lancamentos: bool = Field(default=False)
    lancamentos: list | None = None

    @field_validator("tipo")
    @classmethod
    def tipo_valido(cls, v: str) -> str:
        from app.domain.categories import TipoLancamento

        tipos_validos = {t.value for t in TipoLancamento}
        if v not in tipos_validos:
            raise ValueError(f"tipo inválido: {v}. Válidos: {tipos_validos}")
        return v

    @field_validator("valor_centavos")
    @classmethod
    def valor_nao_negativo(cls, v: int) -> int:
        if v < 0:
            raise ValueError("valor_centavos não pode ser negativo")
        return v

    @field_validator("grupo")
    @classmethod
    def grupo_valido(cls, v: str) -> str:
        from app.domain.categories import GrupoAporte, GrupoDespesa, GrupoReceita

        grupos_validos = (
            {g.value for g in GrupoDespesa}
            | {g.value for g in GrupoReceita}
            | {g.value for g in GrupoAporte}
        )
        if v not in grupos_validos:
            raise ValueError(f"grupo inválido: {v}. Válidos: {grupos_validos}")
        return v

    @model_validator(mode="after")
    def tipo_e_grupo_compativeis(self) -> "ClassificacaoLancamento":
        """Garante que aportes/resgates fiquem no grupo de investimentos."""
        if self.tipo in ("APORTE", "RESGATE") and self.grupo != "INVESTIMENTOS":
            raise ValueError(f"{self.tipo} deve usar o grupo INVESTIMENTOS, recebido: {self.grupo}")
        if self.tipo == "RECEITA" and self.grupo == "INVESTIMENTOS":
            raise ValueError("Investimento não é receita; use APORTE ou RESGATE.")
        return self


# JSON Schema para saída estruturada do Vertex AI
CLASSIFICACAO_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "tipo": {
            "type": "string",
            "enum": ["DESPESA", "RECEITA", "APORTE", "RESGATE"],
            "description": "Tipo do lançamento",
        },
        "grupo": {
            "type": "string",
            "enum": [
                "MORADIA",
                "ALIMENTACAO",
                "TRANSPORTE",
                "SAUDE",
                "EDUCACAO",
                "LAZER",
                "COMPRAS",
                "CONTASESERVICOS",
                "IMPOSTOSETAXAS",
                "INVESTIMENTOS",
                "OUTROS",
                "SALARIO",
                "FREELANCE",
                "VENDAS",
                "RENDIMENTOS",
                "REEMBOLSOS",
            ],
            "description": "Categoria principal",
        },
        "subgrupo": {
            "type": "string",
            "description": "Subcategoria opcional (string vazia se não houver)",
        },
        "descricao": {
            "type": "string",
            "description": "Descrição normalizada do lançamento",
        },
        "valor_centavos": {
            "type": "integer",
            "description": "Valor monetário em centavos (inteiro)",
        },
        "moeda": {
            "type": "string",
            "description": "Código da moeda ISO 4217 (BRL por padrão)",
        },
        "data_lancamento": {
            "type": "string",
            "description": "Data no formato YYYY-MM-DD",
        },
        "confianca": {
            "type": "number",
            "description": "Nível de confiança de 0.0 a 1.0",
        },
        "precisa_confirmacao": {
            "type": "boolean",
            "description": "true se houver ambiguidade",
        },
        "motivo_confirmacao": {
            "type": "string",
            "description": "Motivo da confirmação (string vazia se não houver)",
        },
        "multiplos_lancamentos": {
            "type": "boolean",
            "description": "true se a mensagem contiver múltiplas operações",
        },
    },
    "required": [
        "tipo",
        "grupo",
        "descricao",
        "valor_centavos",
        "moeda",
        "data_lancamento",
        "confianca",
        "precisa_confirmacao",
    ],
}
