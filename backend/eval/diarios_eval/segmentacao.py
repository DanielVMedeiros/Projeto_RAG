"""Avaliação da segmentação contra a amostra anotada (spec 04, R04.12).

Amostra em `tests/fixtures/edicoes/<id>/`:

    paginas/01.txt, 02.txt, ...   texto de cada página (já mascarado, como no warehouse)
    esperado.json                 {"edicao_id", "rascunho", "atos": [{"tipo",
                                   "primeira_linha", "pagina_inicio"}, ...]}

Uma fronteira é a linha onde o ato começa. A predita casa a esperada se estiver na mesma
página e a até uma linha de distância (R04.12). Edições com `"rascunho": true` (exportadas
e ainda não revisadas) ficam de fora da conta.

    python -m diarios_eval.segmentacao avaliar [--fixtures DIR] [--saida ARQ]
    python -m diarios_eval.segmentacao exportar --warehouse W --edicao ID [--edicao ID ...]
"""

import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Annotated, Literal

import typer
from pydantic import BaseModel, ConfigDict, Field

from diarios_pipeline.segmentacao.normalizacao import normalizar_linha
from diarios_pipeline.segmentacao.segmentador import AtoSegmentado, segmentar

TipoAto = Literal["licitacao", "contrato", "portaria", "decreto", "outro"]
TIPOS: tuple[TipoAto, ...] = ("licitacao", "contrato", "portaria", "decreto", "outro")
TOLERANCIA_LINHAS = 1
FIXTURES_PADRAO = Path("tests/fixtures/edicoes")


class AtoEsperado(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: TipoAto
    primeira_linha: str = Field(min_length=1)
    pagina_inicio: int = Field(ge=1)


class Esperado(BaseModel):
    model_config = ConfigDict(extra="forbid")

    edicao_id: str
    rascunho: bool = False
    observacoes: str | None = None
    atos: list[AtoEsperado]


@dataclass(frozen=True, slots=True)
class Fronteira:
    tipo: str
    pagina: int
    linha: int  # índice da linha na página (texto bruto, sem remover cabeçalho)
    texto: str


@dataclass
class Erro:
    edicao_id: str
    tipo_erro: Literal["faltou", "sobrou", "tipo_errado"]
    pagina: int
    linha: int
    texto: str
    esperado: str | None = None
    predito: str | None = None


@dataclass
class Resultado:
    edicoes: int = 0
    rascunhos: int = 0
    vp: int = 0
    fp: int = 0
    fn: int = 0
    por_tipo: dict[str, dict[str, float]] = field(default_factory=dict)
    erros: list[Erro] = field(default_factory=list)

    @property
    def f1(self) -> float:
        return _f1(self.vp, self.fp, self.fn)


def _f1(vp: int, fp: int, fn: int) -> float:
    return 2 * vp / (2 * vp + fp + fn) if vp else 0.0


def localizar(paginas: Sequence[str], pagina: int, texto: str, a_partir: int = 0) -> int | None:
    """Índice da primeira linha da página cujo texto normalizado começa com `texto`."""
    if not 1 <= pagina <= len(paginas):
        return None
    alvo = normalizar_linha(texto)
    linhas = paginas[pagina - 1].split("\n")
    for k in range(a_partir, len(linhas)):
        normalizada = normalizar_linha(linhas[k])
        if normalizada and (normalizada.startswith(alvo) or alvo.startswith(normalizada)):
            return k
    return None


def fronteiras_preditas(paginas: Sequence[str], atos: Sequence[AtoSegmentado]) -> list[Fronteira]:
    fronteiras: list[Fronteira] = []
    for ato in atos:
        primeira = ato.texto.split("\n", 1)[0]
        linha = localizar(paginas, ato.pagina_inicio, primeira)
        if linha is not None:
            fronteiras.append(Fronteira(ato.tipo, ato.pagina_inicio, linha, primeira.strip()))
    return fronteiras


def fronteiras_esperadas(paginas: Sequence[str], esperado: Esperado) -> list[Fronteira]:
    fronteiras: list[Fronteira] = []
    for ato in esperado.atos:
        linha = localizar(paginas, ato.pagina_inicio, ato.primeira_linha)
        if linha is None:
            raise ValueError(
                f"{esperado.edicao_id}: primeira linha não encontrada na página "
                f"{ato.pagina_inicio}: {ato.primeira_linha!r}"
            )
        fronteiras.append(Fronteira(ato.tipo, ato.pagina_inicio, linha, ato.primeira_linha))
    return fronteiras


def casar(
    esperadas: Sequence[Fronteira], preditas: Sequence[Fronteira]
) -> list[tuple[Fronteira | None, Fronteira | None]]:
    """Pares (esperada, predita) um para um, na menor distância de linhas, até 1 linha."""
    livres = list(preditas)
    pares: list[tuple[Fronteira | None, Fronteira | None]] = []
    for e in esperadas:
        candidatas = [
            p
            for p in livres
            if p.pagina == e.pagina and abs(p.linha - e.linha) <= TOLERANCIA_LINHAS
        ]
        if candidatas:
            melhor = min(candidatas, key=lambda p: (abs(p.linha - e.linha), p.linha))
            livres.remove(melhor)
            pares.append((e, melhor))
        else:
            pares.append((e, None))
    pares.extend((None, p) for p in livres)
    return pares


def carregar_edicao(pasta: Path) -> tuple[Esperado, list[str]]:
    esperado = Esperado.model_validate_json((pasta / "esperado.json").read_text(encoding="utf-8"))
    arquivos = sorted((pasta / "paginas").glob("*.txt"))
    return esperado, [a.read_text(encoding="utf-8") for a in arquivos]


def avaliar(pasta_fixtures: Path) -> Resultado:
    resultado = Resultado()
    vp_t: Counter[str] = Counter()
    fp_t: Counter[str] = Counter()
    fn_t: Counter[str] = Counter()
    tipo_certo: Counter[str] = Counter()
    tipo_total: Counter[str] = Counter()
    for pasta in sorted(p for p in pasta_fixtures.iterdir() if (p / "esperado.json").exists()):
        esperado, paginas = carregar_edicao(pasta)
        if esperado.rascunho:
            resultado.rascunhos += 1
            continue
        resultado.edicoes += 1
        preditas = fronteiras_preditas(paginas, segmentar(esperado.edicao_id, paginas))
        for e, p in casar(fronteiras_esperadas(paginas, esperado), preditas):
            if e is not None and p is not None:
                resultado.vp += 1
                tipo_total[e.tipo] += 1
                if e.tipo == p.tipo:
                    tipo_certo[e.tipo] += 1
                    vp_t[e.tipo] += 1
                else:
                    fn_t[e.tipo] += 1
                    fp_t[p.tipo] += 1
                    resultado.erros.append(
                        Erro(
                            esperado.edicao_id,
                            "tipo_errado",
                            e.pagina,
                            e.linha,
                            e.texto,
                            e.tipo,
                            p.tipo,
                        )
                    )
            elif e is not None:
                resultado.fn += 1
                fn_t[e.tipo] += 1
                resultado.erros.append(
                    Erro(esperado.edicao_id, "faltou", e.pagina, e.linha, e.texto, esperado=e.tipo)
                )
            elif p is not None:
                resultado.fp += 1
                fp_t[p.tipo] += 1
                resultado.erros.append(
                    Erro(esperado.edicao_id, "sobrou", p.pagina, p.linha, p.texto, predito=p.tipo)
                )
    resultado.por_tipo = {
        t: {
            "f1": round(_f1(vp_t[t], fp_t[t], fn_t[t]), 4),
            "acuracia_tipo": round(tipo_certo[t] / tipo_total[t], 4) if tipo_total[t] else 0.0,
            "esperados": vp_t[t] + fn_t[t],
        }
        for t in TIPOS
        if vp_t[t] + fp_t[t] + fn_t[t]
    }
    return resultado


def relatorio_markdown(resultado: Resultado) -> str:
    linhas = [
        f"Edições avaliadas: {resultado.edicoes} (rascunhos ignorados: {resultado.rascunhos})",
        f"F1 de fronteiras (tolerância de {TOLERANCIA_LINHAS} linha): {resultado.f1:.3f} "
        f"(VP {resultado.vp}, FP {resultado.fp}, FN {resultado.fn})",
        "",
        "| Tipo | F1 de fronteiras | Acurácia de tipo | Esperados |",
        "|------|------------------|------------------|-----------|",
    ]
    for tipo, m in resultado.por_tipo.items():
        linhas.append(
            f"| {tipo} | {m['f1']:.3f} | {m['acuracia_tipo']:.3f} | {int(m['esperados'])} |"
        )
    if resultado.erros:
        linhas += ["", "Erros:"]
        por_edicao: defaultdict[str, list[Erro]] = defaultdict(list)
        for erro in resultado.erros:
            por_edicao[erro.edicao_id].append(erro)
        for edicao_id, erros in por_edicao.items():
            linhas.append(f"- {edicao_id}")
            for e in erros:
                detalhe = f"{e.esperado or '-'} → {e.predito or '-'}"
                linhas.append(
                    f"  - {e.tipo_erro} p{e.pagina}:{e.linha + 1} [{detalhe}] {e.texto[:80]}"
                )
    return "\n".join(linhas)


app = typer.Typer(help="Avaliação da segmentação (spec 04).", no_args_is_help=True)


@app.command("avaliar")
def comando_avaliar(
    fixtures: Annotated[Path, typer.Option(help="Pasta da amostra anotada.")] = FIXTURES_PADRAO,
    saida: Annotated[Path | None, typer.Option(help="Grava o resultado em JSON.")] = None,
) -> None:
    """F1 de fronteiras, acurácia de tipo por tipo e lista de erros (R04.12)."""
    if not fixtures.is_dir():
        raise typer.BadParameter(f"pasta não encontrada: {fixtures}", param_hint="--fixtures")
    resultado = avaliar(fixtures)
    typer.echo(relatorio_markdown(resultado))
    if saida is not None:
        saida.parent.mkdir(parents=True, exist_ok=True)
        dados = {**asdict(resultado), "f1": round(resultado.f1, 4)}
        saida.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if resultado.edicoes == 0:
        typer.echo(
            'Nenhuma edição anotada ainda: revise um rascunho e mude "rascunho" para false.',
            err=True,
        )
        raise typer.Exit(code=1)


@app.command("exportar")
def comando_exportar(
    warehouse_path: Annotated[Path, typer.Option("--warehouse")],
    edicao: Annotated[list[str], typer.Option(help="Id da edição (repetível).")],
    destino: Annotated[Path, typer.Option(help="Pasta da amostra.")] = FIXTURES_PADRAO,
) -> None:
    """Exporta edições do warehouse para anotar, com um rascunho feito pelo segmentador.

    O rascunho sai com `"rascunho": true` e fica fora da avaliação até ser revisado.
    """
    conexao = sqlite3.connect(warehouse_path)
    try:
        for edicao_id in edicao:
            paginas = [
                str(t)
                for (t,) in conexao.execute(
                    "SELECT texto FROM paginas WHERE edicao_id = ? ORDER BY numero", (edicao_id,)
                )
            ]
            if not paginas:
                raise typer.BadParameter(f"edição sem páginas no warehouse: {edicao_id}")
            pasta = destino / edicao_id.replace(":", "_")
            if (pasta / "esperado.json").exists():
                typer.echo(f"já existe, mantido: {pasta}")
                continue
            (pasta / "paginas").mkdir(parents=True, exist_ok=True)
            for k, texto in enumerate(paginas, start=1):
                (pasta / "paginas" / f"{k:02d}.txt").write_text(texto, encoding="utf-8")
            rascunho = Esperado(
                edicao_id=edicao_id,
                rascunho=True,
                observacoes=(
                    "Rascunho do segmentador: confira cada ato, corrija e mude rascunho para false."
                ),
                atos=[
                    AtoEsperado(
                        tipo=a.tipo,
                        primeira_linha=a.texto.split("\n", 1)[0].strip(),
                        pagina_inicio=a.pagina_inicio,
                    )
                    for a in segmentar(edicao_id, paginas)
                ],
            )
            (pasta / "esperado.json").write_text(
                rascunho.model_dump_json(indent=2) + "\n", encoding="utf-8"
            )
            typer.echo(f"exportado: {pasta} ({len(rascunho.atos)} atos no rascunho)")
    finally:
        conexao.close()


if __name__ == "__main__":
    app()
