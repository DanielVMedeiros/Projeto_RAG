"""Spec 04: gravação dos atos, resegmentação (R04.11) e CLI `pipeline segment`."""

import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from diarios_core import warehouse
from diarios_pipeline.cli import app
from diarios_pipeline.ingestao.gravacao import SEGMENTACAO_INVALIDADA
from diarios_pipeline.segmentacao.executar import segmentar_pendentes
from diarios_pipeline.segmentacao.gravacao import edicoes_a_segmentar
from diarios_pipeline.segmentacao.segmentador import VERSAO_SEGMENTACAO

PAGINAS = [
    "PORTARIA Nº 10, DE 3 DE NOVEMBRO DE 2025\nNomeia servidor.\n\nAVISO DE LICITAÇÃO\nPregão.",
    "EXTRATO DO CONTRATO Nº 5/2025\nObjeto: transporte escolar.",
]


def _edicao(conexao: sqlite3.Connection, edicao_id: str, data: str, paginas: list[str]) -> None:
    with conexao:
        conexao.execute(
            "INSERT INTO edicoes (id, fonte, municipio_id, municipio_nome, uf, data, url_pdf, "
            "versao_ingestao, ingerida_em) VALUES (?, 'dionet', '1100114', 'Jaru', 'RO', ?, "
            "'https://x.invalid/1.pdf', '1', '2026-01-01T00:00:00')",
            (edicao_id, data),
        )
        conexao.executemany(
            "INSERT INTO paginas (edicao_id, numero, texto) VALUES (?, ?, ?)",
            [(edicao_id, k, t) for k, t in enumerate(paginas, start=1)],
        )


@pytest.fixture
def conexao(tmp_path: Path) -> sqlite3.Connection:
    c = warehouse.criar(tmp_path / "w.sqlite")
    _edicao(c, "dionet:1100114:1", "2025-11-03", PAGINAS)
    _edicao(c, "dionet:1100114:2", "2025-11-04", ["DECRETO Nº 1/2025\nFeriado."])
    return c


def _atos(conexao: sqlite3.Connection) -> list[tuple[str, str, str]]:
    return conexao.execute(
        "SELECT id, tipo, versao_segmentacao FROM atos ORDER BY edicao_id, ordem"
    ).fetchall()


def test_r04_1_grava_atos_no_warehouse(conexao: sqlite3.Connection) -> None:
    relatorio = segmentar_pendentes(conexao)
    assert (relatorio.edicoes, relatorio.atos, relatorio.falhas) == (2, 4, 0)
    assert [t for _, t, _ in _atos(conexao)] == ["portaria", "licitacao", "contrato", "decreto"]
    assert all(v == VERSAO_SEGMENTACAO for _, _, v in _atos(conexao))
    paginas = conexao.execute(
        "SELECT pagina_inicio, pagina_fim FROM atos WHERE tipo = 'licitacao'"
    ).fetchone()
    assert tuple(paginas) == (1, 1)


def test_r04_11_segunda_execucao_nao_muda_nada(conexao: sqlite3.Connection) -> None:
    segmentar_pendentes(conexao)
    antes = _atos(conexao)
    relatorio = segmentar_pendentes(conexao)
    assert relatorio.edicoes == 0
    assert _atos(conexao) == antes


def test_r04_11_resegmenta_quando_a_versao_muda_ou_o_pdf_muda(conexao: sqlite3.Connection) -> None:
    segmentar_pendentes(conexao)
    with conexao:
        conexao.execute(
            "UPDATE atos SET versao_segmentacao = ? WHERE edicao_id = 'dionet:1100114:1'",
            (SEGMENTACAO_INVALIDADA,),
        )
        conexao.execute(
            "UPDATE atos SET versao_segmentacao = '0' WHERE edicao_id = 'dionet:1100114:2'"
        )
    assert edicoes_a_segmentar(conexao) == ["dionet:1100114:1", "dionet:1100114:2"]
    assert segmentar_pendentes(conexao).edicoes == 2
    assert edicoes_a_segmentar(conexao) == []


def test_r04_11_filtros_e_reprocessar(conexao: sqlite3.Connection) -> None:
    from datetime import date

    assert edicoes_a_segmentar(conexao, desde=date(2025, 11, 4)) == ["dionet:1100114:2"]
    assert edicoes_a_segmentar(conexao, municipio_id="3304557") == []
    segmentar_pendentes(conexao)
    assert edicoes_a_segmentar(conexao) == []
    assert len(edicoes_a_segmentar(conexao, reprocessar=True)) == 2


def test_r04_10_resegmentar_preserva_extracao_do_ato_igual(conexao: sqlite3.Connection) -> None:
    segmentar_pendentes(conexao)
    with conexao:
        conexao.execute(
            "UPDATE atos SET campos_json = '{\"tipo\": \"contrato\"}', extracao_status = 'ok', "
            "versao_extracao = 'v1' WHERE tipo = 'contrato'"
        )
    segmentar_pendentes(conexao, reprocessar=True)
    linha = conexao.execute(
        "SELECT campos_json, extracao_status, versao_extracao FROM atos WHERE tipo = 'contrato'"
    ).fetchone()
    assert tuple(linha) == ('{"tipo": "contrato"}', "ok", "v1")
    pendentes = conexao.execute(
        "SELECT count(*) FROM atos WHERE extracao_status = 'pendente'"
    ).fetchone()[0]
    assert pendentes == 3


def test_r04_11_r04_13_cli_segment(tmp_path: Path) -> None:
    caminho = tmp_path / "w.sqlite"
    c = warehouse.criar(caminho)
    _edicao(c, "dionet:1100114:1", "2025-11-03", PAGINAS)
    c.close()
    runner = CliRunner()
    resultado = runner.invoke(app, ["segment", "--warehouse", str(caminho)])
    assert resultado.exit_code == 0, resultado.output
    assert "1 edições segmentadas, 3 atos" in resultado.output
    de_novo = runner.invoke(app, ["segment", "--warehouse", str(caminho)])
    assert "0 edições segmentadas" in de_novo.output


def test_r04_13_cli_sem_warehouse(tmp_path: Path) -> None:
    resultado = CliRunner().invoke(app, ["segment", "--warehouse", str(tmp_path / "nada.sqlite")])
    assert resultado.exit_code != 0
    assert "warehouse não encontrado" in resultado.output
