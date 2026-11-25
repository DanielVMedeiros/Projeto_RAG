"""R00.7: criação do warehouse, `schema_versao` e migrações numeradas."""

import sqlite3
from pathlib import Path

import pytest

from diarios_core import warehouse
from diarios_core.warehouse import Migracao, WarehouseError

TABELAS = {"meta", "edicoes", "paginas", "atos", "extracoes_cache", "alertas_envios"}


def _tabelas(conexao: sqlite3.Connection) -> set[str]:
    linhas = conexao.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {linha[0] for linha in linhas}


def test_r00_7_criar_aplica_ddl_e_grava_versao(tmp_path: Path) -> None:
    with warehouse.criar(tmp_path / "w.sqlite") as conexao:
        assert _tabelas(conexao) == TABELAS
        assert warehouse.versao_arquivo(conexao) == warehouse.versao_codigo()


def test_r00_7_criar_e_idempotente(tmp_path: Path) -> None:
    caminho = tmp_path / "w.sqlite"
    warehouse.criar(caminho).close()
    with warehouse.criar(caminho) as conexao:
        linhas = conexao.execute("SELECT chave, valor FROM meta").fetchall()
        assert [tuple(linha) for linha in linhas] == [
            ("schema_versao", str(warehouse.versao_codigo()))
        ]


def test_r00_7_abrir_aplica_migracoes_pendentes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    caminho = tmp_path / "w.sqlite"
    warehouse.criar(caminho).close()

    originais = warehouse.carregar_migracoes()
    nova = Migracao(len(originais) + 1, "9999_teste.sql", "ALTER TABLE atos ADD COLUMN x TEXT;")
    monkeypatch.setattr(warehouse, "carregar_migracoes", lambda: [*originais, nova])

    with warehouse.abrir(caminho) as conexao:
        colunas = {linha[1] for linha in conexao.execute("PRAGMA table_info(atos)")}
        assert "x" in colunas
        assert warehouse.versao_arquivo(conexao) == nova.versao


def test_r00_7_migracao_com_erro_nao_avanca_versao(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    caminho = tmp_path / "w.sqlite"
    warehouse.criar(caminho).close()
    originais = warehouse.carregar_migracoes()
    quebrada = Migracao(len(originais) + 1, "x", "CREATE TABLE ok (a);\nSELECT * FROM inexistente;")
    monkeypatch.setattr(warehouse, "carregar_migracoes", lambda: [*originais, quebrada])

    with pytest.raises(sqlite3.OperationalError):
        warehouse.abrir(caminho)
    monkeypatch.undo()
    with warehouse.abrir(caminho) as conexao:
        assert warehouse.versao_arquivo(conexao) == len(originais)
        assert "ok" not in _tabelas(conexao)


def test_r00_7_arquivo_mais_novo_que_codigo_falha(tmp_path: Path) -> None:
    caminho = tmp_path / "w.sqlite"
    with warehouse.criar(caminho) as conexao:
        conexao.execute("UPDATE meta SET valor = '999' WHERE chave = 'schema_versao'")
    with pytest.raises(WarehouseError, match="mais nova"):
        warehouse.abrir(caminho)


def test_r00_7_abrir_arquivo_inexistente_falha(tmp_path: Path) -> None:
    with pytest.raises(WarehouseError, match="não encontrado"):
        warehouse.abrir(tmp_path / "nada.sqlite")


def test_r00_7_migracoes_empacotadas_sao_contiguas() -> None:
    versoes = [m.versao for m in warehouse.carregar_migracoes()]
    assert versoes == list(range(1, len(versoes) + 1))


def test_conexao_somente_leitura_recusa_escrita(tmp_path: Path) -> None:
    caminho = tmp_path / "w.sqlite"
    warehouse.criar(caminho).close()
    conexao = warehouse.conectar(caminho, somente_leitura=True)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        conexao.execute("INSERT INTO meta VALUES ('a', 'b')")
    conexao.close()


def test_chaves_estrangeiras_ligadas(tmp_path: Path) -> None:
    with warehouse.criar(tmp_path / "w.sqlite") as conexao, pytest.raises(sqlite3.IntegrityError):
        conexao.execute("INSERT INTO paginas VALUES ('inexistente', 1, 'x')")
