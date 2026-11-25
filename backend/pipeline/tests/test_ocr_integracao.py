"""R05.6 com OCR de verdade. Precisa de Tesseract (`por`) e Ghostscript no sistema."""

import shutil
from pathlib import Path

import pymupdf
import pytest

from diarios_pipeline.ingestao.executar import extrair_texto

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract não instalado"),
]

FRASE = "PORTARIA Nomeia servidora para o cargo de secretaria municipal de educacao"


def _pdf_escaneado(caminho: Path) -> None:
    """Página com texto vira imagem: o PDF resultante não tem camada de texto."""
    origem = pymupdf.open()
    pagina = origem.new_page(width=600, height=800)
    pagina.insert_textbox(pymupdf.Rect(40, 40, 560, 760), (FRASE + "\n") * 8, fontsize=14)
    imagem = pagina.get_pixmap(dpi=200).tobytes("png")
    origem.close()
    escaneado = pymupdf.open()
    nova = escaneado.new_page(width=600, height=800)
    nova.insert_image(nova.rect, stream=imagem)
    escaneado.save(caminho)
    escaneado.close()


def test_r05_6_edicao_escaneada_passa_por_ocr(tmp_path: Path) -> None:
    caminho = tmp_path / "escaneado.pdf"
    _pdf_escaneado(caminho)
    paginas, metodo = extrair_texto(caminho)
    assert metodo == "ocr"
    assert "PORTARIA" in paginas[0].upper()
    assert not (tmp_path / "escaneado.ocr.pdf").exists()
