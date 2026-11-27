"""Esquema do `index.sqlite` (spec 03). O índice é reconstruído inteiro a cada geração."""

import sqlite3
from pathlib import Path

import sqlite_vec

VERSAO_ESQUEMA = "1"


class IndiceIndisponivelError(RuntimeError):
    """O arquivo do índice não existe ou não tem o esquema esperado."""


def ddl(dimensao: int) -> str:
    """DDL do índice. `chunks_vec` tem os metadados usados nos filtros (ADR 0009)."""
    return f"""
CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);

CREATE TABLE edicoes (
  id TEXT PRIMARY KEY, municipio_id TEXT NOT NULL, municipio_nome TEXT NOT NULL, uf TEXT,
  data TEXT NOT NULL, numero_edicao TEXT, extra INTEGER NOT NULL, url_pdf TEXT NOT NULL,
  qualidade_texto REAL, metodo_extracao TEXT
);

CREATE TABLE atos (
  id TEXT PRIMARY KEY, edicao_id TEXT NOT NULL REFERENCES edicoes(id),
  tipo TEXT NOT NULL, titulo TEXT, texto TEXT NOT NULL,
  pagina_inicio INTEGER NOT NULL, pagina_fim INTEGER NOT NULL, campos_json TEXT
);

-- o texto do chunk é substr(atos.texto, inicio + 1, fim - inicio)
CREATE TABLE chunks (
  id INTEGER PRIMARY KEY, ato_id TEXT NOT NULL REFERENCES atos(id),
  ordem INTEGER NOT NULL, inicio INTEGER NOT NULL, fim INTEGER NOT NULL
);
CREATE INDEX idx_chunks_ato ON chunks(ato_id);

-- rowid = chunks.id; guarda só os radicais (contentless)
CREATE VIRTUAL TABLE chunks_fts USING fts5(
  texto_stem, content='', tokenize='unicode61 remove_diacritics 2'
);

-- rowid = chunks.id; vetores normalizados, distância de cosseno
CREATE VIRTUAL TABLE chunks_vec USING vec0(
  embedding float[{dimensao}] distance_metric=cosine,
  municipio_id text, tipo text, data text
);

CREATE TABLE alertas_recentes (tema_slug TEXT, ato_id TEXT, casou_em TEXT);
"""


def conectar(caminho: Path | str, *, somente_leitura: bool = False) -> sqlite3.Connection:
    """Conexão com a extensão sqlite-vec carregada."""
    if somente_leitura:
        conexao = sqlite3.connect(f"file:{Path(caminho).as_posix()}?mode=ro", uri=True)
    else:
        conexao = sqlite3.connect(caminho)
    conexao.enable_load_extension(True)
    sqlite_vec.load(conexao)
    conexao.enable_load_extension(False)
    return conexao


def abrir(caminho: Path | str) -> sqlite3.Connection:
    """Abre um índice pronto, só para leitura. Esquema diferente é erro, não migração."""
    if not Path(caminho).exists():
        raise IndiceIndisponivelError(f"índice não encontrado: {caminho}")
    conexao = conectar(caminho, somente_leitura=True)
    try:
        linha = conexao.execute("SELECT valor FROM meta WHERE chave = 'versao_esquema'").fetchone()
    except sqlite3.DatabaseError as erro:
        conexao.close()
        raise IndiceIndisponivelError(f"arquivo sem esquema de índice: {caminho}") from erro
    if linha is None or linha[0] != VERSAO_ESQUEMA:
        conexao.close()
        raise IndiceIndisponivelError(
            f"índice com esquema {linha[0] if linha else '?'}, esperado {VERSAO_ESQUEMA}: {caminho}"
        )
    return conexao


def meta(conexao: sqlite3.Connection) -> dict[str, str]:
    return {str(k): str(v) for k, v in conexao.execute("SELECT chave, valor FROM meta")}
