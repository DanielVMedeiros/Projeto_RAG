from datetime import datetime

from fastapi import APIRouter, Response, status

from diarios_api.dependencias import RecursosDep
from diarios_api.erros import IndiceIndisponivelError
from diarios_api.estado import Recursos
from diarios_core.contrato import Saude

router = APIRouter(tags=["saude"])


def _saude(recursos: Recursos, meta: dict[str, str]) -> Saude:
    modelos = {
        "embedding": f"{meta.get('modelo_embedding', '?')}@"
        f"{meta.get('versao_modelo_embedding', '?')}"
    }
    if recursos.modelos is not None and recursos.modelos.reranker is not None:
        modelos["rerank"] = recursos.modelos.reranker.nome
    return Saude(
        status="ok" if recursos.estado == "pronto" else "iniciando",
        indice_versao=meta.get("hash_warehouse", "?")[:12],
        indice_gerado_em=datetime.fromisoformat(meta["gerado_em"]),
        n_atos=int(meta.get("n_atos", 0)),
        modelos=modelos,
    )


@router.get(
    "/health",
    summary="Saúde da API",
    description="Estado do índice e dos modelos. Responde 503 enquanto a API inicia.",
    responses={
        503: {
            "model": Saude,
            "description": 'Carregando (`status="iniciando"`). Antes de ler o índice, ou se '
            "a carga falhar, o corpo é um `ErroAPI` com `indice_indisponivel`.",
        }
    },
)
def saude(recursos: RecursosDep, response: Response) -> Saude:
    """R02.3: 503 com `status="iniciando"` até índice e modelos estarem carregados."""
    meta = recursos.meta
    if recursos.estado == "falhou" or (recursos.estado == "pronto" and meta is None):
        raise IndiceIndisponivelError()
    if meta is None:
        raise IndiceIndisponivelError("A API está carregando o índice.")
    if recursos.estado != "pronto":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    response.headers["Cache-Control"] = "no-store"
    return _saude(recursos, meta)
