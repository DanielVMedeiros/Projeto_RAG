"""R05.5 (ordem de leitura por colunas) e R05.6 (detecção de edição escaneada)."""

from pathlib import Path

import pymupdf
import pytest

from diarios_pipeline.ingestao.ocr import metodo_apos_ocr
from diarios_pipeline.ingestao.texto_pdf import (
    Bloco,
    caracteres_uteis,
    extrair_paginas,
    ordenar_blocos,
    precisa_ocr,
)

LARGURA = 600.0


def _b(x0: float, y0: float, x1: float, texto: str) -> Bloco:
    return Bloco(x0, y0, x1, y0 + 20, texto)


def test_r05_5_duas_colunas_lidas_coluna_por_coluna() -> None:
    blocos = [
        _b(320, 100, 560, "B1"),
        _b(40, 100, 280, "A1"),
        _b(40, 200, 280, "A2"),
        _b(320, 200, 560, "B2"),
    ]
    assert [b.texto for b in ordenar_blocos(blocos, LARGURA)] == ["A1", "A2", "B1", "B2"]


def test_r05_5_faixa_larga_separa_trechos_de_colunas() -> None:
    blocos = [
        _b(40, 20, 560, "CABECALHO"),
        _b(40, 100, 280, "A1"),
        _b(320, 100, 560, "B1"),
        _b(40, 300, 560, "SECAO"),
        _b(320, 400, 560, "D1"),
        _b(40, 400, 280, "C1"),
        _b(40, 450, 280, "C2"),
    ]
    ordem = [b.texto for b in ordenar_blocos(blocos, LARGURA)]
    assert ordem == ["CABECALHO", "A1", "B1", "SECAO", "C1", "C2", "D1"]


def test_r05_5_recuo_pequeno_fica_na_mesma_coluna() -> None:
    # Parágrafo com recuo de 30 pt (5% da largura) não vira coluna nova.
    blocos = [_b(40, 100, 280, "P1"), _b(70, 150, 280, "P2"), _b(320, 100, 560, "B1")]
    assert [b.texto for b in ordenar_blocos(blocos, LARGURA)] == ["P1", "P2", "B1"]


def test_r05_5_tres_colunas() -> None:
    blocos = [
        _b(420, 100, 580, "C1"),
        _b(220, 100, 380, "B1"),
        _b(20, 100, 180, "A1"),
        _b(20, 150, 180, "A2"),
    ]
    assert [b.texto for b in ordenar_blocos(blocos, LARGURA)] == ["A1", "A2", "B1", "C1"]


def _pdf_duas_colunas(caminho: Path) -> None:
    documento = pymupdf.open()
    pagina = documento.new_page(width=LARGURA, height=800)
    pagina.insert_textbox(pymupdf.Rect(40, 30, 560, 70), "DIARIO OFICIAL DO MUNICIPIO", fontsize=14)
    pagina.insert_textbox(
        pymupdf.Rect(40, 100, 280, 400), "Coluna esquerda primeiro paragrafo.", fontsize=10
    )
    pagina.insert_textbox(
        pymupdf.Rect(320, 100, 560, 400), "Coluna direita segundo paragrafo.", fontsize=10
    )
    documento.new_page(width=LARGURA, height=800)  # página em branco
    documento.save(caminho)
    documento.close()


def test_r05_5_extrai_pdf_de_duas_colunas_na_ordem(tmp_path: Path) -> None:
    caminho = tmp_path / "duas_colunas.pdf"
    _pdf_duas_colunas(caminho)
    paginas = extrair_paginas(caminho)
    assert len(paginas) == 2
    primeira = paginas[0]
    assert primeira.index("DIARIO OFICIAL") < primeira.index("Coluna esquerda")
    assert primeira.index("Coluna esquerda") < primeira.index("Coluna direita")
    assert paginas[1] == ""


def test_r05_6_caracteres_uteis_ignoram_espaco_e_pontuacao() -> None:
    assert caracteres_uteis("a b, c. 1 -- ___ ...") == 4


@pytest.mark.parametrize(
    ("tamanhos", "esperado"),
    [
        ([500, 500, 500], False),
        ([0, 0, 500], True),  # 2 de 3 vazias
        ([0, 500], False),  # exatamente metade não basta
        ([99, 99, 500], True),
        ([], False),
    ],
)
def test_r05_6_precisa_ocr_com_mais_da_metade_vazia(tamanhos: list[int], esperado: bool) -> None:
    assert precisa_ocr(["x" * n for n in tamanhos]) is esperado


def test_r05_6_metodo_misto_quando_havia_texto_nativo() -> None:
    assert metodo_apos_ocr(["", "x" * 150]) == "misto"
    assert metodo_apos_ocr(["", "x" * 10]) == "ocr"
