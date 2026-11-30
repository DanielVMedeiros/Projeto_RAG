"""Aplicação FastAPI (spec 02).

Um processo, um worker (os modelos ocupam memória). O lifespan dispara a carga do índice e
dos modelos numa thread e a API já aceita conexões: até a carga terminar, `/health` e as
rotas de dados respondem 503.
"""

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from diarios_api.config import Configuracao
from diarios_api.dependencias import ip_do_cliente
from diarios_api.erros import registrar_handlers
from diarios_api.estado import Modelos, Recursos, carregar_modelos
from diarios_api.logs import HashIp, configurar_logs
from diarios_api.rotas import atos, busca, catalogo, saude
from diarios_api.taxa import LimitadorTaxa

log = logging.getLogger("diarios_api")


def _operation_id(rota: APIRoute) -> str:
    """`operationId` estável: o nome da função da rota (R00.4)."""
    return rota.name


def criar_app(
    config: Configuracao | None = None,
    *,
    carregar: Callable[[Configuracao], Modelos] = carregar_modelos,
    carga_em_segundo_plano: bool = True,
) -> FastAPI:
    config = config or Configuracao.do_ambiente()
    configurar_logs(config.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        recursos: Recursos = app.state.recursos
        if carga_em_segundo_plano:
            recursos.carregar_em_segundo_plano()
        else:
            recursos.carregar()
        yield

    app = FastAPI(
        title="diarios-rag",
        description="Busca sobre diários oficiais municipais e dados de licitação.",
        version="0.0.0",
        generate_unique_id_function=_operation_id,
        separate_input_output_schemas=False,
        lifespan=lifespan,
    )
    app.state.recursos = Recursos(config, carregar)
    app.state.limitador = LimitadorTaxa(config.rate_limit_search)
    hash_ip = HashIp()

    for modulo in (busca, atos, catalogo, saude):
        app.include_router(modulo.router)
    registrar_handlers(app)

    @app.middleware("http")
    async def _log_requisicao(
        request: Request, seguinte: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """R02.7: uma linha JSON por requisição, sem IP em claro e sem texto completo."""
        request_id = uuid.uuid4().hex[:16]
        inicio = time.perf_counter()
        status_http = 500
        try:
            resposta = await seguinte(request)
            status_http = resposta.status_code
            resposta.headers["X-Request-ID"] = request_id
            return resposta
        finally:
            rota = request.scope.get("route")
            campos: dict[str, object] = {
                "request_id": request_id,
                "metodo": request.method,
                "rota": rota.path if isinstance(rota, APIRoute) else request.url.path,
                "status": status_http,
                "latencia_ms": round((time.perf_counter() - inicio) * 1000, 2),
                "ip_hash": hash_ip(ip_do_cliente(request)),
            }
            for chave, atributo in (
                ("consulta", "consulta_log"),
                ("estagios_ms", "latencia_estagios"),
            ):
                valor = getattr(request.state, atributo, None)
                if valor is not None:
                    campos[chave] = valor
            nivel = logging.ERROR if status_http >= 500 else logging.INFO
            log.log(nivel, "requisicao", extra={"campos": campos})

    # Por último: fica por fora do log, então o preflight também é registrado.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(config.cors_origins),  # R02.6
        allow_methods=["GET"],
        allow_headers=["*"],
        expose_headers=["Retry-After", "X-Request-ID"],
        max_age=600,
    )
    return app


app = criar_app()
