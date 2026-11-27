"""Orquestração da segmentação: edições pendentes do warehouse viram atos (spec 04)."""

import sqlite3
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from diarios_pipeline.logs import registrar
from diarios_pipeline.segmentacao import gravacao
from diarios_pipeline.segmentacao.segmentador import segmentar


@dataclass
class RelatorioSegmentacao:
    edicoes: int = 0
    atos: int = 0
    falhas: int = 0
    por_tipo: Counter[str] = field(default_factory=Counter)
    fallback: int = 0


def segmentar_pendentes(
    conexao: sqlite3.Connection,
    *,
    municipio_id: str | None = None,
    desde: date | None = None,
    reprocessar: bool = False,
) -> RelatorioSegmentacao:
    """Segmenta as edições pendentes (R04.11). Uma falha isolada não para a execução."""
    relatorio = RelatorioSegmentacao()
    for edicao_id in gravacao.edicoes_a_segmentar(
        conexao, municipio_id=municipio_id, desde=desde, reprocessar=reprocessar
    ):
        inicio = time.perf_counter()
        try:
            primeira, paginas = gravacao.paginas_da_edicao(conexao, edicao_id)
            atos = segmentar(edicao_id, paginas, primeira_pagina=primeira)
            gravacao.gravar_atos(conexao, edicao_id, atos)
        except Exception as erro:  # registra e segue, como na ingestão
            relatorio.falhas += 1
            registrar("segmentacao_falhou", edicao_id=edicao_id, erro=type(erro).__name__)
            continue
        tipos = Counter(a.tipo for a in atos)
        fallback = sum(a.metodo_segmentacao == "fallback" for a in atos)
        relatorio.edicoes += 1
        relatorio.atos += len(atos)
        relatorio.por_tipo.update(tipos)
        relatorio.fallback += fallback
        registrar(
            "edicao_segmentada",
            edicao_id=edicao_id,
            n_atos=len(atos),
            por_tipo=dict(tipos),
            fallback=fallback,
            duracao_s=round(time.perf_counter() - inicio, 3),
        )
    registrar(
        "segmentacao_concluida",
        edicoes=relatorio.edicoes,
        atos=relatorio.atos,
        falhas=relatorio.falhas,
        por_tipo=dict(relatorio.por_tipo),
        fallback=relatorio.fallback,
    )
    return relatorio
