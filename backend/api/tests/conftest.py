"""Índice mini para os testes de contrato da API (spec 02), gerado aqui a partir de um
warehouse sintético, com o `EmbedderHash` (sem rede, sem modelo)."""

import json
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from diarios_api.config import Configuracao
from diarios_api.main import criar_app
from diarios_core import warehouse
from diarios_core.busca.embedder import EmbedderHash
from diarios_pipeline.indice.construir import ConfigIndice, construir_indice

# (edicao, municipio_id, municipio, uf, data, [(id, tipo, titulo, texto, pagina, campos)])
Ato = tuple[str, str, str, str, int, str | None]
EDICOES: list[tuple[str, str, str, str, str, list[Ato]]] = [
    (
        "dionet:3304557:1",
        "3304557",
        "Rio de Janeiro",
        "RJ",
        "2025-11-03",
        [
            (
                "rj-merenda",
                "licitacao",
                "AVISO DE LICITAÇÃO - PREGÃO ELETRÔNICO Nº 12/2025",
                "AVISO DE LICITAÇÃO - PREGÃO ELETRÔNICO Nº 12/2025\nObjeto: aquisição de gêneros "
                "alimentícios para a merenda escolar da rede municipal de ensino.",
                4,
                json.dumps(
                    {
                        "tipo": "licitacao",
                        "moeda": "BRL",
                        "modalidade": "pregao_eletronico",
                        "valor_estimado_centavos": 125000000,
                    }
                ),
            ),
            (
                "rj-obra",
                "licitacao",
                "AVISO DE LICITAÇÃO - CONCORRÊNCIA Nº 3/2025",
                "AVISO DE LICITAÇÃO - CONCORRÊNCIA Nº 3/2025\nObjeto: recapeamento asfáltico e "
                "pavimentação de vias.",
                6,
                None,
            ),
        ],
    ),
    (
        "dionet:1100114:2",
        "1100114",
        "Jaru",
        "RO",
        "2025-11-10",
        [
            (
                "jaru-transporte",
                "contrato",
                "EXTRATO DO CONTRATO Nº 120/2025",
                "EXTRATO DO CONTRATO Nº 120/2025\nObjeto: contratação de empresa para transporte "
                "escolar de alunos da zona rural.",
                2,
                None,
            ),
            (
                "jaru-merenda",
                "contrato",
                "EXTRATO DO CONTRATO Nº 121/2025",
                "EXTRATO DO CONTRATO Nº 121/2025\nObjeto: fornecimento de merenda para as escolas "
                "municipais.",
                3,
                None,
            ),
        ],
    ),
]


def _warehouse(caminho: Path) -> Path:
    conexao = warehouse.criar(caminho)
    with conexao:
        for edicao_id, mun_id, mun, uf, data, atos in EDICOES:
            conexao.execute(
                "INSERT INTO edicoes (id, fonte, municipio_id, municipio_nome, uf, data, url_pdf, "
                "qualidade_texto, metodo_extracao, versao_ingestao, ingerida_em) VALUES "
                "(?, 'dionet', ?, ?, ?, ?, ?, 0.9, 'nativo', '1', '2026-01-01')",
                (edicao_id, mun_id, mun, uf, data, f"https://x.invalid/{mun_id}.pdf"),
            )
            for ordem, (ato_id, tipo, titulo, texto, pagina, campos) in enumerate(atos):
                conexao.execute(
                    "INSERT INTO atos (id, edicao_id, ordem, tipo, titulo, texto, pagina_inicio, "
                    "pagina_fim, metodo_segmentacao, versao_segmentacao, campos_json) VALUES "
                    "(?, ?, ?, ?, ?, ?, ?, ?, 'cabecalho', '1', ?)",
                    (ato_id, edicao_id, ordem, tipo, titulo, texto, pagina, pagina, campos),
                )
    conexao.close()
    return caminho


@pytest.fixture(scope="session")
def indice_mini(tmp_path_factory: pytest.TempPathFactory) -> Path:
    pasta = tmp_path_factory.mktemp("indice_api")
    destino = pasta / "index.sqlite"
    construir_indice(
        _warehouse(pasta / "warehouse.sqlite"), destino, EmbedderHash(), ConfigIndice()
    )
    return destino


@pytest.fixture
def config(indice_mini: Path, tmp_path: Path) -> Configuracao:
    return Configuracao(
        index_path=indice_mini,
        eval_summary_path=tmp_path / "sem_resumo.json",
        rate_limit_search=1000,
    )


FabricaCliente = Callable[..., TestClient]


@pytest.fixture
def novo_cliente() -> Iterator[FabricaCliente]:
    """Cria um TestClient com o lifespan rodado (carga síncrona) e o fecha no fim."""
    abertos: list[TestClient] = []

    def _criar(config: Configuracao, **kw: object) -> TestClient:
        kw.setdefault("carga_em_segundo_plano", False)
        app: FastAPI = criar_app(config, **kw)  # type: ignore[arg-type]
        cliente = TestClient(app, raise_server_exceptions=False)
        cliente.__enter__()
        abertos.append(cliente)
        return cliente

    yield _criar
    for cliente in abertos:
        cliente.__exit__(None, None, None)


@pytest.fixture
def cliente(config: Configuracao, novo_cliente: FabricaCliente) -> TestClient:
    return novo_cliente(config)
