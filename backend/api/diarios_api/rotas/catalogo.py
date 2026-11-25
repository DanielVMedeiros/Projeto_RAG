from fastapi import APIRouter

from diarios_api.erros import IndiceIndisponivelError, respostas
from diarios_core.contrato import MunicipioCobertura, ResumoAvaliacao, TemaAlerta

router = APIRouter(tags=["catalogo"])


@router.get(
    "/municipios",
    summary="Listar municípios",
    description="Municípios cobertos, com número de atos e intervalo de datas.",
    responses=respostas(503),
)
def listar_municipios() -> list[MunicipioCobertura]:
    raise IndiceIndisponivelError


@router.get(
    "/alertas/temas",
    summary="Listar temas de alerta",
    description="Temas monitorados e os últimos atos que casaram com cada um.",
    responses=respostas(503),
)
def listar_temas_alerta() -> list[TemaAlerta]:
    raise IndiceIndisponivelError


@router.get(
    "/eval/summary",
    summary="Resumo da avaliação",
    description="Métricas da última avaliação, com intervalos de confiança de 95%.",
    responses=respostas(503),
)
def resumo_avaliacao() -> ResumoAvaliacao:
    raise IndiceIndisponivelError
