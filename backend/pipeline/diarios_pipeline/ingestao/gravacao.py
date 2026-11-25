"""Gravação idempotente em `edicoes` e `paginas` (R05.4).

Cada edição é gravada numa transação: a linha de `edicoes` (upsert), as páginas
(substituídas por inteiro) e, se o PDF mudou, a marcação dos atos da edição para
resegmentação. Rodar duas vezes com a mesma entrada deixa o mesmo estado.
"""

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass

from diarios_pipeline.ingestao.fonte import EdicaoFonte

# Valor de `atos.versao_segmentacao` que obriga a spec 04 a resegmentar o ato.
SEGMENTACAO_INVALIDADA = "invalidada"


@dataclass(frozen=True, slots=True)
class EstadoEdicao:
    url_pdf: str
    pdf_sha256: str | None
    versao_ingestao: str


@dataclass(frozen=True, slots=True)
class EdicaoExtraida:
    edicao: EdicaoFonte
    pdf_sha256: str
    paginas: Sequence[str]  # já mascaradas
    metodo_extracao: str
    versao_ingestao: str
    ingerida_em: str  # ISO 8601


def estado_edicao(conexao: sqlite3.Connection, edicao_id: str) -> EstadoEdicao | None:
    linha = conexao.execute(
        "SELECT url_pdf, pdf_sha256, versao_ingestao FROM edicoes WHERE id = ?", (edicao_id,)
    ).fetchone()
    if linha is None:
        return None
    return EstadoEdicao(linha["url_pdf"], linha["pdf_sha256"], linha["versao_ingestao"])


def gravar_edicao(conexao: sqlite3.Connection, extraida: EdicaoExtraida) -> None:
    """Grava a edição e as páginas. Se o sha256 mudou, invalida a segmentação dos atos."""
    e = extraida.edicao
    anterior = estado_edicao(conexao, e.id)
    with conexao:
        conexao.execute(
            """
            INSERT INTO edicoes (id, fonte, municipio_id, municipio_nome, uf, data,
                numero_edicao, extra, url_pdf, pdf_sha256, n_paginas, metodo_extracao,
                versao_ingestao, ingerida_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                municipio_nome = excluded.municipio_nome, uf = excluded.uf,
                data = excluded.data, numero_edicao = excluded.numero_edicao,
                extra = excluded.extra, url_pdf = excluded.url_pdf,
                pdf_sha256 = excluded.pdf_sha256, n_paginas = excluded.n_paginas,
                metodo_extracao = excluded.metodo_extracao,
                versao_ingestao = excluded.versao_ingestao,
                ingerida_em = excluded.ingerida_em
            """,
            (
                e.id,
                e.fonte,
                e.municipio_id,
                e.municipio_nome,
                e.uf,
                e.data.isoformat(),
                e.numero_edicao,
                int(e.extra),
                e.url_pdf,
                extraida.pdf_sha256,
                len(extraida.paginas),
                extraida.metodo_extracao,
                extraida.versao_ingestao,
                extraida.ingerida_em,
            ),
        )
        conexao.execute("DELETE FROM paginas WHERE edicao_id = ?", (e.id,))
        conexao.executemany(
            "INSERT INTO paginas (edicao_id, numero, texto) VALUES (?, ?, ?)",
            [(e.id, numero, texto) for numero, texto in enumerate(extraida.paginas, start=1)],
        )
        if anterior is not None and anterior.pdf_sha256 != extraida.pdf_sha256:
            conexao.execute(
                "UPDATE atos SET versao_segmentacao = ? WHERE edicao_id = ?",
                (SEGMENTACAO_INVALIDADA, e.id),
            )


def atualizar_metadados(conexao: sqlite3.Connection, edicao: EdicaoFonte) -> None:
    """PDF igual ao gravado: atualiza só o que a fonte pode ter corrigido (URL, número)."""
    with conexao:
        conexao.execute(
            "UPDATE edicoes SET url_pdf = ?, numero_edicao = ?, extra = ? WHERE id = ?",
            (edicao.url_pdf, edicao.numero_edicao, int(edicao.extra), edicao.id),
        )


def gravar_qualidade(conexao: sqlite3.Connection, notas: dict[str, float]) -> None:
    with conexao:
        conexao.executemany(
            "UPDATE edicoes SET qualidade_texto = ? WHERE id = ?",
            [(nota, edicao_id) for edicao_id, nota in notas.items()],
        )


def textos_nativos_por_edicao(conexao: sqlite3.Connection, limite: int = 500) -> list[str]:
    """Texto completo das edições nativas mais recentes, base do vocabulário (R05.7)."""
    linhas = conexao.execute(
        """
        SELECT group_concat(p.texto, char(10)) AS texto
        FROM edicoes e JOIN paginas p ON p.edicao_id = e.id
        WHERE e.metodo_extracao = 'nativo'
        GROUP BY e.id
        ORDER BY e.data DESC, e.id
        LIMIT ?
        """,
        (limite,),
    ).fetchall()
    return [linha["texto"] for linha in linhas]


def texto_da_edicao(conexao: sqlite3.Connection, edicao_id: str) -> str:
    linhas = conexao.execute(
        "SELECT texto FROM paginas WHERE edicao_id = ? ORDER BY numero", (edicao_id,)
    ).fetchall()
    return "\n".join(linha["texto"] for linha in linhas)
