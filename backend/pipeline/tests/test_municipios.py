"""R05.3: `config/municipios.yml` validado no carregamento."""

from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from diarios_pipeline.ingestao.municipios import carregar_municipios

RAIZ = Path(__file__).resolve().parents[3]


def test_r05_3_arquivo_versionado_carrega() -> None:
    carregar_municipios(RAIZ / "config" / "municipios.yml")


def test_r05_3_arquivo_versionado_traz_exemplos_comentados() -> None:
    texto = (RAIZ / "config" / "municipios.yml").read_text(encoding="utf-8")
    exemplos = [linha for linha in texto.splitlines() if linha.lstrip("# ").startswith("- id:")]
    assert 2 <= len(exemplos) <= 3


def test_r05_3_carrega_municipios(tmp_path: Path) -> None:
    arquivo = tmp_path / "m.yml"
    arquivo.write_text(
        'municipios:\n  - {id: "2704302", nome: Maceió, uf: AL, desde: 2025-01-01}\n',
        encoding="utf-8",
    )
    municipios = carregar_municipios(arquivo)
    assert municipios["2704302"].desde == date(2025, 1, 1)


@pytest.mark.parametrize(
    "linha",
    [
        '{id: "270430", nome: X, uf: AL, desde: 2025-01-01}',  # 6 dígitos
        '{id: "2704302", nome: X, uf: al, desde: 2025-01-01}',  # uf minúscula
        '{id: "2704302", nome: X, uf: AL}',  # sem desde
        '{id: "2704302", nome: X, uf: AL, desde: 2025-01-01, extra: 1}',  # campo a mais
    ],
)
def test_r05_3_rejeita_entrada_invalida(tmp_path: Path, linha: str) -> None:
    arquivo = tmp_path / "m.yml"
    arquivo.write_text(f"municipios:\n  - {linha}\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        carregar_municipios(arquivo)


def test_r05_3_rejeita_municipio_repetido(tmp_path: Path) -> None:
    item = '  - {id: "2704302", nome: X, uf: AL, desde: 2025-01-01}\n'
    arquivo = tmp_path / "m.yml"
    arquivo.write_text("municipios:\n" + item * 2, encoding="utf-8")
    with pytest.raises(ValueError, match="repetido"):
        carregar_municipios(arquivo)
