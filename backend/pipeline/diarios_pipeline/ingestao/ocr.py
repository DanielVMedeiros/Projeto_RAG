"""OCR de edições escaneadas com ocrmypdf (R05.6).

Precisa de Tesseract (com o idioma `por`) e Ghostscript instalados no sistema. Os
testes que rodam OCR de verdade levam `@pytest.mark.integration`.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from diarios_pipeline.ingestao.texto_pdf import (
    MIN_CARACTERES_UTEIS,
    caracteres_uteis,
    extrair_paginas,
)

MetodoExtracao = Literal["nativo", "ocr", "misto"]


def rodar_ocr(entrada: Path, saida: Path) -> None:
    """Gera em `saida` uma cópia do PDF com camada de texto nas páginas sem texto."""
    import ocrmypdf  # importação tardia: só a etapa de OCR precisa dele

    ocrmypdf.ocr(
        entrada,
        saida,
        language="por",
        skip_text=True,  # páginas que já têm texto nativo ficam como estão
        deskew=True,
        rotate_pages=True,
        progress_bar=False,
    )


def metodo_apos_ocr(antes: Sequence[str]) -> MetodoExtracao:
    """`misto` se alguma página já tinha texto nativo antes do OCR; senão `ocr`."""
    if any(caracteres_uteis(p) >= MIN_CARACTERES_UTEIS for p in antes):
        return "misto"
    return "ocr"


def extrair_com_ocr(caminho_pdf: Path, antes: Sequence[str]) -> tuple[list[str], MetodoExtracao]:
    """Roda o OCR ao lado do PDF original e extrai o texto de novo."""
    saida = caminho_pdf.with_name(f"{caminho_pdf.stem}.ocr.pdf")
    rodar_ocr(caminho_pdf, saida)
    try:
        return extrair_paginas(saida), metodo_apos_ocr(antes)
    finally:
        saida.unlink(missing_ok=True)
