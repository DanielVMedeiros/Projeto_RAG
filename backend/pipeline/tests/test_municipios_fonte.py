"""R05.3 e ADR 0010: `fonte` e `url_base` em `config/municipios.yml`."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from diarios_pipeline.ingestao.municipios import carregar_municipios


def _carregar(tmp_path: Path, linha: str) -> None:
    arquivo = tmp_path / "m.yml"
    arquivo.write_text(f"municipios:\n  - {linha}\n", encoding="utf-8")
    carregar_municipios(arquivo)


def test_r05_3_dionet_com_url_base_carrega(tmp_path: Path) -> None:
    _carregar(
        tmp_path,
        '{id: "3304557", nome: Rio, uf: RJ, desde: 2025-11-01, fonte: dionet, '
        "url_base: https://doweb.rio.rj.gov.br}",
    )


@pytest.mark.parametrize(
    "linha",
    [
        '{id: "3304557", nome: Rio, uf: RJ, desde: 2025-11-01}',  # sem fonte
        '{id: "3304557", nome: Rio, uf: RJ, desde: 2025-11-01, fonte: outra}',  # desconhecida
        '{id: "3304557", nome: Rio, uf: RJ, desde: 2025-11-01, fonte: dionet}',  # sem url_base
        '{id: "3304557", nome: Rio, uf: RJ, desde: 2025-11-01, fonte: dionet, '
        "url_base: http://inseguro.org}",  # sem https
    ],
)
def test_r05_3_rejeita_fonte_mal_configurada(tmp_path: Path, linha: str) -> None:
    with pytest.raises(ValidationError):
        _carregar(tmp_path, linha)
