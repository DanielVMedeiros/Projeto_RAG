from typing import Annotated

from fastapi import APIRouter, Path

from diarios_api.erros import IndiceIndisponivelError, respostas
from diarios_core.contrato import AtoDetalhe

router = APIRouter(prefix="/atos", tags=["atos"])


@router.get(
    "/{ato_id}",
    summary="Detalhar ato",
    description="Texto completo, campos extraídos e metadados da edição de um ato.",
    responses=respostas(404, 503),
)
def obter_ato(ato_id: Annotated[str, Path(description="Identificador do ato.")]) -> AtoDetalhe:
    raise IndiceIndisponivelError
