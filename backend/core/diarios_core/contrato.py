"""Contrato da API: fonte única dos tipos trocados entre API e front (R00.3).

O OpenAPI (`contract/openapi.json`) e os tipos do front (`frontend/src/api/schema.d.ts`)
são gerados a partir destes modelos. Não duplique estes tipos em outro lugar.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from diarios_core.schemas.atos import CamposExtraidos

__all__ = [
    "AtoDetalhe",
    "AtoResumo",
    "Base",
    "CamposExtraidos",
    "ConfigAvaliada",
    "DebugBusca",
    "EdicaoResumo",
    "ErroAPI",
    "IntervaloMetrica",
    "ModoBusca",
    "Municipio",
    "MunicipioCobertura",
    "RespostaBusca",
    "ResultadoItem",
    "ResumoAvaliacao",
    "Saude",
    "ScoresResultado",
    "TemaAlerta",
    "TipoAto",
    "TrechoSnippet",
]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TipoAto(StrEnum):
    LICITACAO = "licitacao"
    CONTRATO = "contrato"
    PORTARIA = "portaria"
    DECRETO = "decreto"
    OUTRO = "outro"


class ModoBusca(StrEnum):
    HIBRIDO = "hibrido"
    BM25 = "bm25"
    VETORIAL = "vetorial"


class Municipio(Base):
    id: str  # IBGE com 7 dígitos, ou "PT" para a fonte portuguesa
    nome: str
    uf: str | None = None


class TrechoSnippet(Base):
    texto: str
    destaque: bool  # o front renderiza como elemento, nunca como HTML bruto


class ScoresResultado(Base):
    posicao_bm25: int | None  # 1 é a melhor; None se fora do top-N
    posicao_vetorial: int | None
    rrf: float
    rerank: float | None = None


class ResultadoItem(Base):
    ato_id: str
    chunk_id: int
    titulo: str | None
    tipo: TipoAto
    municipio: Municipio
    data: date
    pagina_inicio: int = Field(ge=1)
    url_pdf: str  # termina em #page=N
    snippet: list[TrechoSnippet]
    campos: CamposExtraidos | None
    scores: ScoresResultado


class DebugBusca(Base):
    consulta_normalizada: str
    # normalizacao, embedding, bm25, vetorial, fusao, rerank, hidratacao
    latencia_ms: dict[str, float]
    n_candidatos_bm25: int
    n_candidatos_vetorial: int


class RespostaBusca(Base):
    consulta: str
    modo: ModoBusca
    rerank_aplicado: bool
    resultados: list[ResultadoItem]
    debug: DebugBusca | None = None


class EdicaoResumo(Base):
    id: str
    data: date
    numero_edicao: str | None
    extra: bool
    url_pdf: str
    qualidade_texto: float | None
    metodo_extracao: Literal["nativo", "ocr", "misto"]


class AtoDetalhe(Base):
    ato_id: str
    titulo: str | None
    tipo: TipoAto
    municipio: Municipio
    pagina_inicio: int
    pagina_fim: int
    texto: str
    campos: CamposExtraidos | None
    edicao: EdicaoResumo


class AtoResumo(Base):
    ato_id: str
    titulo: str | None
    tipo: TipoAto
    municipio: Municipio
    data: date
    url_pdf: str


class MunicipioCobertura(Base):
    municipio: Municipio
    n_atos: int
    data_min: date
    data_max: date


class TemaAlerta(Base):
    slug: str
    titulo: str
    descricao: str
    canal_url: str | None
    recentes: list[AtoResumo]


class Saude(Base):
    status: Literal["ok", "iniciando"]
    indice_versao: str
    indice_gerado_em: datetime
    n_atos: int
    modelos: dict[str, str]


class IntervaloMetrica(Base):
    valor: float
    ic95_inf: float
    ic95_sup: float


class ConfigAvaliada(Base):
    nome: str  # ex.: "hibrido_rerank/por_ato/e5-small"
    # recall@1, recall@5, recall@10, recall@20, mrr@10, ndcg@10
    metricas: dict[str, IntervaloMetrica]
    latencia_ms_p50: float | None
    latencia_ms_p95: float | None


class ResumoAvaliacao(Base):
    gerado_em: datetime
    golden_versao: str
    n_perguntas_teste: int
    indice_hash: str
    commit: str
    configs: list[ConfigAvaliada]


class ErroAPI(Base):
    codigo: Literal[
        "consulta_invalida",
        "limite_de_taxa",
        "indice_indisponivel",
        "nao_encontrado",
        "erro_interno",
    ]
    mensagem: str
