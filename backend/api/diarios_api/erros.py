"""Erros da API no formato `ErroAPI`."""

from typing import Any

from fastapi import status

from diarios_core.contrato import ErroAPI


class IndiceIndisponivelError(Exception):
    """O índice ainda não foi carregado (ou a rota ainda não foi implementada)."""


def respostas(*codigos: int) -> dict[int | str, dict[str, Any]]:
    """Documenta, no OpenAPI, as respostas de erro com corpo `ErroAPI`."""
    descricoes = {
        status.HTTP_404_NOT_FOUND: "Recurso não encontrado.",
        status.HTTP_422_UNPROCESSABLE_CONTENT: "Parâmetros inválidos.",
        status.HTTP_429_TOO_MANY_REQUESTS: "Limite de taxa atingido.",
        status.HTTP_503_SERVICE_UNAVAILABLE: "Índice indisponível ou carregando.",
    }
    return {c: {"model": ErroAPI, "description": descricoes[c]} for c in codigos}
