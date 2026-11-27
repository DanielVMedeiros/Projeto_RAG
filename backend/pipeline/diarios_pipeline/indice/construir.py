"""`construir_indice(warehouse, destino, config)` (spec 03, R03.2, R03.3, R03.16).

O índice é gerado inteiro, num arquivo temporário trocado pelo destino no fim: quem lê o
índice antigo nunca vê um arquivo pela metade. A ordem de tudo é fixa (edição, ordem do
ato, ordem do chunk), então o mesmo warehouse com a mesma configuração e o mesmo modelo
gera o mesmo conteúdo lógico.
"""

import hashlib
import json
import os
import sqlite3
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import sqlite_vec

from diarios_core import warehouse
from diarios_core.busca import esquema
from diarios_core.busca.contexto import municipio_rotulo, texto_com_contexto
from diarios_core.busca.embedder import Embedder
from diarios_core.texto import normalizar_para_busca
from diarios_pipeline.logs import registrar
from diarios_pipeline.segmentacao.chunking import dividir_ato
from diarios_pipeline.segmentacao.janela_fixa import janelas_fixas
from diarios_pipeline.segmentacao.segmentador import AtoSegmentado

Estrategia = Literal["por_ato", "janela_fixa"]
TAMANHO_LOTE_EMBEDDING = 64
META_TAMANHO_MB = 150  # R03.16 (meta)


@dataclass(frozen=True)
class ConfigIndice:
    tipos_indexados: tuple[str, ...] = ("licitacao", "contrato")  # R03.3
    limiar_qualidade: float = 0.6  # R03.3, o mesmo de R05.7
    estrategia: Estrategia = "por_ato"  # janela_fixa só para a ablação (R04.9)


@dataclass
class RelatorioIndice:
    destino: Path
    n_edicoes: int = 0
    n_atos: int = 0
    n_chunks: int = 0
    edicoes_baixa_qualidade: int = 0
    tamanho_bytes: int = 0
    tamanho_por_tabela: dict[str, int] = field(default_factory=dict)
    duracao_s: float = 0.0

    @property
    def dentro_da_meta(self) -> bool:
        return self.tamanho_bytes <= META_TAMANHO_MB * 1024 * 1024


@dataclass(frozen=True)
class _Chunk:
    ato_id: str
    ordem: int
    inicio: int
    fim: int
    texto_busca: str  # o que vai para o FTS5 e para o embedding


@dataclass(frozen=True)
class _Ato:
    id: str
    edicao_id: str
    tipo: str
    titulo: str | None
    texto: str
    pagina_inicio: int
    pagina_fim: int
    campos_json: str | None
    municipio: str
    data: str
    municipio_id: str


def _edicoes(origem: sqlite3.Connection, config: ConfigIndice) -> tuple[list[sqlite3.Row], int]:
    """Edições acima do limiar de qualidade (R03.3) e quantas ficaram de fora."""
    linhas = origem.execute(
        """SELECT id, municipio_id, municipio_nome, uf, data, numero_edicao, extra, url_pdf,
                  qualidade_texto, metodo_extracao
           FROM edicoes ORDER BY data, id"""
    ).fetchall()
    boas = [
        e
        for e in linhas
        if e["qualidade_texto"] is not None and e["qualidade_texto"] > config.limiar_qualidade
    ]
    return boas, len(linhas) - len(boas)


def _atos_da_edicao(origem: sqlite3.Connection, edicao: sqlite3.Row) -> list[_Ato]:
    rotulo = municipio_rotulo(str(edicao["municipio_nome"]), edicao["uf"])
    return [
        _Ato(
            id=str(a["id"]),
            edicao_id=str(edicao["id"]),
            tipo=str(a["tipo"]),
            titulo=a["titulo"],
            texto=str(a["texto"]),
            pagina_inicio=int(a["pagina_inicio"]),
            pagina_fim=int(a["pagina_fim"]),
            campos_json=a["campos_json"],
            municipio=rotulo,
            data=str(edicao["data"]),
            municipio_id=str(edicao["municipio_id"]),
        )
        for a in origem.execute(
            """SELECT id, tipo, titulo, texto, pagina_inicio, pagina_fim, campos_json
               FROM atos WHERE edicao_id = ? ORDER BY ordem""",
            (edicao["id"],),
        )
    ]


def _chunks_por_ato(atos: Sequence[_Ato], embedder: Embedder) -> Iterator[_Chunk]:
    for ato in atos:
        for c in dividir_ato(ato.texto, _Contador(embedder)):
            yield _Chunk(ato.id, c.ordem, c.inicio, c.fim, ato.texto[c.inicio : c.fim])


def _chunks_janela(atos_edicao: Sequence[_Ato], indexados: set[str]) -> Iterator[_Chunk]:
    """Janelas sobre o texto da edição inteira, atribuídas ao ato de maior sobreposição.
    O FTS e o embedding usam a janela toda; os deslocamentos guardam a parte dentro do ato."""
    segmentados = [
        AtoSegmentado(
            a.id, k, "outro", a.titulo, a.texto, a.pagina_inicio, a.pagina_fim, "cabecalho"
        )
        for k, a in enumerate(atos_edicao)
    ]
    texto = "\n\n".join(a.texto for a in atos_edicao)
    inicios: dict[str, int] = {}
    posicao = 0
    for a in atos_edicao:
        inicios[a.id] = posicao
        posicao += len(a.texto) + 2
    ordem: dict[str, int] = {}
    for janela in janelas_fixas(segmentados):
        if janela.ato_id not in indexados:
            continue
        base = inicios[janela.ato_id]
        tamanho = len(next(a.texto for a in atos_edicao if a.id == janela.ato_id))
        inicio = max(0, janela.inicio - base)
        fim = min(tamanho, janela.fim - base)
        k = ordem.get(janela.ato_id, 0)
        ordem[janela.ato_id] = k + 1
        yield _Chunk(janela.ato_id, k, inicio, max(fim, inicio), texto[janela.inicio : janela.fim])


class _Contador:
    """Ponte entre o tokenizer do embedder e o `ContadorTokens` do chunking (spec 04)."""

    def __init__(self, embedder: Embedder) -> None:
        self._embedder = embedder

    def contar(self, texto: str) -> int:
        return self._embedder.contar_tokens(texto)


def _tamanho_por_tabela(conexao: sqlite3.Connection) -> dict[str, int]:
    try:
        linhas = conexao.execute(
            "SELECT name, SUM(pgsize) FROM dbstat GROUP BY name ORDER BY SUM(pgsize) DESC"
        ).fetchall()
    except sqlite3.OperationalError:  # SQLite sem dbstat
        return {}
    return {str(nome): int(tamanho) for nome, tamanho in linhas}


def construir_indice(
    origem_path: Path | str,
    destino: Path | str,
    embedder: Embedder,
    config: ConfigIndice | None = None,
) -> RelatorioIndice:
    config = config or ConfigIndice()
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_name(destino.name + ".tmp")
    temporario.unlink(missing_ok=True)
    relatorio = RelatorioIndice(destino=destino)
    inicio = time.perf_counter()

    origem = warehouse.conectar(origem_path, somente_leitura=True)
    origem.row_factory = sqlite3.Row
    saida = esquema.conectar(temporario)
    hash_conteudo = hashlib.sha256()
    try:
        saida.executescript(esquema.ddl(embedder.dimensao))
        edicoes, relatorio.edicoes_baixa_qualidade = _edicoes(origem, config)
        indexados_tipos = set(config.tipos_indexados)
        chunk_id = 0
        lote: list[tuple[int, _Ato, _Chunk]] = []

        def gravar_lote() -> None:
            if not lote:
                return
            textos = [
                texto_com_contexto(a.tipo, a.municipio, a.data, a.titulo, c.texto_busca)
                for _, a, c in lote
            ]
            vetores = embedder.embed_passages(textos)
            saida.executemany(
                "INSERT INTO chunks_vec(rowid, embedding, municipio_id, tipo, data) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (cid, sqlite_vec.serialize_float32(v.tolist()), a.municipio_id, a.tipo, a.data)
                    for (cid, a, _), v in zip(lote, vetores, strict=True)
                ],
            )
            lote.clear()

        for edicao in edicoes:
            atos_edicao = _atos_da_edicao(origem, edicao)
            atos = [a for a in atos_edicao if a.tipo in indexados_tipos]
            if not atos:
                continue
            relatorio.n_edicoes += 1
            saida.execute(
                "INSERT INTO edicoes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                tuple(edicao[k] for k in edicao.keys()),  # noqa: SIM118 (Row não itera chaves)
            )
            hash_conteudo.update(json.dumps([edicao[k] for k in edicao.keys()]).encode())  # noqa: SIM118
            for a in atos:
                saida.execute(
                    "INSERT INTO atos VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        a.id,
                        a.edicao_id,
                        a.tipo,
                        a.titulo,
                        a.texto,
                        a.pagina_inicio,
                        a.pagina_fim,
                        a.campos_json,
                    ),
                )
                hash_conteudo.update(json.dumps([a.id, a.tipo, a.texto, a.campos_json]).encode())
                relatorio.n_atos += 1
            por_id = {a.id: a for a in atos}
            chunks = (
                _chunks_por_ato(atos, embedder)
                if config.estrategia == "por_ato"
                else _chunks_janela(atos_edicao, set(por_id))
            )
            for c in chunks:
                chunk_id += 1
                saida.execute(
                    "INSERT INTO chunks VALUES (?, ?, ?, ?, ?)",
                    (chunk_id, c.ato_id, c.ordem, c.inicio, c.fim),
                )
                saida.execute(
                    "INSERT INTO chunks_fts(rowid, texto_stem) VALUES (?, ?)",
                    (chunk_id, normalizar_para_busca(c.texto_busca)),
                )
                lote.append((chunk_id, por_id[c.ato_id], c))
                if len(lote) >= TAMANHO_LOTE_EMBEDDING:
                    gravar_lote()
        gravar_lote()
        relatorio.n_chunks = chunk_id

        meta = {
            "versao_esquema": esquema.VERSAO_ESQUEMA,
            "hash_warehouse": hash_conteudo.hexdigest(),
            "modelo_embedding": embedder.nome,
            "versao_modelo_embedding": str(getattr(embedder, "versao", embedder.nome)),
            "dimensao": str(embedder.dimensao),
            "estrategia": config.estrategia,
            "tipos_indexados": ",".join(config.tipos_indexados),
            "limiar_qualidade": str(config.limiar_qualidade),
            "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
            "n_edicoes": str(relatorio.n_edicoes),
            "n_atos": str(relatorio.n_atos),
            "n_chunks": str(relatorio.n_chunks),
        }
        saida.executemany("INSERT INTO meta VALUES (?, ?)", sorted(meta.items()))
        saida.commit()
        saida.execute("VACUUM")
        relatorio.tamanho_por_tabela = _tamanho_por_tabela(saida)
    except BaseException:
        saida.close()
        origem.close()
        temporario.unlink(missing_ok=True)
        raise
    saida.close()
    origem.close()
    os.replace(temporario, destino)
    relatorio.tamanho_bytes = destino.stat().st_size
    relatorio.duracao_s = round(time.perf_counter() - inicio, 2)
    registrar(
        "indice_construido",
        destino=str(destino),
        edicoes=relatorio.n_edicoes,
        atos=relatorio.n_atos,
        chunks=relatorio.n_chunks,
        edicoes_baixa_qualidade=relatorio.edicoes_baixa_qualidade,
        tamanho_mb=round(relatorio.tamanho_bytes / 1024 / 1024, 2),
        modelo=embedder.nome,
        duracao_s=relatorio.duracao_s,
    )
    return relatorio
