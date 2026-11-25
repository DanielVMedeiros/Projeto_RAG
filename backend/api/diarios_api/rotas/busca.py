from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from diarios_api.erros import IndiceIndisponivelError, respostas
from diarios_core.contrato import ModoBusca, RespostaBusca, TipoAto

router = APIRouter(tags=["busca"])


@router.get(
    "/search",
    summary="Buscar atos",
    description="Busca híbrida (BM25 + vetorial, com rerank opcional) sobre os atos indexados.",
    responses=respostas(422, 429, 503),
)
def buscar(
    q: Annotated[str, Query(min_length=2, max_length=300, description="Texto da consulta.")],
    municipio_id: Annotated[
        list[str] | None, Query(max_length=20, description="Códigos IBGE (repetível).")
    ] = None,
    tipo: Annotated[list[TipoAto] | None, Query(description="Tipos de ato (repetível).")] = None,
    data_inicio: Annotated[date | None, Query(description="Data mínima (ISO 8601).")] = None,
    data_fim: Annotated[date | None, Query(description="Data máxima (ISO 8601).")] = None,
    limite: Annotated[int, Query(ge=1, le=20, description="Número de resultados.")] = 10,
    modo: Annotated[ModoBusca, Query(description="Estratégia de busca.")] = ModoBusca.HIBRIDO,
    rerank: Annotated[bool, Query(description="Aplicar rerank, se habilitado.")] = False,
    debug: Annotated[bool, Query(description="Incluir latências e candidatos.")] = False,
) -> RespostaBusca:
    raise IndiceIndisponivelError
