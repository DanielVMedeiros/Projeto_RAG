"""Busca híbrida sobre o `index.sqlite` (spec 03).

normalização -> BM25 (FTS5) e vetorial (sqlite-vec) -> RRF -> um resultado por ato
-> rerank opcional -> hidratação com snippet. Cada estágio é medido (R03.17), e os modos
`bm25` e `vetorial` rodam sozinhos para a ablação (R03.13).
"""

import json
import sqlite3
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

import sqlite_vec
from pydantic import TypeAdapter, ValidationError

from diarios_core.busca import esquema
from diarios_core.busca.contexto import municipio_rotulo, texto_com_contexto
from diarios_core.busca.embedder import Embedder
from diarios_core.busca.fusao import (
    K_RRF,
    Candidato,
    ConsultaInvalidaError,
    deduplicar_por_ato,
    montar_consulta_fts,
    rrf,
)
from diarios_core.busca.rerank import Reranker
from diarios_core.busca.snippet import gerar_snippet
from diarios_core.contrato import (
    DebugBusca,
    ModoBusca,
    Municipio,
    RespostaBusca,
    ResultadoItem,
    ScoresResultado,
    TipoAto,
)
from diarios_core.schemas.atos import CamposExtraidos
from diarios_core.texto import normalizar_para_busca

__all__ = ["Buscador", "ConsultaBusca", "ConsultaInvalidaError", "ModeloIncompativelError"]

FiltroVetorial = Literal["metadados", "sobrebusca"]
_CAMPOS = TypeAdapter(CamposExtraidos)


class ModeloIncompativelError(RuntimeError):
    """O índice foi gerado com outro modelo de embedding: os vetores não se comparam."""


@dataclass(frozen=True, slots=True)
class ConsultaBusca:
    q: str
    municipios: tuple[str, ...] = ()
    tipos: tuple[TipoAto, ...] = ()
    data_inicio: date | None = None
    data_fim: date | None = None
    modo: ModoBusca = ModoBusca.HIBRIDO
    rerank: bool = False
    limite: int = 10
    debug: bool = False


@dataclass
class _Cronometro:
    latencias: dict[str, float] = field(default_factory=dict)

    @contextmanager
    def medir(self, estagio: str) -> Iterator[None]:
        inicio = time.perf_counter()
        try:
            yield
        finally:
            self.latencias[estagio] = round((time.perf_counter() - inicio) * 1000, 2)


def _filtros_sql(c: ConsultaBusca, a: str = "a", e: str = "e") -> tuple[str, list[str]]:
    """Cláusulas de filtro sobre atos (a) e edições (e) (R03.7)."""
    partes: list[str] = []
    params: list[str] = []
    if c.municipios:
        partes.append(f"{e}.municipio_id IN ({','.join('?' * len(c.municipios))})")
        params += list(c.municipios)
    if c.tipos:
        partes.append(f"{a}.tipo IN ({','.join('?' * len(c.tipos))})")
        params += [str(t) for t in c.tipos]
    if c.data_inicio:
        partes.append(f"{e}.data >= ?")
        params.append(c.data_inicio.isoformat())
    if c.data_fim:
        partes.append(f"{e}.data <= ?")
        params.append(c.data_fim.isoformat())
    return "".join(f" AND {p}" for p in partes), params


def _filtros_vec(c: ConsultaBusca) -> tuple[str, list[str]]:
    """Os mesmos filtros nas colunas de metadados do `vec0` (ADR 0009)."""
    return _filtros_sql(c, a="chunks_vec", e="chunks_vec")


class Buscador:
    def __init__(
        self,
        indice: Path | str | sqlite3.Connection,
        embedder: Embedder,
        reranker: Reranker | None = None,
        *,
        k_rrf: int = K_RRF,
        n_candidatos: int = 50,
        n_rerank: int = 20,
        filtro_vetorial: FiltroVetorial = "metadados",
        fator_sobrebusca: int = 5,
    ) -> None:
        self._conexao = indice if isinstance(indice, sqlite3.Connection) else esquema.abrir(indice)
        self._meta = esquema.meta(self._conexao)
        if self._meta.get("modelo_embedding") != embedder.nome:
            raise ModeloIncompativelError(
                f"índice gerado com {self._meta.get('modelo_embedding')!r}, "
                f"buscador com {embedder.nome!r}"
            )
        self._embedder = embedder
        self._reranker = reranker
        self._k = k_rrf
        self._n = n_candidatos
        self._n_rerank = n_rerank
        self._filtro_vetorial = filtro_vetorial
        self._fator = fator_sobrebusca

    @property
    def meta(self) -> dict[str, str]:
        return dict(self._meta)

    def fechar(self) -> None:
        self._conexao.close()

    # --- retrievers -------------------------------------------------------------

    def _bm25(self, c: ConsultaBusca) -> list[tuple[int, str]]:
        filtros, params = _filtros_sql(c)
        sql = f"""
            SELECT f.rowid, ch.ato_id
            FROM chunks_fts f
            JOIN chunks ch ON ch.id = f.rowid
            JOIN atos a ON a.id = ch.ato_id
            JOIN edicoes e ON e.id = a.edicao_id
            WHERE chunks_fts MATCH ?{filtros}
            ORDER BY bm25(chunks_fts), f.rowid
            LIMIT ?
        """
        linhas = self._conexao.execute(sql, [montar_consulta_fts(c.q), *params, self._n])
        return [(int(r[0]), str(r[1])) for r in linhas]

    def _vizinhos(
        self, vetor: bytes, k: int, filtros: str = "", params: Sequence[str] = ()
    ) -> list[int]:
        """Rowids mais próximos, em ordem de distância (empate: menor rowid). O `vec0` só
        aceita a própria ordenação, então o mapeamento para o ato vem numa segunda consulta."""
        linhas = self._conexao.execute(
            f"SELECT rowid, distance FROM chunks_vec WHERE embedding MATCH ? AND k = ?{filtros}",
            [vetor, k, *params],
        ).fetchall()
        return [int(r[0]) for r in sorted(linhas, key=lambda r: (float(r[1]), int(r[0])))]

    def _ato_dos_chunks(self, ids: Sequence[int], c: ConsultaBusca | None = None) -> dict[int, str]:
        """Ato de cada chunk; com `c`, só os chunks que passam nos filtros (R03.7)."""
        if not ids:
            return {}
        filtros, params = _filtros_sql(c) if c is not None else ("", [])
        sql = f"""
            SELECT ch.id, ch.ato_id FROM chunks ch
            JOIN atos a ON a.id = ch.ato_id
            JOIN edicoes e ON e.id = a.edicao_id
            WHERE ch.id IN ({",".join("?" * len(ids))}){filtros}
        """
        return {int(r[0]): str(r[1]) for r in self._conexao.execute(sql, [*ids, *params])}

    def _vetorial(self, c: ConsultaBusca, vetor: bytes) -> list[tuple[int, str]]:
        if self._filtro_vetorial == "metadados":
            filtros, params = _filtros_vec(c)
            ids = self._vizinhos(vetor, self._n, filtros, params)
            atos = self._ato_dos_chunks(ids)
        else:  # sobrebusca: k maior sem filtro, filtra depois
            ids = self._vizinhos(vetor, self._n * self._fator)
            atos = self._ato_dos_chunks(ids, c)
        return [(i, atos[i]) for i in ids if i in atos][: self._n]

    # --- etapas finais ------------------------------------------------------------

    def _linhas(self, chunk_ids: Sequence[int]) -> dict[int, sqlite3.Row]:
        if not chunk_ids:
            return {}
        self._conexao.row_factory = sqlite3.Row
        try:
            linhas = self._conexao.execute(
                f"""
                SELECT ch.id AS chunk_id, ch.inicio, ch.fim, a.id AS ato_id, a.tipo, a.titulo,
                       a.texto, a.pagina_inicio, a.campos_json, e.municipio_id,
                       e.municipio_nome, e.uf, e.data, e.url_pdf
                FROM chunks ch
                JOIN atos a ON a.id = ch.ato_id
                JOIN edicoes e ON e.id = a.edicao_id
                WHERE ch.id IN ({",".join("?" * len(chunk_ids))})
                """,
                list(chunk_ids),
            ).fetchall()
        finally:
            self._conexao.row_factory = None
        return {int(r["chunk_id"]): r for r in linhas}

    @staticmethod
    def _texto_chunk(linha: sqlite3.Row) -> str:
        return str(linha["texto"])[int(linha["inicio"]) : int(linha["fim"])]

    def _rerank(
        self, consulta: str, candidatos: list[Candidato], linhas: dict[int, sqlite3.Row]
    ) -> tuple[list[Candidato], dict[int, float]]:
        assert self._reranker is not None
        topo, resto = candidatos[: self._n_rerank], candidatos[self._n_rerank :]
        textos = [
            texto_com_contexto(
                str(linhas[c.chunk_id]["tipo"]),
                municipio_rotulo(
                    str(linhas[c.chunk_id]["municipio_nome"]), linhas[c.chunk_id]["uf"]
                ),
                str(linhas[c.chunk_id]["data"]),
                linhas[c.chunk_id]["titulo"],
                self._texto_chunk(linhas[c.chunk_id]),
            )
            for c in topo
        ]
        notas = dict(
            zip((c.chunk_id for c in topo), self._reranker.pontuar(consulta, textos), strict=True)
        )
        topo = sorted(topo, key=lambda c: (-notas[c.chunk_id], c.chunk_id))
        return topo + resto, notas

    @staticmethod
    def _campos(bruto: str | None) -> CamposExtraidos | None:
        if not bruto:
            return None
        try:
            return _CAMPOS.validate_python(json.loads(bruto))
        except (ValueError, ValidationError):
            return None

    def _hidratar(
        self, consulta: str, c: Candidato, linha: sqlite3.Row, nota_rerank: float | None
    ) -> ResultadoItem:
        pagina = int(linha["pagina_inicio"])
        url_base = str(linha["url_pdf"]).split("#", 1)[0]
        return ResultadoItem(
            ato_id=c.ato_id,
            chunk_id=c.chunk_id,
            titulo=linha["titulo"],
            tipo=TipoAto(linha["tipo"]),
            municipio=Municipio(
                id=str(linha["municipio_id"]), nome=str(linha["municipio_nome"]), uf=linha["uf"]
            ),
            data=date.fromisoformat(str(linha["data"])),
            pagina_inicio=pagina,
            url_pdf=f"{url_base}#page={pagina}",  # R03.12
            snippet=gerar_snippet(self._texto_chunk(linha), consulta),
            campos=self._campos(linha["campos_json"]),
            scores=ScoresResultado(
                posicao_bm25=c.posicao_bm25,
                posicao_vetorial=c.posicao_vetorial,
                rrf=round(c.rrf, 6),
                rerank=None if nota_rerank is None else round(nota_rerank, 6),
            ),
        )

    # --- busca --------------------------------------------------------------------

    def buscar(self, c: ConsultaBusca) -> RespostaBusca:
        cron = _Cronometro()
        with cron.medir("normalizacao"):
            normalizada = normalizar_para_busca(c.q)
            if not normalizada:
                raise ConsultaInvalidaError("a consulta não tem termos pesquisáveis")  # R03.5

        usa_bm25 = c.modo in (ModoBusca.HIBRIDO, ModoBusca.BM25)
        usa_vetorial = c.modo in (ModoBusca.HIBRIDO, ModoBusca.VETORIAL)
        bm25: list[tuple[int, str]] = []
        vetorial: list[tuple[int, str]] = []
        if usa_vetorial:
            with cron.medir("embedding"):
                vetor = sqlite_vec.serialize_float32(self._embedder.embed_query(c.q).tolist())
        if usa_bm25:
            with cron.medir("bm25"):
                bm25 = self._bm25(c)
        if usa_vetorial:
            with cron.medir("vetorial"):
                vetorial = self._vetorial(c, vetor)

        with cron.medir("fusao"):
            candidatos = deduplicar_por_ato(rrf(bm25, vetorial, self._k))  # R03.8, R03.9

        rerank_aplicado = bool(c.rerank and self._reranker is not None and candidatos)
        notas: dict[int, float] = {}
        if rerank_aplicado:
            with cron.medir("rerank"):
                topo = candidatos[: self._n_rerank]
                linhas_topo = self._linhas([x.chunk_id for x in topo])
                candidatos, notas = self._rerank(c.q, candidatos, linhas_topo)

        with cron.medir("hidratacao"):
            escolhidos = candidatos[: c.limite]
            linhas = self._linhas([x.chunk_id for x in escolhidos])
            resultados = [
                self._hidratar(c.q, x, linhas[x.chunk_id], notas.get(x.chunk_id))
                for x in escolhidos
            ]

        debug = (
            DebugBusca(
                consulta_normalizada=normalizada,
                latencia_ms=cron.latencias,
                n_candidatos_bm25=len(bm25),
                n_candidatos_vetorial=len(vetorial),
            )
            if c.debug
            else None
        )
        return RespostaBusca(
            consulta=c.q,
            modo=c.modo,
            rerank_aplicado=rerank_aplicado,
            resultados=resultados,
            debug=debug,
        )
