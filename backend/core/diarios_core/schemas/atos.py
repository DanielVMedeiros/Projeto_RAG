"""Campos estruturados extraídos de atos (spec 06, R06.1).

Só a estrutura entra na spec 00, porque o contrato da API depende dela.
Os validadores (CNPJ, janelas de data, faixas de valor) são da spec 06.
"""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Moeda = Literal["BRL", "EUR"]


class CamposLicitacao(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: Literal["licitacao"] = "licitacao"
    moeda: Moeda = "BRL"
    modalidade: (
        Literal[
            "pregao_eletronico",
            "pregao_presencial",
            "concorrencia",
            "tomada_de_precos",
            "convite",
            "dispensa",
            "inexigibilidade",
            "chamamento_publico",
            "outra",
        ]
        | None
    ) = None
    situacao: Literal["aviso", "resultado", "homologacao", "revogacao", "outra"] | None = None
    numero_processo: str | None = None
    objeto: str | None = None
    orgao: str | None = None
    valor_estimado_centavos: int | None = None
    data_abertura: date | None = None


class CamposContrato(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: Literal["contrato"] = "contrato"
    moeda: Moeda = "BRL"
    eh_aditivo: bool = False
    numero_contrato: str | None = None
    contratado_nome: str | None = None
    contratado_cnpj: str | None = None  # 14 dígitos, sem pontuação (validação na spec 06)
    objeto: str | None = None
    valor_centavos: int | None = None
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None


CamposExtraidos = Annotated[CamposLicitacao | CamposContrato, Field(discriminator="tipo")]
