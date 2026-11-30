"""Mede as duas estratégias de filtro do vetorial (spec 03, R03.6 e R03.7; ADR 0009).

Monta um índice sintético do tamanho do orçamento (vetores aleatórios normalizados, com a
distribuição de municípios, tipos e datas parecida com a real) e roda o `Buscador` no modo
`vetorial` com `filtro_vetorial="metadados"` e `"sobrebusca"`. Para cada cenário de filtro
mede a latência do estágio vetorial (p50 e p95) e a cobertura: quantos dos `n_candidatos`
vizinhos exatos que passam no filtro cada estratégia devolve.

    make eval-filtro-vetorial   (python -m diarios_eval.filtro_vetorial --help)
"""

import json
import statistics
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated

import numpy as np
import typer

from diarios_core.busca import esquema
from diarios_core.busca.buscador import Buscador, ConsultaBusca, FiltroVetorial
from diarios_core.contrato import ModoBusca, TipoAto

DIMENSAO = 384
NOME_MODELO = "sintetico-aleatorio"
# Participação de cada município nos chunks: um grande, alguns médios, um raro.
MUNICIPIOS = {"m1": 0.40, "m2": 0.20, "m3": 0.15, "m4": 0.12, "m5": 0.11, "raro": 0.02}
TIPOS = {"licitacao": 0.6, "contrato": 0.4}
INICIO = date(2025, 1, 1)
DIAS = 365

app = typer.Typer(add_completion=False)


@dataclass(frozen=True)
class Cenario:
    nome: str
    consulta: ConsultaBusca


def cenarios(q: str = "x") -> list[Cenario]:
    v = ModoBusca.VETORIAL
    return [
        Cenario("sem filtro", ConsultaBusca(q, modo=v)),
        Cenario("município grande (40%)", ConsultaBusca(q, municipios=("m1",), modo=v)),
        Cenario("município raro (2%)", ConsultaBusca(q, municipios=("raro",), modo=v)),
        Cenario(
            "raro + contrato + 1 mês (~0,07%)",
            ConsultaBusca(
                q,
                municipios=("raro",),
                tipos=(TipoAto.CONTRATO,),
                data_inicio=date(2025, 6, 1),
                data_fim=date(2025, 6, 30),
                modo=v,
            ),
        ),
    ]


class EmbedderAleatorio:
    """Só para o benchmark: a consulta vira um vetor aleatório (semente fixa)."""

    nome = NOME_MODELO
    dimensao = DIMENSAO

    def __init__(self, semente: int = 7) -> None:
        self._rng = np.random.default_rng(semente)

    def _vetores(self, n: int) -> np.ndarray:
        v = self._rng.standard_normal((n, DIMENSAO)).astype(np.float32)
        normalizado: np.ndarray = v / np.linalg.norm(v, axis=1, keepdims=True)
        return normalizado

    def embed_query(self, texto: str) -> np.ndarray:
        vetor: np.ndarray = self._vetores(1)[0]
        return vetor

    def embed_passages(self, textos: Sequence[str]) -> np.ndarray:
        return self._vetores(len(textos))

    def contar_tokens(self, texto: str) -> int:
        return len(texto.split())


def _sorteio(rng: np.random.Generator, pesos: dict[str, float], n: int) -> list[str]:
    nomes = list(pesos)
    p = np.array([pesos[k] for k in nomes])
    return [nomes[i] for i in rng.choice(len(nomes), size=n, p=p / p.sum())]


def construir_sintetico(destino: Path, n_chunks: int, semente: int = 1) -> None:
    """Um ato por chunk e uma edição por (município, dia): basta para os filtros."""
    destino.unlink(missing_ok=True)
    rng = np.random.default_rng(semente)
    conexao = esquema.conectar(destino)
    conexao.executescript(esquema.ddl(DIMENSAO))
    municipios = _sorteio(rng, MUNICIPIOS, n_chunks)
    tipos = _sorteio(rng, TIPOS, n_chunks)
    dias = rng.integers(0, DIAS, size=n_chunks)
    edicoes: dict[tuple[str, int], str] = {}
    lote = 5000
    with conexao:
        for inicio in range(0, n_chunks, lote):
            fim = min(inicio + lote, n_chunks)
            vetores = rng.standard_normal((fim - inicio, DIMENSAO)).astype(np.float32)
            vetores /= np.linalg.norm(vetores, axis=1, keepdims=True)
            for i in range(inicio, fim):
                mun, dia = municipios[i], int(dias[i])
                data = (INICIO + timedelta(days=dia)).isoformat()
                edicao = edicoes.get((mun, dia))
                if edicao is None:
                    edicao = edicoes[(mun, dia)] = f"{mun}:{dia}"
                    conexao.execute(
                        "INSERT INTO edicoes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (edicao, mun, mun, "XX", data, None, 0, "https://x/p.pdf", 1.0, "texto"),
                    )
                ato = f"a{i}"
                conexao.execute(
                    "INSERT INTO atos VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (ato, edicao, tipos[i], "ato", "texto do ato", 1, 1, None),
                )
                conexao.execute("INSERT INTO chunks VALUES (?, ?, ?, ?, ?)", (i + 1, ato, 0, 0, 12))
                conexao.execute(
                    "INSERT INTO chunks_vec(rowid, embedding, municipio_id, tipo, data) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (i + 1, vetores[i - inicio].tobytes(), mun, tipos[i], data),
                )
        conexao.executemany(
            "INSERT INTO meta VALUES (?, ?)",
            [
                ("versao_esquema", esquema.VERSAO_ESQUEMA),
                ("modelo_embedding", NOME_MODELO),
                ("chunks", str(n_chunks)),
            ],
        )
    conexao.execute("VACUUM")
    conexao.close()


def _percentil(valores: Sequence[float], p: float) -> float:
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, round(p * (len(ordenados) - 1)))]


def medir(indice: Path, consultas: int, n_candidatos: int, fator: int) -> list[dict[str, object]]:
    """O `vec0` faz busca exata (força bruta), então a estratégia `metadados` é a
    referência da cobertura: a `sobrebusca` perde vizinhos quando o filtro é seletivo."""
    linhas: list[dict[str, object]] = []
    for cenario in cenarios():
        # Mesma semente nos dois: a i-ésima consulta usa o mesmo vetor nas duas estratégias.
        buscadores: dict[FiltroVetorial, Buscador] = {
            "metadados": Buscador(
                indice,
                EmbedderAleatorio(),
                n_candidatos=n_candidatos,
                filtro_vetorial="metadados",
            ),
            "sobrebusca": Buscador(
                indice,
                EmbedderAleatorio(),
                n_candidatos=n_candidatos,
                filtro_vetorial="sobrebusca",
                fator_sobrebusca=fator,
            ),
        }
        latencias: dict[str, list[float]] = {k: [] for k in buscadores}
        cobertura: dict[str, list[float]] = {k: [] for k in buscadores}
        c = replace(cenario.consulta, limite=n_candidatos, debug=True)
        for _ in range(consultas):
            achados: dict[str, set[str]] = {}
            for nome, b in buscadores.items():
                resposta = b.buscar(c)
                assert resposta.debug is not None
                latencias[nome].append(resposta.debug.latencia_ms["vetorial"])
                achados[nome] = {r.ato_id for r in resposta.resultados}
            referencia = achados["metadados"]
            for nome in buscadores:
                cobertura[nome].append(len(achados[nome] & referencia) / max(1, len(referencia)))
        for nome in buscadores:
            linhas.append(
                {
                    "cenario": cenario.nome,
                    "estrategia": nome,
                    "p50_ms": round(statistics.median(latencias[nome]), 2),
                    "p95_ms": round(_percentil(latencias[nome], 0.95), 2),
                    "cobertura": round(statistics.mean(cobertura[nome]), 3),
                }
            )
        for b in buscadores.values():
            b.fechar()
    return linhas


@app.command()
def main(
    chunks: Annotated[int, typer.Option(help="Chunks no índice sintético.")] = 80000,
    consultas: Annotated[int, typer.Option(help="Consultas por cenário.")] = 30,
    n_candidatos: Annotated[int, typer.Option()] = 50,
    fator: Annotated[int, typer.Option(help="Fator da sobrebusca.")] = 5,
    indice: Annotated[Path, typer.Option()] = Path("data/tmp/filtro_vetorial.sqlite"),
    saida: Annotated[Path | None, typer.Option()] = None,
) -> None:
    indice.parent.mkdir(parents=True, exist_ok=True)
    construir_sintetico(indice, chunks)
    linhas = medir(indice, consultas, n_candidatos, fator)
    tamanho_mb = round(indice.stat().st_size / 1e6, 1)
    print(
        f"{chunks} chunks, {tamanho_mb} MB, {consultas} consultas por cenário, "
        f"n_candidatos={n_candidatos}, fator de sobrebusca={fator}"
    )
    print(f"{'cenário':36} {'estratégia':11} {'p50 ms':>8} {'p95 ms':>8} {'cobertura':>10}")
    for linha in linhas:
        print(
            f"{linha['cenario']!s:36} {linha['estrategia']!s:11} {linha['p50_ms']:>8} "
            f"{linha['p95_ms']:>8} {linha['cobertura']:>10}"
        )
    if saida:
        saida.parent.mkdir(parents=True, exist_ok=True)
        relatorio = {
            "chunks": chunks,
            "tamanho_mb": tamanho_mb,
            "consultas": consultas,
            "n_candidatos": n_candidatos,
            "fator_sobrebusca": fator,
            "linhas": linhas,
        }
        saida.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", "utf-8")


if __name__ == "__main__":
    app()
