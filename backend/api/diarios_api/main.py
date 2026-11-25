"""Aplicação FastAPI. Na spec 00 só declara o contrato; a lógica é da spec 02."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from diarios_api.erros import IndiceIndisponivelError
from diarios_api.rotas import atos, busca, catalogo, saude
from diarios_core.contrato import ErroAPI


def _operation_id(rota: APIRoute) -> str:
    """`operationId` estável: o nome da função da rota (R00.4)."""
    return rota.name


def criar_app() -> FastAPI:
    app = FastAPI(
        title="diarios-rag",
        description="Busca sobre diários oficiais municipais e dados de licitação.",
        version="0.0.0",
        generate_unique_id_function=_operation_id,
        separate_input_output_schemas=False,
    )
    for modulo in (busca, atos, catalogo, saude):
        app.include_router(modulo.router)

    @app.exception_handler(IndiceIndisponivelError)
    async def _indice_indisponivel(_: Request, __: IndiceIndisponivelError) -> JSONResponse:
        erro = ErroAPI(codigo="indice_indisponivel", mensagem="Índice indisponível.")
        return JSONResponse(erro.model_dump(), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)

    return app


app = criar_app()
