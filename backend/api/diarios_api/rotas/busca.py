from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from diarios_api.dependencias import CACHE_PRIVADO, ProntosDep, limitar_busca
from diarios_api.erros import ParametroInvalidoError, respostas
from diarios_api.logs import consulta_para_log
from diarios_core.busca.buscador import ConsultaBusca
from diarios_core.contrato import ModoBusca, RespostaBusca, TipoAto

router = APIRouter(tags=["busca"])


@router.get(
    "/search",
    summary="Buscar atos",
    description="Busca híbrida (BM25 + vetorial, com rerank opcional) sobre os atos indexados.",
    responses=respostas(422, 429, 503),
    dependencies=[Depends(limitar_busca), CACHE_PRIVADO],
)
def buscar(
    request: Request,
    recursos: ProntosDep,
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
    request.state.consulta_log = consulta_para_log(q)
    if data_inicio and data_fim and data_inicio > data_fim:
        raise ParametroInvalidoError("data_inicio deve ser anterior ou igual a data_fim.")
    consulta = ConsultaBusca(
        q=q,
        municipios=tuple(dict.fromkeys(municipio_id or ())),
        tipos=tuple(dict.fromkeys(tipo or ())),
        data_inicio=data_inicio,
        data_fim=data_fim,
        modo=modo,
        rerank=rerank and recursos.rerank_disponivel,  # R02.8
        limite=limite,
        debug=True,  # as latências por estágio vão sempre para o log (R02.7)
    )
    resposta = recursos.buscador().buscar(consulta)
    if resposta.debug is not None:
        request.state.latencia_estagios = resposta.debug.latencia_ms
    return resposta if debug else resposta.model_copy(update={"debug": None})
