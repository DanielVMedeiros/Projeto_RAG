"""Orquestração da ingestão com fonte falsa: R05.4, R05.8, R05.11, R05.12, R05.13."""

import json
import sqlite3
from collections.abc import Iterator, Sequence
from datetime import date
from pathlib import Path

import pytest

from diarios_core import warehouse
from diarios_pipeline.ingestao import executar
from diarios_pipeline.ingestao.fonte import EdicaoFonte
from diarios_pipeline.ingestao.ocr import MetodoExtracao

CPF_VALIDO = "529.982.247-25"


def _edicao(n: int, url: str | None = None) -> EdicaoFonte:
    return EdicaoFonte(
        fonte="fake",
        fonte_id=f"e{n}",
        municipio_id="2704302",
        municipio_nome="Maceió",
        uf="AL",
        data=date(2025, 1, n),
        numero_edicao=str(n),
        extra=False,
        url_pdf=url or f"https://exemplo.invalid/{n}.pdf",
    )


class FonteFake:
    def __init__(self, edicoes: list[EdicaoFonte], conteudo: dict[str, bytes]) -> None:
        self.edicoes = edicoes
        self.conteudo = conteudo  # fonte_id -> bytes do "PDF"
        self.baixadas: list[str] = []
        self.quebradas: set[str] = set()

    def listar(
        self, territorios: Sequence[str], desde: date, ate: date | None = None
    ) -> Iterator[EdicaoFonte]:
        yield from (e for e in self.edicoes if e.municipio_id in territorios and e.data >= desde)

    def baixar(self, edicao: EdicaoFonte, destino: Path) -> Path:
        if edicao.fonte_id in self.quebradas:
            raise ConnectionError("falha simulada")
        self.baixadas.append(edicao.fonte_id)
        caminho = destino / f"{edicao.fonte_id}.pdf"
        caminho.write_bytes(self.conteudo[edicao.fonte_id])
        return caminho


def _extrator(caminho: Path) -> tuple[list[str], MetodoExtracao]:
    """Finge extrair: o "PDF" é texto com páginas separadas por \\f."""
    return caminho.read_text(encoding="utf-8").split("\f"), "nativo"


TEXTO = f"Portaria nomeia servidora CPF {CPF_VALIDO} para o cargo.\fSegunda página do diário."


@pytest.fixture
def conexao(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    c = warehouse.criar(tmp_path / "w.sqlite")
    yield c
    c.close()


def _ingerir(
    fonte: FonteFake, conexao: sqlite3.Connection, tmp_path: Path, **kw: object
) -> executar.Relatorio:
    return executar.ingerir(
        fonte,
        conexao,
        "2704302",
        date(2025, 1, 1),
        pasta_pdfs=tmp_path / "pdfs",
        extrator=_extrator,
        **kw,  # type: ignore[arg-type]
    )


def _estado(conexao: sqlite3.Connection) -> list[tuple[object, ...]]:
    edicoes = conexao.execute(
        "SELECT id, pdf_sha256, n_paginas, metodo_extracao, qualidade_texto "
        "FROM edicoes ORDER BY id"
    ).fetchall()
    paginas = conexao.execute(
        "SELECT edicao_id, numero, texto FROM paginas ORDER BY edicao_id, numero"
    ).fetchall()
    return [tuple(r) for r in edicoes] + [tuple(r) for r in paginas]


def test_r05_4_grava_e_segunda_execucao_nao_duplica_nem_baixa(
    conexao: sqlite3.Connection, tmp_path: Path
) -> None:
    fonte = FonteFake([_edicao(1), _edicao(2)], {"e1": TEXTO.encode(), "e2": b"Outro texto."})
    primeiro = _ingerir(fonte, conexao, tmp_path)
    estado = _estado(conexao)
    assert primeiro.processadas == 2
    assert conexao.execute("SELECT count(*) FROM paginas").fetchone()[0] == 3

    fonte.baixadas.clear()
    segundo = _ingerir(fonte, conexao, tmp_path)
    assert segundo.puladas == 2 and segundo.processadas == 0
    assert fonte.baixadas == []  # nada foi baixado de novo
    assert _estado(conexao) == estado


def test_r05_4_reprocessar_com_mesmo_sha_nao_muda_paginas(
    conexao: sqlite3.Connection, tmp_path: Path
) -> None:
    fonte = FonteFake([_edicao(1)], {"e1": TEXTO.encode()})
    _ingerir(fonte, conexao, tmp_path)
    estado = _estado(conexao)
    relatorio = _ingerir(fonte, conexao, tmp_path, reprocessar=True)
    assert relatorio.processadas == 1
    assert _estado(conexao) == estado


def test_r05_4_url_nova_com_mesmo_pdf_so_atualiza_metadados(
    conexao: sqlite3.Connection, tmp_path: Path
) -> None:
    fonte = FonteFake([_edicao(1)], {"e1": TEXTO.encode()})
    _ingerir(fonte, conexao, tmp_path)
    fonte.edicoes = [_edicao(1, url="https://exemplo.invalid/novo.pdf")]
    relatorio = _ingerir(fonte, conexao, tmp_path)
    assert relatorio.sem_mudanca == 1
    url = conexao.execute("SELECT url_pdf FROM edicoes").fetchone()[0]
    assert url == "https://exemplo.invalid/novo.pdf"


def test_r05_4_pdf_mudou_refaz_paginas_e_invalida_atos(
    conexao: sqlite3.Connection, tmp_path: Path
) -> None:
    fonte = FonteFake([_edicao(1)], {"e1": TEXTO.encode()})
    _ingerir(fonte, conexao, tmp_path)
    with conexao:
        conexao.execute(
            "INSERT INTO atos (id, edicao_id, ordem, tipo, texto, pagina_inicio, pagina_fim, "
            "metodo_segmentacao, versao_segmentacao) "
            "VALUES ('a1', 'fake:e1', 1, 'portaria', 't', 1, 1, 'cabecalho', '1')"
        )
    fonte.conteudo["e1"] = b"Texto corrigido pela prefeitura."
    fonte.edicoes = [_edicao(1, url="https://exemplo.invalid/corrigido.pdf")]
    relatorio = _ingerir(fonte, conexao, tmp_path)
    assert relatorio.processadas == 1
    paginas = conexao.execute("SELECT texto FROM paginas").fetchall()
    assert [p[0] for p in paginas] == ["Texto corrigido pela prefeitura."]
    versao = conexao.execute("SELECT versao_segmentacao FROM atos WHERE id = 'a1'").fetchone()[0]
    assert versao == "invalidada"


def test_r05_8_cpf_mascarado_antes_de_gravar(conexao: sqlite3.Connection, tmp_path: Path) -> None:
    fonte = FonteFake([_edicao(1)], {"e1": TEXTO.encode()})
    relatorio = _ingerir(fonte, conexao, tmp_path)
    assert relatorio.cpfs_mascarados == 1
    tudo = " ".join(r[0] for r in conexao.execute("SELECT texto FROM paginas").fetchall())
    assert CPF_VALIDO not in tudo and "52998224725" not in tudo
    assert "[CPF]" in tudo


def test_r05_11_log_json_por_edicao_sem_texto(
    conexao: sqlite3.Connection, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fonte = FonteFake([_edicao(1)], {"e1": TEXTO.encode()})
    _ingerir(fonte, conexao, tmp_path)
    eventos = [json.loads(linha) for linha in capsys.readouterr().err.splitlines()]
    ingerida = next(e for e in eventos if e["evento"] == "edicao_ingerida")
    assert {"edicao_id", "metodo", "n_paginas", "duracao_s"} <= ingerida.keys()
    assert any(e["evento"] == "edicao_qualidade" and "qualidade" in e for e in eventos)
    bruto = json.dumps(eventos, ensure_ascii=False)
    assert "Portaria" not in bruto and CPF_VALIDO not in bruto


def test_r05_12_falha_isolada_nao_aborta(conexao: sqlite3.Connection, tmp_path: Path) -> None:
    edicoes = [_edicao(n) for n in range(1, 6)]
    fonte = FonteFake(edicoes, {f"e{n}": b"texto" for n in range(1, 6)})
    fonte.quebradas = {"e3"}
    relatorio = _ingerir(fonte, conexao, tmp_path)
    assert relatorio.processadas == 4 and relatorio.falhas == 1
    assert not relatorio.falhou_demais  # 1 de 5 = 20%, não passa do limite


def test_r05_12_mais_de_20_por_cento_de_falhas(conexao: sqlite3.Connection, tmp_path: Path) -> None:
    edicoes = [_edicao(n) for n in range(1, 5)]
    fonte = FonteFake(edicoes, {f"e{n}": b"texto" for n in range(1, 5)})
    fonte.quebradas = {"e1"}
    relatorio = _ingerir(fonte, conexao, tmp_path)
    assert relatorio.falhas == 1 and relatorio.falhou_demais  # 1 de 4 = 25%


def test_r05_13_pdfs_ficam_na_pasta_configurada(
    conexao: sqlite3.Connection, tmp_path: Path
) -> None:
    fonte = FonteFake([_edicao(1)], {"e1": TEXTO.encode()})
    _ingerir(fonte, conexao, tmp_path)
    assert (tmp_path / "pdfs" / "e1.pdf").exists()


def test_r05_7_qualidade_gravada_por_edicao(conexao: sqlite3.Connection, tmp_path: Path) -> None:
    fonte = FonteFake([_edicao(1), _edicao(2)], {"e1": TEXTO.encode(), "e2": TEXTO.encode()})
    _ingerir(fonte, conexao, tmp_path)
    notas = [r[0] for r in conexao.execute("SELECT qualidade_texto FROM edicoes").fetchall()]
    assert notas == [1.0, 1.0]


def test_limite_de_edicoes(conexao: sqlite3.Connection, tmp_path: Path) -> None:
    edicoes = [_edicao(n) for n in range(1, 4)]
    fonte = FonteFake(edicoes, {f"e{n}": b"texto" for n in range(1, 4)})
    assert _ingerir(fonte, conexao, tmp_path, limite=2).listadas == 2
