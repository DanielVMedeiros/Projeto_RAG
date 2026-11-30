from typing import Annotated

from fastapi import APIRouter, Path

from diarios_api.dependencias import CACHE_PRIVADO, ProntosDep
from diarios_api.erros import NaoEncontradoError, respostas
from diarios_core.busca.catalogo import obter_ato as ler_ato
from diarios_core.contrato import AtoDetalhe

router = APIRouter(prefix="/atos", tags=["atos"], dependencies=[CACHE_PRIVADO])


@router.get(
    "/{ato_id}",
    summary="Detalhar ato",
    description="Texto completo, campos extraídos e metadados da edição de um ato.",
    responses=respostas(404, 503),
)
def obter_ato(
    recursos: ProntosDep,
    ato_id: Annotated[str, Path(max_length=200, description="Identificador do ato.")],
) -> AtoDetalhe:
    ato = ler_ato(recursos.conexao(), ato_id)
    if ato is None:
        raise NaoEncontradoError("Ato não encontrado.")
    return ato
