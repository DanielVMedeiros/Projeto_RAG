from fastapi import APIRouter

from diarios_api.dependencias import CACHE_PUBLICO, ProntosDep, RecursosDep
from diarios_api.erros import NaoEncontradoError, respostas
from diarios_core.busca.catalogo import cobertura_municipios
from diarios_core.contrato import MunicipioCobertura, ResumoAvaliacao, TemaAlerta

router = APIRouter(tags=["catalogo"], dependencies=[CACHE_PUBLICO])


@router.get(
    "/municipios",
    summary="Listar municípios",
    description="Municípios cobertos, com número de atos e intervalo de datas.",
    responses=respostas(503),
)
def listar_municipios(recursos: ProntosDep) -> list[MunicipioCobertura]:
    return cobertura_municipios(recursos.conexao())


@router.get(
    "/alertas/temas",
    summary="Listar temas de alerta",
    description="Temas monitorados e os últimos atos que casaram com cada um.",
    responses=respostas(503),
)
def listar_temas_alerta(recursos: ProntosDep) -> list[TemaAlerta]:
    # Os temas vêm de `config/alertas.yml`, que nasce na spec 08. Até lá, nenhum tema.
    return []


@router.get(
    "/eval/summary",
    summary="Resumo da avaliação",
    description="Métricas da última avaliação, com intervalos de confiança de 95%.",
    responses=respostas(404),
)
def resumo_avaliacao(recursos: RecursosDep) -> ResumoAvaliacao:
    if recursos.resumo is None:
        raise NaoEncontradoError("Nenhuma avaliação publicada ainda.")
    return recursos.resumo
