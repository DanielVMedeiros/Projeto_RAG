"""Consulta FTS5, fusão RRF e deduplicação por ato (spec 03, R03.5, R03.8, R03.9)."""

from collections.abc import Sequence
from dataclasses import dataclass

from diarios_core.texto import tokens_busca

K_RRF = 60


class ConsultaInvalidaError(ValueError):
    """A consulta não tem nenhum token depois da normalização (R03.5)."""


def montar_consulta_fts(consulta: str) -> str:
    """Tokens normalizados entre aspas duplas, unidos por OR (R03.5).

    As aspas neutralizam qualquer operador que o usuário digite (`AND`, `NEAR`, `*`, `-`):
    os tokens normalizados só têm letras e dígitos, então não há aspas a escapar.
    """
    vistos: list[str] = []
    for token in tokens_busca(consulta):
        if token not in vistos:
            vistos.append(token)
    if not vistos:
        raise ConsultaInvalidaError("a consulta não tem termos pesquisáveis")
    return " OR ".join(f'"{t}"' for t in vistos)


@dataclass(frozen=True, slots=True)
class Candidato:
    """Um chunk na lista final, com a posição (1 é a melhor) em cada retriever."""

    chunk_id: int
    ato_id: str
    posicao_bm25: int | None
    posicao_vetorial: int | None
    rrf: float


def rrf(
    bm25: Sequence[tuple[int, str]],
    vetorial: Sequence[tuple[int, str]],
    k: int = K_RRF,
) -> list[Candidato]:
    """`score = soma(1 / (k + posicao))` sobre as listas (R03.8). Cada lista vem em ordem,
    como pares (chunk_id, ato_id). Empate: menor `chunk_id` primeiro."""
    posicoes: dict[int, dict[str, int]] = {}
    atos: dict[int, str] = {}
    for nome, lista in (("bm25", bm25), ("vetorial", vetorial)):
        for posicao, (chunk_id, ato_id) in enumerate(lista, start=1):
            posicoes.setdefault(chunk_id, {}).setdefault(nome, posicao)
            atos[chunk_id] = ato_id
    candidatos = [
        Candidato(
            chunk_id=chunk_id,
            ato_id=atos[chunk_id],
            posicao_bm25=p.get("bm25"),
            posicao_vetorial=p.get("vetorial"),
            rrf=sum(1.0 / (k + pos) for pos in p.values()),
        )
        for chunk_id, p in posicoes.items()
    ]
    return sorted(candidatos, key=lambda c: (-c.rrf, c.chunk_id))


def deduplicar_por_ato(candidatos: Sequence[Candidato]) -> list[Candidato]:
    """Um resultado por ato: fica o chunk de melhor posição na lista fundida (R03.9)."""
    vistos: set[str] = set()
    unicos: list[Candidato] = []
    for candidato in candidatos:
        if candidato.ato_id not in vistos:
            vistos.add(candidato.ato_id)
            unicos.append(candidato)
    return unicos
