"""Cliente do Querido Diário (R05.2). Ainda não implementado.

O R05.2 exige confirmar os nomes de campos na documentação vigente da API antes de
codar. A documentação (`openapi.json`) não pôde ser lida do ambiente em que o
restante da ingestão foi escrito. Até lá, este cliente falha com mensagem clara em
vez de adivinhar o formato da resposta.
"""

from collections.abc import Iterator, Sequence
from datetime import date
from pathlib import Path

from diarios_pipeline.ingestao.fonte import EdicaoFonte


class QueridoDiario:
    """Fonte `querido_diario`."""

    def __init__(self) -> None:
        raise NotImplementedError(
            "cliente do Querido Diário pendente: confirme o esquema de "
            "https://api.queridodiario.ok.org.br/openapi.json (R05.2)"
        )

    def listar(
        self, territorios: Sequence[str], desde: date, ate: date | None = None
    ) -> Iterator[EdicaoFonte]:
        raise NotImplementedError

    def baixar(self, edicao: EdicaoFonte, destino: Path) -> Path:
        raise NotImplementedError
