"""Snippet gerado em Python a partir do texto original (spec 03, R03.11).

O FTS5 sem conteúdo não tem `snippet()`, e o dele mostraria radicais. Aqui a janela de
~240 caracteres fica centrada na região com mais tokens da consulta, comparados depois
da normalização, e os trechos que casam saem marcados como destaque.
"""

import re

from diarios_core.contrato import TrechoSnippet
from diarios_core.texto import tokens_busca

TAMANHO_JANELA = 240
_PALAVRA = re.compile(r"\w+")


def _palavras_que_casam(texto: str, alvo: frozenset[str]) -> list[tuple[int, int]]:
    """Intervalos (inicio, fim) das palavras do texto cujo token normalizado está no alvo."""
    intervalos: list[tuple[int, int]] = []
    for m in _PALAVRA.finditer(texto):
        tokens = tokens_busca(m.group(0))
        if tokens and tokens[0] in alvo:
            intervalos.append((m.start(), m.end()))
    return intervalos


def _melhor_janela(texto: str, casamentos: list[tuple[int, int]]) -> tuple[int, int]:
    if len(texto) <= TAMANHO_JANELA:
        return 0, len(texto)
    if not casamentos:
        return 0, TAMANHO_JANELA
    # Janela com mais casamentos; empate: a que começa antes (determinismo, R03.14).
    melhor_inicio, melhor_n = casamentos[0][0], 0
    for inicio, _ in casamentos:
        n = sum(1 for a, b in casamentos if a >= inicio and b <= inicio + TAMANHO_JANELA)
        if n > melhor_n:
            melhor_inicio, melhor_n = inicio, n
    dentro = [
        (a, b) for a, b in casamentos if melhor_inicio <= a and b <= melhor_inicio + TAMANHO_JANELA
    ]
    centro = (dentro[0][0] + dentro[-1][1]) // 2
    inicio = max(0, min(centro - TAMANHO_JANELA // 2, len(texto) - TAMANHO_JANELA))
    return inicio, inicio + TAMANHO_JANELA


def _ajustar_a_palavras(texto: str, inicio: int, fim: int) -> tuple[int, int]:
    """Não corta palavra no meio nas pontas da janela."""
    while 0 < inicio < len(texto) and texto[inicio - 1].isalnum() and texto[inicio].isalnum():
        inicio += 1
    while 0 < fim < len(texto) and texto[fim - 1].isalnum() and texto[fim].isalnum():
        fim -= 1
    return inicio, max(fim, inicio)


def gerar_snippet(texto: str, consulta: str) -> list[TrechoSnippet]:
    """Trechos do snippet, com os termos da consulta marcados (R03.11)."""
    alvo = frozenset(tokens_busca(consulta))
    casamentos = _palavras_que_casam(texto, alvo)
    inicio, fim = _ajustar_a_palavras(texto, *_melhor_janela(texto, casamentos))
    trechos: list[TrechoSnippet] = []
    if inicio > 0:
        trechos.append(TrechoSnippet(texto="…", destaque=False))
    cursor = inicio
    for a, b in casamentos:
        if a < inicio or b > fim:
            continue
        if a > cursor:
            trechos.append(TrechoSnippet(texto=texto[cursor:a], destaque=False))
        trechos.append(TrechoSnippet(texto=texto[a:b], destaque=True))
        cursor = b
    if cursor < fim:
        trechos.append(TrechoSnippet(texto=texto[cursor:fim], destaque=False))
    if fim < len(texto):
        trechos.append(TrechoSnippet(texto="…", destaque=False))
    # Espaços e quebras de linha do PDF viram um espaço só no que o usuário vê.
    limpos = [
        TrechoSnippet(texto=re.sub(r"\s+", " ", t.texto), destaque=t.destaque) for t in trechos
    ]
    return [t for t in limpos if t.texto]
