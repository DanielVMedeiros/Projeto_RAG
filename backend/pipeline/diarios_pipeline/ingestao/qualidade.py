"""Métrica `qualidade_texto` por edição (R05.7).

qualidade = (fração de tokens alfabéticos que estão no vocabulário)
            * (1 - penalidade * fração de símbolos estranhos), limitada a [0, 1].

O vocabulário vem de páginas de PDF nativo do próprio corpus. Uma palavra só entra
se aparecer em pelo menos `min_edicoes` edições diferentes, para que um erro de
digitação isolado não vire vocabulário. Tudo aqui é função pura.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable

LIMIAR_PADRAO = 0.6  # meta da spec; abaixo disso a edição fica fora do índice por padrão
PENALIDADE_PADRAO = 2.0

_TOKEN = re.compile(r"[^\W\d_]{2,}", re.UNICODE)  # só letras, 2 ou mais
# Aspas curvas e travessões (os escapes no fim) são tipografia, não lixo de OCR.
_PONTUACAO_COMUM = set(".,;:!?()[]{}\"'«»-/\\%$ºª°§&@*+=#|<>\u2018\u2019\u201c\u201d\u2013\u2014")


def tokens(texto: str) -> list[str]:
    """Tokens alfabéticos normalizados (NFC, minúsculas)."""
    return _TOKEN.findall(unicodedata.normalize("NFC", texto).lower())


def construir_vocabulario(textos_por_edicao: Iterable[str], min_edicoes: int = 2) -> frozenset[str]:
    """Vocabulário das palavras que aparecem em ao menos `min_edicoes` edições."""
    frequencia: Counter[str] = Counter()
    n_edicoes = 0
    for texto in textos_por_edicao:
        n_edicoes += 1
        frequencia.update(set(tokens(texto)))
    minimo = max(1, min(min_edicoes, n_edicoes))
    return frozenset(p for p, n in frequencia.items() if n >= minimo)


def fracao_estranhos(texto: str) -> float:
    """Fração dos caracteres visíveis que não são letra, dígito nem pontuação comum."""
    visiveis = [c for c in texto if not c.isspace()]
    if not visiveis:
        return 0.0
    estranhos = sum(1 for c in visiveis if not c.isalnum() and c not in _PONTUACAO_COMUM)
    return estranhos / len(visiveis)


def qualidade_texto(
    texto: str, vocabulario: frozenset[str], penalidade: float = PENALIDADE_PADRAO
) -> float:
    """Nota de 0 a 1 para o texto de uma edição."""
    alfabeticos = tokens(texto)
    if not alfabeticos or not vocabulario:
        return 0.0
    no_vocabulario = sum(1 for t in alfabeticos if t in vocabulario) / len(alfabeticos)
    nota = no_vocabulario * (1.0 - penalidade * fracao_estranhos(texto))
    return round(min(1.0, max(0.0, nota)), 4)
