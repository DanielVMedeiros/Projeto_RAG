"""Normalização de linha para casamento de padrões e limpeza de cabeçalho e rodapé (R04.2, R04.4).

A normalização só serve para casar padrões: o texto do ato guarda as linhas originais.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

# Ordinais e símbolos que aparecem em "Nº", "N.º", "1ª" e que o NFD não decompõe.
_ORDINAIS = str.maketrans({"º": "O", "°": "O", "ª": "A"})
_LETRAS_SOLTAS = re.compile(r"\b(?:[A-Z] ){2,}[A-Z]\b")
_ZERO_EM_PALAVRA = re.compile(r"(?<=[A-Z])0|0(?=[A-Z])")
_ESPACOS = re.compile(r"\s+")


def sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFD", texto.translate(_ORDINAIS))
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


def normalizar_linha(linha: str) -> str:
    """Maiúsculas, sem acento, espaços colapsados e ruído de OCR corrigido.

    - letras soltas são juntadas: "P O R T A R I A" vira "PORTARIA";
    - "0" colado em letra vira "O": "P0RTARIA" vira "PORTARIA" (números ficam como estão).
    """
    texto = _ESPACOS.sub(" ", sem_acento(linha).upper()).strip()
    texto = _LETRAS_SOLTAS.sub(lambda m: m.group(0).replace(" ", ""), texto)
    return _ZERO_EM_PALAVRA.sub("O", texto)


def _chave_exata(linha: str) -> str:
    return normalizar_linha(linha)


def _chave_sem_numeros(linha: str) -> str:
    """Números trocados por '#': "Página 3 de 10" e "Página 4 de 10" viram a mesma chave."""
    return re.sub(r"\d+", "#", normalizar_linha(linha))


# Linhas que só se repetem com números diferentes contam como cabeçalho ou rodapé apenas
# nas pontas da página; no meio, "Art. 2º" e "Art. 3º" são conteúdo.
LINHAS_NAS_PONTAS = 3


def _nas_pontas(indice: int, total: int) -> bool:
    return indice < LINHAS_NAS_PONTAS or indice >= total - LINHAS_NAS_PONTAS


def _nao_vazias(pagina: str) -> list[str]:
    return [li for li in pagina.splitlines() if li.strip()]


def linhas_repetidas(
    paginas: Sequence[str], fracao_minima: float = 0.5
) -> tuple[frozenset[str], frozenset[str]]:
    """Chaves das linhas que aparecem em mais de `fracao_minima` das páginas (R04.4):
    (repetidas idênticas, repetidas só com números trocados nas pontas da página).

    Com menos de 3 páginas não há como distinguir cabeçalho de conteúdo: nada é removido.
    """
    if len(paginas) < 3:
        return frozenset(), frozenset()
    exatas: Counter[str] = Counter()
    sem_numeros: Counter[str] = Counter()
    for pagina in paginas:
        linhas = _nao_vazias(pagina)
        exatas.update({_chave_exata(li) for li in linhas})
        sem_numeros.update(
            {_chave_sem_numeros(li) for k, li in enumerate(linhas) if _nas_pontas(k, len(linhas))}
        )
    limite = fracao_minima * len(paginas)
    return (
        frozenset(c for c, n in exatas.items() if n > limite),
        frozenset(c for c, n in sem_numeros.items() if n > limite),
    )


def remover_repetidas(paginas: Sequence[str], fracao_minima: float = 0.5) -> list[list[str]]:
    """Linhas de cada página, sem cabeçalho e rodapé repetidos (R04.4). Linhas em branco
    ficam: elas separam os parágrafos."""
    exatas, sem_numeros = linhas_repetidas(paginas, fracao_minima)
    limpas: list[list[str]] = []
    for pagina in paginas:
        total = len(_nao_vazias(pagina))
        mantidas: list[str] = []
        k = 0  # posição entre as linhas não vazias
        for li in pagina.splitlines():
            if not li.strip():
                mantidas.append(li)
                continue
            repetida = _chave_exata(li) in exatas or (
                _nas_pontas(k, total) and _chave_sem_numeros(li) in sem_numeros
            )
            k += 1
            if not repetida:
                mantidas.append(li)
        limpas.append(mantidas)
    return limpas
