"""Chunking por ato (spec 04, R04.7 e R04.8).

Um ato de até 400 tokens é um chunk. Um ato maior é dividido, nesta ordem de preferência:
1. em cabeçalhos de seção ("CLÁUSULA", "DO OBJETO", numeração "1." e "1.1");
2. em parágrafos;
3. dentro do parágrafo, em janelas de 400 tokens com 50 de sobreposição (a única
   sobreposição: a divisão caiu no meio do parágrafo).

Cada chunk guarda só `inicio` e `fim` (deslocamentos em caracteres no texto do ato); a
string de contexto é calculada na hora (R04.8).
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise
from typing import Protocol

from diarios_core.busca.contexto import contexto
from diarios_pipeline.segmentacao.normalizacao import normalizar_linha

__all__ = ["Chunk", "ContadorAproximado", "ContadorTokens", "contexto", "dividir_ato"]

MAX_TOKENS = 400
SOBREPOSICAO = 50


class ContadorTokens(Protocol):
    """Conta tokens. A spec 03 liga aqui o tokenizer do modelo de embedding."""

    def contar(self, texto: str) -> int: ...


_TOKEN = re.compile(r"\w+|[^\w\s]")


class ContadorAproximado:
    """Palavras e sinais de pontuação. Fica abaixo da contagem de um tokenizer de
    subpalavras em português, então é usado só até a spec 03 escolher o modelo."""

    def contar(self, texto: str) -> int:
        return len(_TOKEN.findall(texto))


@dataclass(frozen=True, slots=True)
class Chunk:
    ordem: int
    inicio: int
    fim: int

    def texto(self, texto_ato: str) -> str:
        return texto_ato[self.inicio : self.fim]


_SECAO = re.compile(
    r"^(CLAUSULA|CAPITULO|SECAO|ANEXO|ART(IGO)?\.? ?\d|\d{1,2}(\.\d{1,2})*[.)\-]\s)"
)
_SECAO_DO_DA = re.compile(r"^D[OA]S? [A-Z]{3,}")


def _eh_secao(linha: str) -> bool:
    normalizada = normalizar_linha(linha)
    if _SECAO.match(normalizada):
        return True
    # "DO OBJETO", "DAS OBRIGAÇÕES": só em linha toda em maiúsculas, para não pegar frase.
    letras = [c for c in linha if c.isalpha()]
    return bool(_SECAO_DO_DA.match(normalizada)) and all(c.isupper() for c in letras)


def _linhas_com_posicao(texto: str) -> Iterator[tuple[int, str]]:
    posicao = 0
    for linha in texto.split("\n"):
        yield posicao, linha
        posicao += len(linha) + 1


def _cortes(texto: str, inicio: int, fim: int, e_corte: str) -> list[tuple[int, int]]:
    """Divide [inicio, fim) nos pontos de corte: início de seção ("secao") ou linha em
    branco ("paragrafo"). Os pedaços cobrem o intervalo inteiro, sem buracos."""
    pontos = [inicio]
    anterior_em_branco = False
    for pos, linha in _linhas_com_posicao(texto):
        em_branco = not linha.strip()
        if inicio < pos < fim and not em_branco:
            secao = e_corte == "secao" and _eh_secao(linha)
            paragrafo = e_corte == "paragrafo" and anterior_em_branco
            if secao or paragrafo:
                pontos.append(pos)
        anterior_em_branco = em_branco
    pontos.append(fim)
    return [(a, b) for a, b in pairwise(pontos) if a < b]


def janelas_de_tokens(texto: str, inicio: int, fim: int) -> list[tuple[int, int]]:
    """Janelas de MAX_TOKENS tokens com SOBREPOSICAO de sobreposição dentro de [inicio, fim)."""
    tokens = [(m.start() + inicio, m.end() + inicio) for m in _TOKEN.finditer(texto[inicio:fim])]
    if len(tokens) <= MAX_TOKENS:
        return [(inicio, fim)]
    janelas: list[tuple[int, int]] = []
    passo = MAX_TOKENS - SOBREPOSICAO
    for k in range(0, len(tokens), passo):
        ultimo = min(k + MAX_TOKENS, len(tokens)) - 1
        a = inicio if k == 0 else tokens[k][0]
        b = fim if ultimo == len(tokens) - 1 else tokens[ultimo][1]
        janelas.append((a, b))
        if ultimo == len(tokens) - 1:
            break
    return janelas


def _empacotar(
    texto: str, pedacos: list[tuple[int, int]], contador: ContadorTokens
) -> list[tuple[int, int]]:
    """Junta pedaços vizinhos enquanto couberem em MAX_TOKENS."""
    resultado: list[tuple[int, int]] = []
    for a, b in pedacos:
        if resultado:
            ia, _ = resultado[-1]
            if contador.contar(texto[ia:b]) <= MAX_TOKENS:
                resultado[-1] = (ia, b)
                continue
        resultado.append((a, b))
    return resultado


def dividir_ato(texto: str, contador: ContadorTokens | None = None) -> list[Chunk]:
    """Chunks de um ato, com deslocamentos em caracteres no texto do ato (R04.7, R04.8)."""
    contador = contador or ContadorAproximado()
    if not texto:
        return []
    if contador.contar(texto) <= MAX_TOKENS:
        return [Chunk(0, 0, len(texto))]

    # (inicio, fim, é janela). Janelas se sobrepõem e passam direto; o resto junta
    # vizinhos que cabem juntos.
    pedacos: list[tuple[int, int, bool]] = []
    for sa, sb in _cortes(texto, 0, len(texto), "secao"):
        if contador.contar(texto[sa:sb]) <= MAX_TOKENS:
            pedacos.append((sa, sb, False))
            continue
        for pa, pb in _cortes(texto, sa, sb, "paragrafo"):
            if contador.contar(texto[pa:pb]) <= MAX_TOKENS:
                pedacos.append((pa, pb, False))
            else:
                pedacos.extend((ja, jb, True) for ja, jb in janelas_de_tokens(texto, pa, pb))

    finais: list[tuple[int, int]] = []
    grupo: list[tuple[int, int]] = []
    for a, b, janela in pedacos:
        if janela:
            finais.extend(_empacotar(texto, grupo, contador))
            grupo = []
            finais.append((a, b))
        else:
            grupo.append((a, b))
    finais.extend(_empacotar(texto, grupo, contador))
    return [Chunk(k, a, b) for k, (a, b) in enumerate(finais)]
