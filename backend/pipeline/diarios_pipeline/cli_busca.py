"""`diarios search`: busca no índice local, para desenvolvimento (spec 03, R03.15)."""

from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from diarios_core.contrato import ModoBusca, TipoAto

app = typer.Typer(help="Busca no índice local do diarios-rag.", no_args_is_help=True)


@app.callback()
def principal() -> None:
    """Busca no índice local do diarios-rag."""


def _data(valor: str | None) -> date | None:
    if valor is None:
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError as erro:
        raise typer.BadParameter(f"data inválida, use AAAA-MM-DD: {valor}") from erro


@app.command()
def search(
    consulta: Annotated[str, typer.Argument(help="Texto da consulta.")],
    modo: Annotated[ModoBusca, typer.Option(help="hibrido, bm25 ou vetorial.")] = ModoBusca.HIBRIDO,
    rerank: Annotated[bool, typer.Option(help="Reordena com o cross-encoder.")] = False,
    municipio: Annotated[list[str] | None, typer.Option(help="Código IBGE (repetível).")] = None,
    tipo: Annotated[list[TipoAto] | None, typer.Option(help="Tipo de ato (repetível).")] = None,
    desde: Annotated[str | None, typer.Option(help="Data mínima, AAAA-MM-DD.")] = None,
    ate: Annotated[str | None, typer.Option(help="Data máxima, AAAA-MM-DD.")] = None,
    limite: Annotated[int, typer.Option(min=1, max=50)] = 10,
    debug: Annotated[bool, typer.Option(help="Mostra latência por estágio.")] = False,
    indice: Annotated[Path, typer.Option(envvar="INDEX_PATH")] = Path("data/index.sqlite"),
) -> None:
    """Busca atos e mostra os resultados no terminal."""
    from diarios_core.busca.buscador import Buscador, ConsultaBusca, ConsultaInvalidaError
    from diarios_core.busca.embedder import embedder_do_ambiente
    from diarios_core.busca.esquema import IndiceIndisponivelError
    from diarios_core.busca.rerank import reranker_do_ambiente

    try:
        buscador = Buscador(
            indice, embedder_do_ambiente(), reranker_do_ambiente() if rerank else None
        )
    except IndiceIndisponivelError as erro:
        raise typer.BadParameter(str(erro), param_hint="--indice") from erro
    try:
        resposta = buscador.buscar(
            ConsultaBusca(
                q=consulta,
                municipios=tuple(municipio or ()),
                tipos=tuple(tipo or ()),
                data_inicio=_data(desde),
                data_fim=_data(ate),
                modo=modo,
                rerank=rerank,
                limite=limite,
                debug=debug,
            )
        )
    except ConsultaInvalidaError as erro:
        raise typer.BadParameter(str(erro), param_hint="CONSULTA") from erro
    finally:
        buscador.fechar()

    if not resposta.resultados:
        typer.echo("Nenhum resultado.")
    for k, r in enumerate(resposta.resultados, start=1):
        s = r.scores
        posicoes = (
            f"bm25 {s.posicao_bm25 or '-'} · vetorial {s.posicao_vetorial or '-'} · rrf {s.rrf:.4f}"
        )
        if s.rerank is not None:
            posicoes += f" · rerank {s.rerank:.3f}"
        typer.echo(
            f"{k:2}. [{r.tipo}] {r.municipio.nome} {r.data} p.{r.pagina_inicio} · {posicoes}"
        )
        typer.echo(f"    {r.titulo or '(sem título)'}")
        trecho = "".join(f"[{t.texto}]" if t.destaque else t.texto for t in r.snippet)
        typer.echo(f"    {trecho}")
        typer.echo(f"    {r.url_pdf}")
    if resposta.debug:
        d = resposta.debug
        latencias = ", ".join(f"{k} {v} ms" for k, v in d.latencia_ms.items())
        typer.echo(f"\nconsulta normalizada: {d.consulta_normalizada}")
        typer.echo(f"candidatos: bm25 {d.n_candidatos_bm25}, vetorial {d.n_candidatos_vetorial}")
        typer.echo(f"latência: {latencias}")


if __name__ == "__main__":
    app()
