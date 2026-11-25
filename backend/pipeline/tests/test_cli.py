from typer.testing import CliRunner

from diarios_pipeline.cli import app


def test_cli_responde() -> None:
    resultado = CliRunner().invoke(app, ["versao"])
    assert resultado.exit_code == 0
    assert "diarios-pipeline" in resultado.output
