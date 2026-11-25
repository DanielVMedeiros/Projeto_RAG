"""CLI da pipeline. Os comandos entram nas specs 03 a 08."""

from datetime import date, datetime
from pathlib import Path
from typing import Annotated

import typer

from diarios_core import warehouse
from diarios_pipeline.ingestao.fonte import FonteDiarios
from diarios_pipeline.ingestao.municipios import carregar_municipios

app = typer.Typer(help="Pipeline do diarios-rag.", no_args_is_help=True)


@app.callback()
def principal() -> None:
    """Pipeline do diarios-rag."""


@app.command()
def versao() -> None:
    """Mostra a versão da pipeline."""
    typer.echo("diarios-pipeline 0.0.0")


def criar_fonte() -> FonteDiarios:
    """Fonte padrão da ingestão (Querido Diário)."""
    from diarios_pipeline.ingestao.querido_diario import QueridoDiario

    return QueridoDiario()


def _data(valor: str) -> date:
    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except ValueError as erro:
        raise typer.BadParameter(f"data inválida, use AAAA-MM-DD: {valor}") from erro


@app.command()
def ingest(
    municipio: Annotated[str, typer.Option(help="Código IBGE do município (7 dígitos).")],
    desde: Annotated[str, typer.Option(help="Primeira data, AAAA-MM-DD.")],
    ate: Annotated[str | None, typer.Option(help="Última data, AAAA-MM-DD.")] = None,
    limite: Annotated[int | None, typer.Option(min=1, help="Máximo de edições.")] = None,
    reprocessar: Annotated[
        bool, typer.Option(help="Baixa e reprocessa mesmo se já existir.")
    ] = False,
    warehouse_path: Annotated[Path, typer.Option("--warehouse", envvar="WAREHOUSE_PATH")] = Path(
        "data/warehouse.sqlite"
    ),
    pdfs: Annotated[Path, typer.Option(envvar="PDFS_DIR")] = Path("data/pdfs"),
    config: Annotated[Path, typer.Option()] = Path("config/municipios.yml"),
) -> None:
    """Ingere as edições de um município no warehouse (R05.10)."""
    from diarios_pipeline.ingestao.executar import ingerir

    # Valida tudo antes de qualquer efeito colateral (criar warehouse, abrir conexão).
    inicio = _data(desde)
    fim = _data(ate) if ate else None
    municipios = carregar_municipios(config)
    if municipio not in municipios:
        raise typer.BadParameter(
            f"município {municipio} não está em {config}", param_hint="--municipio"
        )
    fonte = criar_fonte()
    conexao = warehouse.criar(warehouse_path)
    try:
        relatorio = ingerir(
            fonte,
            conexao,
            municipio,
            inicio,
            ate=fim,
            pasta_pdfs=pdfs,
            limite=limite,
            reprocessar=reprocessar,
        )
    finally:
        conexao.close()
    typer.echo(
        f"{relatorio.processadas} processadas, {relatorio.puladas} puladas, "
        f"{relatorio.sem_mudanca} sem mudança, {relatorio.falhas} falhas, "
        f"{relatorio.baixa_qualidade} abaixo do limiar de qualidade"
    )
    if relatorio.falhou_demais:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
