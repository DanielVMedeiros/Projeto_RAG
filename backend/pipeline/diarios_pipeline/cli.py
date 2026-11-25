"""CLI da pipeline. Os comandos entram nas specs 03 a 08."""

import typer

app = typer.Typer(help="Pipeline do diarios-rag.", no_args_is_help=True)


@app.callback()
def principal() -> None:
    """Pipeline do diarios-rag."""


@app.command()
def versao() -> None:
    """Mostra a versão da pipeline."""
    typer.echo("diarios-pipeline 0.0.0")


if __name__ == "__main__":
    app()
