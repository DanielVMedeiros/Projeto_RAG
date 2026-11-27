"""Estratégia `janela_fixa`, só para a ablação (spec 04, R04.9).

Janelas de 400 tokens com 50 de sobreposição sobre o texto concatenado da edição (os atos
em ordem, separados por linha em branco), ignorando as fronteiras dos atos. Cada janela é
atribuída ao ato com que mais compartilha caracteres, para que a avaliação no nível do ato
(spec 07) compare as duas estratégias de forma justa.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from diarios_pipeline.segmentacao.chunking import janelas_de_tokens
from diarios_pipeline.segmentacao.segmentador import AtoSegmentado

SEPARADOR = "\n\n"


@dataclass(frozen=True, slots=True)
class JanelaFixa:
    ordem: int
    inicio: int  # deslocamentos no texto concatenado da edição
    fim: int
    ato_id: str  # ato com maior sobreposição de caracteres


def texto_da_edicao(atos: Sequence[AtoSegmentado]) -> tuple[str, list[tuple[int, int, str]]]:
    """Texto concatenado e o intervalo de cada ato dentro dele."""
    partes: list[str] = []
    intervalos: list[tuple[int, int, str]] = []
    posicao = 0
    for k, ato in enumerate(atos):
        if k:
            partes.append(SEPARADOR)
            posicao += len(SEPARADOR)
        partes.append(ato.texto)
        intervalos.append((posicao, posicao + len(ato.texto), ato.id))
        posicao += len(ato.texto)
    return "".join(partes), intervalos


def ato_de_maior_sobreposicao(
    inicio: int, fim: int, intervalos: Sequence[tuple[int, int, str]]
) -> str:
    """Id do ato que mais compartilha caracteres com [inicio, fim). Empate: o primeiro."""
    melhor_id, melhor = intervalos[0][2], -1
    for a, b, ato_id in intervalos:
        comum = min(fim, b) - max(inicio, a)
        if comum > melhor:
            melhor_id, melhor = ato_id, comum
    return melhor_id


def janelas_fixas(atos: Sequence[AtoSegmentado]) -> list[JanelaFixa]:
    if not atos:
        return []
    texto, intervalos = texto_da_edicao(atos)
    return [
        JanelaFixa(k, a, b, ato_de_maior_sobreposicao(a, b, intervalos))
        for k, (a, b) in enumerate(janelas_de_tokens(texto, 0, len(texto)))
    ]
