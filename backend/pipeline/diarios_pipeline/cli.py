"""CLI da pipeline. Os comandos entram nas specs 03 a 08."""

from datetime import date, datetime
from pathlib import Path
from typing import Annotated

import typer

from diarios_core import warehouse
from diarios_pipeline.ingestao.fontes import criar_fonte
from diarios_pipeline.ingestao.municipios import carregar_municipios

app = typer.Typer(help="Pipeline do diarios-rag.", no_args_is_help=True)


@app.callback()
def principal() -> None:
    """Pipeline do diarios-rag."""


@app.command()
def versao() -> None:
    """Mostra a versão da pipeline."""
    typer.echo("diarios-pipeline 0.0.0")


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
    fonte = criar_fonte(municipios[municipio])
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


@app.command()
def segment(
    municipio: Annotated[
        str | None, typer.Option(help="Código IBGE do município (7 dígitos); omitido, todos.")
    ] = None,
    desde: Annotated[str | None, typer.Option(help="Só edições a partir desta data.")] = None,
    reprocessar: Annotated[
        bool, typer.Option(help="Resegmenta mesmo as edições já em dia.")
    ] = False,
    warehouse_path: Annotated[Path, typer.Option("--warehouse", envvar="WAREHOUSE_PATH")] = Path(
        "data/warehouse.sqlite"
    ),
) -> None:
    """Segmenta em atos as edições pendentes do warehouse (spec 04, R04.11)."""
    from diarios_pipeline.segmentacao.executar import segmentar_pendentes

    inicio = _data(desde) if desde else None
    if not warehouse_path.exists():
        raise typer.BadParameter(
            f"warehouse não encontrado: {warehouse_path}", param_hint="--warehouse"
        )
    conexao = warehouse.abrir(warehouse_path)
    try:
        relatorio = segmentar_pendentes(
            conexao, municipio_id=municipio, desde=inicio, reprocessar=reprocessar
        )
    finally:
        conexao.close()
    tipos = ", ".join(f"{n} {t}" for t, n in relatorio.por_tipo.most_common())
    typer.echo(
        f"{relatorio.edicoes} edições segmentadas, {relatorio.atos} atos"
        f"{f' ({tipos})' if tipos else ''}, {relatorio.falhas} falhas"
    )
    if relatorio.falhas:
        raise typer.Exit(code=1)


@app.command()
def index(
    warehouse_path: Annotated[Path, typer.Option("--warehouse", envvar="WAREHOUSE_PATH")] = Path(
        "data/warehouse.sqlite"
    ),
    destino: Annotated[Path, typer.Option(envvar="INDEX_PATH")] = Path("data/index.sqlite"),
    estrategia: Annotated[
        str, typer.Option(help="por_ato (padrão) ou janela_fixa (só para a ablação).")
    ] = "por_ato",
) -> None:
    """Constrói o index.sqlite a partir do warehouse (spec 03, R03.2)."""
    from diarios_core.busca.embedder import embedder_do_ambiente
    from diarios_pipeline.indice.construir import ConfigIndice, construir_indice

    if estrategia not in ("por_ato", "janela_fixa"):
        raise typer.BadParameter("use por_ato ou janela_fixa", param_hint="--estrategia")
    if not warehouse_path.exists():
        raise typer.BadParameter(
            f"warehouse não encontrado: {warehouse_path}", param_hint="--warehouse"
        )
    embedder = embedder_do_ambiente()
    relatorio = construir_indice(
        warehouse_path,
        destino,
        embedder,
        ConfigIndice(estrategia="por_ato" if estrategia == "por_ato" else "janela_fixa"),
    )
    typer.echo(
        f"{relatorio.n_atos} atos, {relatorio.n_chunks} chunks de {relatorio.n_edicoes} edições "
        f"({relatorio.edicoes_baixa_qualidade} edições abaixo do limiar de qualidade) "
        f"com {embedder.nome}"
    )
    typer.echo(f"{destino}: {relatorio.tamanho_bytes / 1024 / 1024:.2f} MB")
    for tabela, tamanho in list(relatorio.tamanho_por_tabela.items())[:8]:
        typer.echo(f"  {tabela:<28} {tamanho / 1024:>10.1f} KB")
    if not relatorio.dentro_da_meta:
        typer.echo("acima da meta de 150 MB (R03.16): registre um ADR", err=True)


if __name__ == "__main__":
    app()
