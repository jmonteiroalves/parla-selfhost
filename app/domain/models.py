"""Modelos de domínio para lançamentos financeiros."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class StatusLancamento(StrEnum):
    CONFIRMADO = "CONFIRMADO"
    PENDENTE = "PENDENTE"
    CANCELADO = "CANCELADO"


class Lancamento(BaseModel):
    """Lançamento financeiro persistido no Firestore."""

    id: str
    user_id: str
    telegram_update_id: int | None = None
    telegram_message_id: int | None = None
    tipo: str  # DESPESA | RECEITA | APORTE | RESGATE
    grupo: str
    subgrupo: str | None = None
    descricao: str
    valor_centavos: int = Field(..., ge=0)
    moeda: str = "BRL"
    data_lancamento: str  # ISO 8601: "2026-10-15"
    data_hora_criacao: datetime
    origem: str = "TELEGRAM"
    status: StatusLancamento = StatusLancamento.CONFIRMADO
    classificacao_modelo: str | None = None
    versao_schema: int = 1
    mes_referencia: str = ""  # "2026-10" para consultas eficientes

    @field_validator("valor_centavos")
    @classmethod
    def valor_deve_ser_positivo(cls, v: int) -> int:
        if v < 0:
            raise ValueError("valor_centavos não pode ser negativo")
        return v

    @field_validator("data_lancamento")
    @classmethod
    def data_formato_iso(cls, v: str) -> str:
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError as e:
            raise ValueError("data_lancamento deve estar no formato YYYY-MM-DD") from e
        return v

    def __init__(self, **data):
        super().__init__(**data)
        # Garante mes_referencia baseado em data_lancamento
        if not self.mes_referencia and self.data_lancamento:
            object.__setattr__(self, "mes_referencia", self.data_lancamento[:7])

    def to_firestore(self) -> dict:
        """Converte para formato de dicionário do Firestore."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "telegram_update_id": self.telegram_update_id,
            "telegram_message_id": self.telegram_message_id,
            "tipo": self.tipo,
            "grupo": self.grupo,
            "subgrupo": self.subgrupo,
            "descricao": self.descricao,
            "valor_centavos": self.valor_centavos,
            "moeda": self.moeda,
            "data_lancamento": self.data_lancamento,
            "data_hora_criacao": self.data_hora_criacao,
            "origem": self.origem,
            "status": self.status.value,
            "classificacao_modelo": self.classificacao_modelo,
            "versao_schema": self.versao_schema,
            "mes_referencia": self.mes_referencia,
        }

    @classmethod
    def from_firestore(cls, doc_id: str, data: dict) -> "Lancamento":
        """Cria Lancamento a partir de documento do Firestore."""
        data = dict(data)
        data["id"] = doc_id
        # Firestore timestamp -> datetime
        if hasattr(data.get("data_hora_criacao"), "isoformat"):
            data["data_hora_criacao"] = data["data_hora_criacao"]
        if "status" in data:
            data["status"] = StatusLancamento(data["status"])
        return cls(**data)

    def valor_formatado(self) -> str:
        """Retorna valor formatado em BRL."""
        valor = f"R$ {self.valor_centavos / 100:,.2f}"
        return valor.replace(",", "X").replace(".", ",").replace("X", ".")

    def data_formatada(self) -> str:
        """Retorna data no formato brasileiro."""
        dt = datetime.strptime(self.data_lancamento, "%Y-%m-%d")
        return dt.strftime("%d/%m/%Y")
