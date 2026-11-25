"""Criação, migração e conexão do warehouse (R00.7).

As migrações ficam em `diarios_core/migracoes/NNNN_descricao.sql`. A versão do
esquema é o maior `NNNN` disponível. `criar` aplica todas em ordem; `abrir`
aplica só as que faltam. Cada migração roda numa transação junto com a
atualização de `meta.schema_versao`, então uma falha não deixa o arquivo pela metade.
"""

import re
import sqlite3
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

_PADRAO_MIGRACAO = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")


class WarehouseError(RuntimeError):
    """Erro de estado do warehouse (arquivo ausente, versão mais nova que o código etc.)."""


@dataclass(frozen=True, slots=True)
class Migracao:
    versao: int
    nome: str
    sql: str


def carregar_migracoes() -> list[Migracao]:
    """Lê as migrações empacotadas, em ordem, e valida a numeração contígua a partir de 1."""
    pasta = resources.files("diarios_core") / "migracoes"
    migracoes: list[Migracao] = []
    for item in pasta.iterdir():
        casamento = _PADRAO_MIGRACAO.match(item.name)
        if casamento is None:
            continue
        migracoes.append(
            Migracao(int(casamento.group(1)), item.name, item.read_text(encoding="utf-8"))
        )
    migracoes.sort(key=lambda m: m.versao)
    esperadas = list(range(1, len(migracoes) + 1))
    if [m.versao for m in migracoes] != esperadas:
        raise WarehouseError(f"migrações fora de sequência: {[m.nome for m in migracoes]}")
    return migracoes


def versao_codigo() -> int:
    """Versão de esquema que este código espera."""
    return len(carregar_migracoes())


def conectar(path: Path | str, *, somente_leitura: bool = False) -> sqlite3.Connection:
    """Abre uma conexão com chaves estrangeiras ligadas e linhas acessíveis por nome."""
    caminho = Path(path)
    if somente_leitura:
        conexao = sqlite3.connect(f"{caminho.resolve().as_uri()}?mode=ro", uri=True)
    else:
        conexao = sqlite3.connect(caminho)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


def versao_arquivo(conexao: sqlite3.Connection) -> int:
    """Versão gravada em `meta.schema_versao`; 0 para um arquivo vazio."""
    tem_meta = conexao.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'meta'"
    ).fetchone()
    if tem_meta is None:
        return 0
    linha = conexao.execute("SELECT valor FROM meta WHERE chave = 'schema_versao'").fetchone()
    return 0 if linha is None else int(linha[0])


def migrar(conexao: sqlite3.Connection) -> int:
    """Aplica as migrações pendentes e devolve a versão final. Idempotente."""
    atual = versao_arquivo(conexao)
    migracoes = carregar_migracoes()
    if atual > len(migracoes):
        raise WarehouseError(
            f"warehouse na versão {atual}, mais nova que o código ({len(migracoes)})"
        )
    for migracao in migracoes[atual:]:
        # executescript faz COMMIT implícito; por isso o BEGIN/COMMIT fica no próprio script.
        conexao.executescript(
            "BEGIN;\n"
            f"{migracao.sql}\n"
            "INSERT INTO meta (chave, valor) VALUES ('schema_versao', "
            f"'{migracao.versao}') "
            "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor;\n"
            "COMMIT;"
        )
    return versao_arquivo(conexao)


def criar(path: Path | str) -> sqlite3.Connection:
    """Cria o warehouse (ou completa um existente) e devolve a conexão aberta."""
    caminho = Path(path)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = conectar(caminho)
    try:
        migrar(conexao)
    except BaseException:
        conexao.close()
        raise
    return conexao


def abrir(path: Path | str) -> sqlite3.Connection:
    """Abre um warehouse existente, aplicando migrações se o arquivo estiver atrasado."""
    caminho = Path(path)
    if not caminho.exists():
        raise WarehouseError(f"warehouse não encontrado: {caminho}")
    conexao = conectar(caminho)
    try:
        if versao_arquivo(conexao) == 0:
            raise WarehouseError(f"arquivo sem esquema do warehouse: {caminho}")
        migrar(conexao)
    except BaseException:
        conexao.close()
        raise
    return conexao
