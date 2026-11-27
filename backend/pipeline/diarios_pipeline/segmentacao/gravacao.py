"""Leitura das páginas e gravação dos atos no warehouse (spec 04, R04.11)."""

import sqlite3
from collections.abc import Sequence
from datetime import date

from diarios_pipeline.segmentacao.segmentador import VERSAO_SEGMENTACAO, AtoSegmentado


def edicoes_a_segmentar(
    conexao: sqlite3.Connection,
    *,
    municipio_id: str | None = None,
    desde: date | None = None,
    reprocessar: bool = False,
) -> list[str]:
    """Edições sem atos ou com atos de outra `versao_segmentacao` (R04.11). Quando o PDF
    muda, a ingestão marca os atos como 'invalidada' (R05.4), e eles caem aqui também."""
    filtros = ["1 = 1"]
    params: list[str] = []
    if municipio_id is not None:
        filtros.append("e.municipio_id = ?")
        params.append(municipio_id)
    if desde is not None:
        filtros.append("e.data >= ?")
        params.append(desde.isoformat())
    if not reprocessar:
        filtros.append(
            """(NOT EXISTS (SELECT 1 FROM atos a WHERE a.edicao_id = e.id)
                OR EXISTS (SELECT 1 FROM atos a WHERE a.edicao_id = e.id
                           AND a.versao_segmentacao <> ?))"""
        )
        params.append(VERSAO_SEGMENTACAO)
    sql = f"SELECT e.id FROM edicoes e WHERE {' AND '.join(filtros)} ORDER BY e.data, e.id"
    return [linha[0] for linha in conexao.execute(sql, params)]


def paginas_da_edicao(conexao: sqlite3.Connection, edicao_id: str) -> tuple[int, list[str]]:
    """(número da primeira página, textos das páginas em ordem)."""
    linhas = conexao.execute(
        "SELECT numero, texto FROM paginas WHERE edicao_id = ? ORDER BY numero", (edicao_id,)
    ).fetchall()
    if not linhas:
        return 1, []
    return int(linhas[0][0]), [str(texto) for _, texto in linhas]


def gravar_atos(conexao: sqlite3.Connection, edicao_id: str, atos: Sequence[AtoSegmentado]) -> None:
    """Substitui os atos da edição. Um ato com o mesmo id (mesmo texto) mantém a extração
    já feita (spec 06), então resegmentar não obriga a pagar a extração de novo."""
    with conexao:
        extracoes = {
            linha[0]: linha[1:]
            for linha in conexao.execute(
                "SELECT id, campos_json, extracao_status, versao_extracao FROM atos "
                "WHERE edicao_id = ?",
                (edicao_id,),
            )
        }
        conexao.execute("DELETE FROM atos WHERE edicao_id = ?", (edicao_id,))
        conexao.executemany(
            """
            INSERT INTO atos (id, edicao_id, ordem, tipo, titulo, texto, pagina_inicio,
                pagina_fim, metodo_segmentacao, versao_segmentacao, campos_json,
                extracao_status, versao_extracao)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    a.id,
                    edicao_id,
                    a.ordem,
                    a.tipo,
                    a.titulo,
                    a.texto,
                    a.pagina_inicio,
                    a.pagina_fim,
                    a.metodo_segmentacao,
                    VERSAO_SEGMENTACAO,
                    *extracoes.get(a.id, (None, "pendente", None)),
                )
                for a in atos
            ],
        )
