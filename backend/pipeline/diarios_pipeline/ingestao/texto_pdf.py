"""Extração de texto nativo por página, com ordem de leitura por colunas (R05.5, R05.6).

A ordenação é uma função pura sobre os blocos (`ordenar_blocos`), testável sem PDF.
Diários costumam alternar faixas de largura total (cabeçalho, título de seção) com
trechos em duas ou três colunas. Por isso a página é cortada em faixas nos blocos
largos, e dentro de cada faixa os blocos são agrupados em colunas por `x0`.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pymupdf

MIN_CARACTERES_UTEIS = 100  # R05.6: abaixo disso a página conta como sem texto
_UTEIS = re.compile(r"[^\W_]", re.UNICODE)


@dataclass(frozen=True, slots=True)
class Bloco:
    x0: float
    y0: float
    x1: float
    y1: float
    texto: str


def caracteres_uteis(texto: str) -> int:
    """Letras e dígitos do texto (o que sobra tirando espaço, pontuação e lixo)."""
    return len(_UTEIS.findall(texto))


def _colunas(blocos: list[Bloco], limiar: float) -> list[Bloco]:
    """Agrupa por `x0` (início de coluna) e lê cada coluna de cima para baixo."""
    colunas: list[list[Bloco]] = []
    for bloco in sorted(blocos, key=lambda b: (b.x0, b.y0)):
        if colunas and bloco.x0 - colunas[-1][0].x0 <= limiar:
            colunas[-1].append(bloco)
        else:
            colunas.append([bloco])
    return [b for coluna in colunas for b in sorted(coluna, key=lambda b: (b.y0, b.x0))]


def ordenar_blocos(
    blocos: Sequence[Bloco],
    largura_pagina: float,
    *,
    limiar_coluna: float = 0.15,
    fracao_bloco_largo: float = 0.6,
) -> list[Bloco]:
    """Ordena os blocos de uma página na ordem de leitura.

    `limiar_coluna` e `fracao_bloco_largo` são frações da largura da página: blocos
    cujo `x0` difere menos que o limiar ficam na mesma coluna, e um bloco mais largo
    que `fracao_bloco_largo` vira uma faixa que separa os trechos em colunas.
    """
    limiar = limiar_coluna * largura_pagina
    ordenados: list[Bloco] = []
    trecho: list[Bloco] = []
    for bloco in sorted(blocos, key=lambda b: (b.y0, b.x0)):
        if (bloco.x1 - bloco.x0) >= fracao_bloco_largo * largura_pagina:
            ordenados += _colunas(trecho, limiar)
            ordenados.append(bloco)
            trecho = []
        else:
            trecho.append(bloco)
    return ordenados + _colunas(trecho, limiar)


def texto_da_pagina(pagina: pymupdf.Page) -> str:
    """Texto de uma página com os blocos de texto em ordem de leitura."""
    blocos = [
        Bloco(b[0], b[1], b[2], b[3], b[4].strip())
        for b in pagina.get_text("blocks")
        if b[6] == 0 and b[4].strip()  # tipo 0 = texto; 1 = imagem
    ]
    return "\n\n".join(b.texto for b in ordenar_blocos(blocos, pagina.rect.width))


def extrair_paginas(caminho_pdf: Path) -> list[str]:
    """Texto nativo de cada página, na ordem das páginas."""
    with pymupdf.open(caminho_pdf) as documento:
        return [texto_da_pagina(pagina) for pagina in documento]


def precisa_ocr(paginas: Sequence[str]) -> bool:
    """R05.6: mais da metade das páginas com menos de 100 caracteres úteis."""
    if not paginas:
        return False
    vazias = sum(1 for p in paginas if caracteres_uteis(p) < MIN_CARACTERES_UTEIS)
    return vazias * 2 > len(paginas)
