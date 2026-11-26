"""CLI da pipeline. R05.10: `pipeline ingest`."""

from collections.abc import Iterator, Sequence
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from diarios_pipeline import cli
from diarios_pipeline.cli import app
from diarios_pipeline.ingestao.fonte import EdicaoFonte


def test_cli_responde() -> None:
    resultado = CliRunner().invoke(app, ["versao"])
    assert resultado.exit_code == 0
    assert "diarios-pipeline" in resultado.output


class _FonteQuebrada:
    def listar(
        self, territorios: Sequence[str], desde: date, ate: date | None = None
    ) -> Iterator[EdicaoFonte]:
        yield EdicaoFonte(
            "fake", "e1", territorios[0], "X", "AL", desde, None, False, "https://x.invalid/1"
        )

    def baixar(self, edicao: EdicaoFonte, destino: Path) -> Path:
        raise ConnectionError("fora do ar")


@pytest.fixture
def config(tmp_path: Path) -> Path:
    arquivo = tmp_path / "municipios.yml"
    arquivo.write_text(
        'municipios:\n  - {id: "2704302", nome: Maceió, uf: AL, desde: 2025-01-01, '
        "fonte: dionet, url_base: https://x.org}\n",
        encoding="utf-8",
    )
    return arquivo


def _args(tmp_path: Path, config: Path, *extra: str) -> list[str]:
    return [
        "ingest",
        "--desde",
        "2025-01-01",
        "--warehouse",
        str(tmp_path / "w.sqlite"),
        "--pdfs",
        str(tmp_path / "pdfs"),
        "--config",
        str(config),
        *extra,
    ]


def test_r05_10_ingest_sai_com_erro_quando_falhas_passam_de_20_por_cento(
    tmp_path: Path, config: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "criar_fonte", lambda m: _FonteQuebrada())
    resultado = CliRunner().invoke(app, [*_args(tmp_path, config), "--municipio", "2704302"])
    assert resultado.exit_code == 1
    assert "1 falhas" in resultado.output
    assert (tmp_path / "w.sqlite").exists()


def test_r05_10_ingest_rejeita_municipio_fora_da_config(tmp_path: Path, config: Path) -> None:
    resultado = CliRunner().invoke(app, [*_args(tmp_path, config), "--municipio", "3550308"])
    assert resultado.exit_code == 2


def test_r05_10_ingest_rejeita_data_invalida(tmp_path: Path, config: Path) -> None:
    args = _args(tmp_path, config, "--municipio", "2704302")
    args[args.index("2025-01-01")] = "01/01/2025"
    assert CliRunner().invoke(app, args).exit_code == 2


def test_r05_10_ingest_aceita_limite_e_reprocessar(
    tmp_path: Path, config: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "criar_fonte", lambda m: _FonteQuebrada())
    args = [*_args(tmp_path, config), "--municipio", "2704302", "--limite", "1", "--reprocessar"]
    assert "1 falhas" in CliRunner().invoke(app, args).output
