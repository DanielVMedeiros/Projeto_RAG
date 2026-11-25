"""Interface das fontes de diários (R05.1).

Cada fonte (Querido Diário, Diário da República) implementa `FonteDiarios`. O resto
da ingestão só conhece esta interface, então um adaptador novo não toca no fluxo.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class EdicaoFonte:
    """Uma edição como a fonte a descreve, antes do download."""

    fonte: str  # 'querido_diario' | 'dre'
    fonte_id: str  # identificador estável da edição dentro da fonte
    municipio_id: str
    municipio_nome: str
    uf: str | None
    data: date
    numero_edicao: str | None
    extra: bool
    url_pdf: str
    url_txt: str | None = None  # texto extraído pela fonte, quando houver (R05.9)

    @property
    def id(self) -> str:
        """Chave da edição no warehouse: `{fonte}:{fonte_id}` (R05.4)."""
        return f"{self.fonte}:{self.fonte_id}"


class FonteDiarios(Protocol):
    """Fonte de edições de diários oficiais."""

    def listar(
        self, territorios: Sequence[str], desde: date, ate: date | None = None
    ) -> Iterator[EdicaoFonte]:
        """Lista as edições dos territórios no período, em ordem estável."""
        ...

    def baixar(self, edicao: EdicaoFonte, destino: Path) -> Path:
        """Baixa o PDF da edição para dentro de `destino` e devolve o caminho do arquivo."""
        ...
