from fastapi import APIRouter

from diarios_api.erros import IndiceIndisponivelError, respostas
from diarios_core.contrato import Saude

router = APIRouter(tags=["saude"])


@router.get(
    "/health",
    summary="Saúde da API",
    description="Estado do índice e dos modelos. Responde 503 enquanto a API inicia.",
    responses=respostas(503),
)
def saude() -> Saude:
    raise IndiceIndisponivelError
