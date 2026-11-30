"""Dependências das rotas: recursos carregados, rate limit e `Cache-Control` (spec 02)."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request, Response

from diarios_api.erros import IndiceIndisponivelError, TaxaExcedidaError
from diarios_api.estado import Recursos
from diarios_api.taxa import LimitadorTaxa


def obter_recursos(request: Request) -> Recursos:
    recursos: Recursos = request.app.state.recursos
    return recursos


def recursos_prontos(request: Request) -> Recursos:
    recursos = obter_recursos(request)
    if recursos.estado == "iniciando":
        raise IndiceIndisponivelError("A API está carregando o índice. Tente de novo em instantes.")
    if recursos.estado != "pronto":
        raise IndiceIndisponivelError()
    return recursos


RecursosDep = Annotated[Recursos, Depends(obter_recursos)]
ProntosDep = Annotated[Recursos, Depends(recursos_prontos)]


def ip_do_cliente(request: Request) -> str | None:
    """IP da conexão. Atrás de proxy, o uvicorn com `--proxy-headers` já o corrige (spec 09)."""
    return request.client.host if request.client else None


def limitar_busca(request: Request) -> None:
    """R02.5: N buscas por minuto por IP."""
    limitador: LimitadorTaxa = request.app.state.limitador
    espera = limitador.registrar(ip_do_cliente(request) or "desconhecido")
    if espera is not None:
        raise TaxaExcedidaError(espera)


def cache_control(valor: str) -> Callable[[Response], None]:
    """R02.9: o cabeçalho vai só nas respostas de sucesso (erros montam a própria resposta)."""

    def _definir(response: Response) -> None:
        response.headers["Cache-Control"] = valor

    return _definir


CACHE_PUBLICO = Depends(cache_control("public, max-age=300"))
CACHE_PRIVADO = Depends(cache_control("private, max-age=60"))
