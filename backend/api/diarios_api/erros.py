"""Erros da API, todos no formato `ErroAPI` (R02.13)."""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from diarios_core.busca.fusao import ConsultaInvalidaError
from diarios_core.contrato import ErroAPI


class IndiceIndisponivelError(Exception):
    """O índice ou os modelos ainda não foram carregados (ou a carga falhou)."""

    def __init__(self, mensagem: str = "Índice indisponível.") -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class NaoEncontradoError(Exception):
    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class ParametroInvalidoError(Exception):
    """Validação que não cabe na declaração do parâmetro (ex.: datas invertidas)."""

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class TaxaExcedidaError(Exception):
    def __init__(self, segundos: float) -> None:
        super().__init__(segundos)
        self.segundos = int(segundos)


def respostas(*codigos: int) -> dict[int | str, dict[str, Any]]:
    """Documenta, no OpenAPI, as respostas de erro com corpo `ErroAPI`."""
    descricoes = {
        status.HTTP_404_NOT_FOUND: "Recurso não encontrado.",
        status.HTTP_422_UNPROCESSABLE_CONTENT: "Parâmetros inválidos.",
        status.HTTP_429_TOO_MANY_REQUESTS: "Limite de taxa atingido.",
        status.HTTP_500_INTERNAL_SERVER_ERROR: "Erro interno.",
        status.HTTP_503_SERVICE_UNAVAILABLE: "Índice indisponível ou carregando.",
    }
    return {c: {"model": ErroAPI, "description": descricoes[c]} for c in codigos}


def _json(erro: ErroAPI, codigo_http: int, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(erro.model_dump(), status_code=codigo_http, headers=headers)


def _mensagem_validacao(erro: RequestValidationError) -> str:
    detalhes = erro.errors()
    if not detalhes:
        return "Parâmetros inválidos."
    primeiro = detalhes[0]
    campo = ".".join(str(p) for p in primeiro.get("loc", ()) if p != "query")
    return f"Parâmetro inválido: {campo or 'requisição'} ({primeiro.get('msg', 'inválido')})."


def registrar_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _validacao(_: Request, erro: RequestValidationError) -> JSONResponse:
        return _json(
            ErroAPI(codigo="consulta_invalida", mensagem=_mensagem_validacao(erro)),
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    @app.exception_handler(ConsultaInvalidaError)
    async def _consulta(_: Request, erro: ConsultaInvalidaError) -> JSONResponse:
        return _json(
            ErroAPI(codigo="consulta_invalida", mensagem="A consulta não tem termos pesquisáveis."),
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    @app.exception_handler(ParametroInvalidoError)
    async def _parametro(_: Request, erro: ParametroInvalidoError) -> JSONResponse:
        return _json(
            ErroAPI(codigo="consulta_invalida", mensagem=erro.mensagem),
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    @app.exception_handler(NaoEncontradoError)
    async def _nao_encontrado(_: Request, erro: NaoEncontradoError) -> JSONResponse:
        return _json(
            ErroAPI(codigo="nao_encontrado", mensagem=erro.mensagem), status.HTTP_404_NOT_FOUND
        )

    @app.exception_handler(TaxaExcedidaError)
    async def _taxa(_: Request, erro: TaxaExcedidaError) -> JSONResponse:
        return _json(
            ErroAPI(
                codigo="limite_de_taxa",
                mensagem=f"Muitas buscas seguidas. Tente de novo em {erro.segundos} s.",
            ),
            status.HTTP_429_TOO_MANY_REQUESTS,
            {"Retry-After": str(erro.segundos)},
        )

    @app.exception_handler(IndiceIndisponivelError)
    async def _indice(_: Request, erro: IndiceIndisponivelError) -> JSONResponse:
        return _json(
            ErroAPI(codigo="indice_indisponivel", mensagem=erro.mensagem),
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, erro: StarletteHTTPException) -> JSONResponse:
        if erro.status_code == status.HTTP_404_NOT_FOUND:
            corpo = ErroAPI(codigo="nao_encontrado", mensagem="Rota não encontrada.")
        else:
            corpo = ErroAPI(codigo="consulta_invalida", mensagem=str(erro.detail))
        return _json(corpo, erro.status_code, dict(erro.headers or {}))

    @app.exception_handler(Exception)
    async def _interno(_: Request, __: Exception) -> JSONResponse:
        # Sem stack trace nem mensagem da exceção na resposta; o log registra.
        return _json(
            ErroAPI(codigo="erro_interno", mensagem="Erro interno."),
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
