"""R05.3: `config/municipios.yml` validado no carregamento."""

from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from diarios_pipeline.ingestao.municipios import carregar_municipios

RAIZ = Path(__file__).resolve().parents[3]


def test_r05_3_arquivo_versionado_carrega() -> None:
    carregar_municipios(RAIZ / "config" / "municipios.yml")


def test_r05_3_arquivo_versionado_traz_de_5_a_10_municipios() -> None:
    municipios = carregar_municipios(RAIZ / "config" / "municipios.yml")
    assert 5 <= len(municipios) <= 10


def test_r05_3_arquivo_versionado_traz_exemplo_comentado() -> None:
    texto = (RAIZ / "config" / "municipios.yml").read_text(encoding="utf-8")
    comentados = [
        linha for linha in texto.splitlines() if linha.startswith("#") and "- id:" in linha
    ]
    assert comentados


def test_r05_3_carrega_municipios(tmp_path: Path) -> None:
    arquivo = tmp_path / "m.yml"
    arquivo.write_text(
        'municipios:\n  - {id: "2704302", nome: Maceió, uf: AL, desde: 2025-01-01, '
        "fonte: dionet, url_base: https://x.org}\n",
        encoding="utf-8",
    )
    municipios = carregar_municipios(arquivo)
    assert municipios["2704302"].desde == date(2025, 1, 1)


@pytest.mark.parametrize(
    "linha",
    [
        # 6 dígitos
        '{id: "270430", nome: X, uf: AL, desde: 2025-01-01, fonte: dionet, url_base: https://x.org}',
        # uf minúscula
        '{id: "2704302", nome: X, uf: al, desde: 2025-01-01, fonte: dionet, url_base: https://x.org}',
        # sem desde
        '{id: "2704302", nome: X, uf: AL, fonte: dionet, url_base: https://x.org}',
        # campo a mais
        '{id: "2704302", nome: X, uf: AL, desde: 2025-01-01, fonte: dionet, '
        "url_base: https://x.org, extra: 1}",
    ],
)
def test_r05_3_rejeita_entrada_invalida(tmp_path: Path, linha: str) -> None:
    arquivo = tmp_path / "m.yml"
    arquivo.write_text(f"municipios:\n  - {linha}\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        carregar_municipios(arquivo)


def test_r05_3_rejeita_municipio_repetido(tmp_path: Path) -> None:
    item = '  - {id: "2704302", nome: X, uf: AL, desde: 2025-01-01, fonte: dionet, url_base: https://x.org}\n'
    arquivo = tmp_path / "m.yml"
    arquivo.write_text("municipios:\n" + item * 2, encoding="utf-8")
    with pytest.raises(ValueError, match="repetido"):
        carregar_municipios(arquivo)
