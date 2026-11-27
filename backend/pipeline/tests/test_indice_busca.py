"""Spec 03: construção do índice e busca, sobre um índice mini gerado aqui (sem rede, sem
modelo: `EmbedderHash`)."""

import itertools
import json
import sqlite3
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from diarios_core import warehouse
from diarios_core.busca import esquema
from diarios_core.busca.buscador import Buscador, ConsultaBusca, ModeloIncompativelError
from diarios_core.busca.embedder import EmbedderHash
from diarios_core.busca.fusao import ConsultaInvalidaError
from diarios_core.contrato import ModoBusca, TipoAto
from diarios_pipeline.cli_busca import app as app_busca
from diarios_pipeline.indice.construir import ConfigIndice, construir_indice

# (edicao, municipio_id, municipio, uf, data, qualidade,
#  [(id, tipo, titulo, texto, pagina, campos)])
EDICOES: list[
    tuple[str, str, str, str, str, float, list[tuple[str, str, str, str, int, str | None]]]
] = [
    (
        "dionet:3304557:1",
        "3304557",
        "Rio de Janeiro",
        "RJ",
        "2025-11-03",
        0.9,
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
                "rj-portaria",
                "portaria",
                "PORTARIA Nº 10/2025",
                "PORTARIA Nº 10/2025\nNomeia servidor para a merenda escolar.",
                5,
                None,
            ),
            (
                "rj-obra",
                "licitacao",
                "AVISO DE LICITAÇÃO - CONCORRÊNCIA Nº 3/2025",
                "AVISO DE LICITAÇÃO - CONCORRÊNCIA Nº 3/2025\nObjeto: recapeamento asfáltico e "
                "pavimentação de vias.",
                6,
                "{json inválido",
            ),
        ],
    ),
    (
        "dionet:1100114:2",
        "1100114",
        "Jaru",
        "RO",
        "2025-11-10",
        0.8,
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
    (
        "dionet:5003207:3",
        "5003207",
        "Corumbá",
        "MS",
        "2025-12-01",
        0.95,
        [
            (
                "cor-ponte",
                "licitacao",
                "AVISO DE LICITAÇÃO - PREGÃO ELETRÔNICO Nº 8/2025",
                "AVISO DE LICITAÇÃO - PREGÃO ELETRÔNICO Nº 8/2025\nObjeto: reforma da ponte sobre "
                "o rio e drenagem pluvial.",
                1,
                None,
            ),
        ],
    ),
    (  # qualidade abaixo do limiar: fica fora do índice (R03.3)
        "dionet:5003207:4",
        "5003207",
        "Corumbá",
        "MS",
        "2025-12-02",
        0.3,
        [("cor-ocr-ruim", "licitacao", "AVISO", "AVISO merenda escolar ruído", 1, None)],
    ),
]


def _warehouse(caminho: Path) -> Path:
    conexao = warehouse.criar(caminho)
    with conexao:
        for edicao_id, mun_id, mun, uf, data, qualidade, atos in EDICOES:
            conexao.execute(
                "INSERT INTO edicoes (id, fonte, municipio_id, municipio_nome, uf, data, url_pdf, "
                "qualidade_texto, metodo_extracao, versao_ingestao, ingerida_em) VALUES "
                "(?, 'dionet', ?, ?, ?, ?, ?, ?, 'nativo', '1', '2026-01-01')",
                (
                    edicao_id,
                    mun_id,
                    mun,
                    uf,
                    data,
                    f"https://x.invalid/{mun_id}.pdf#page=1",
                    qualidade,
                ),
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


@pytest.fixture(scope="module")
def indice(tmp_path_factory: pytest.TempPathFactory) -> Path:
    pasta = tmp_path_factory.mktemp("mini")
    destino = pasta / "index.sqlite"
    construir_indice(_warehouse(pasta / "w.sqlite"), destino, EmbedderHash())
    return destino


@pytest.fixture
def buscador(indice: Path) -> Buscador:
    return Buscador(indice, EmbedderHash())


def _ids(b: Buscador, **kw: object) -> list[str]:
    return [r.ato_id for r in b.buscar(ConsultaBusca(**kw)).resultados]  # type: ignore[arg-type]


# --- construção (R03.2, R03.3, R03.16) ---


def test_r03_3_so_tipos_indexados_e_qualidade_acima_do_limiar(indice: Path) -> None:
    c = esquema.abrir(indice)
    atos = {r[0] for r in c.execute("SELECT id FROM atos")}
    assert atos == {"rj-merenda", "rj-obra", "jaru-transporte", "jaru-merenda", "cor-ponte"}
    n_chunks = c.execute("SELECT count(*) FROM chunks").fetchone()[0]
    assert c.execute("SELECT count(*) FROM chunks_vec").fetchone()[0] == n_chunks


def test_r03_2_meta_registra_versoes_hash_e_contagens(indice: Path) -> None:
    meta = esquema.meta(esquema.abrir(indice))
    assert meta["versao_esquema"] == esquema.VERSAO_ESQUEMA
    assert meta["modelo_embedding"] == "hash-384"
    assert meta["n_atos"] == "5" and meta["n_edicoes"] == "3"
    assert len(meta["hash_warehouse"]) == 64
    assert {"gerado_em", "n_chunks", "dimensao", "estrategia"} <= meta.keys()


def _conteudo(caminho: Path) -> list[object]:
    c = esquema.abrir(caminho)
    tabelas = [
        "SELECT * FROM edicoes ORDER BY id",
        "SELECT * FROM atos ORDER BY id",
        "SELECT * FROM chunks ORDER BY id",
        "SELECT chave, valor FROM meta WHERE chave <> 'gerado_em' ORDER BY chave",
    ]
    return [c.execute(sql).fetchall() for sql in tabelas]


def test_r03_2_construcao_deterministica(tmp_path: Path) -> None:
    w = _warehouse(tmp_path / "w.sqlite")
    a = construir_indice(w, tmp_path / "a.sqlite", EmbedderHash())
    b = construir_indice(w, tmp_path / "b.sqlite", EmbedderHash())
    assert _conteudo(a.destino) == _conteudo(b.destino)
    assert not (tmp_path / "a.sqlite.tmp").exists()


def test_r03_16_relatorio_de_tamanho(tmp_path: Path) -> None:
    rel = construir_indice(_warehouse(tmp_path / "w.sqlite"), tmp_path / "i.sqlite", EmbedderHash())
    assert rel.tamanho_bytes == (tmp_path / "i.sqlite").stat().st_size
    assert rel.dentro_da_meta
    assert rel.tamanho_por_tabela == {} or "atos" in rel.tamanho_por_tabela


def test_r04_9_indice_com_janela_fixa(tmp_path: Path) -> None:
    destino = tmp_path / "j.sqlite"
    rel = construir_indice(
        _warehouse(tmp_path / "w.sqlite"),
        destino,
        EmbedderHash(),
        ConfigIndice(estrategia="janela_fixa"),
    )
    assert rel.n_chunks > 0
    assert esquema.meta(esquema.abrir(destino))["estrategia"] == "janela_fixa"
    assert _ids(Buscador(destino, EmbedderHash()), q="ponte drenagem")[0] == "cor-ponte"


# --- busca ---

CONSULTAS_CONHECIDAS = [
    ("merenda escolar", {"rj-merenda", "jaru-merenda"}),
    ("transporte escolar zona rural", {"jaru-transporte"}),
    ("pavimentação asfáltica", {"rj-obra"}),
    ("reforma de ponte", {"cor-ponte"}),
]


@pytest.mark.parametrize(("consulta", "esperados"), CONSULTAS_CONHECIDAS)
def test_r03_suite_de_consultas_conhecidas_top5(
    buscador: Buscador, consulta: str, esperados: set[str]
) -> None:
    assert esperados <= set(_ids(buscador, q=consulta, limite=5))


@pytest.mark.parametrize("modo", list(ModoBusca))
def test_r03_13_modos_isolados(buscador: Buscador, modo: ModoBusca) -> None:
    resposta = buscador.buscar(ConsultaBusca(q="transporte escolar", modo=modo, debug=True))
    assert resposta.modo == modo
    assert resposta.debug is not None
    for r in resposta.resultados:
        if modo == ModoBusca.BM25:
            assert r.scores.posicao_vetorial is None
        if modo == ModoBusca.VETORIAL:
            assert r.scores.posicao_bm25 is None
    if modo == ModoBusca.BM25:
        assert (
            resposta.debug.n_candidatos_vetorial == 0
            and "embedding" not in resposta.debug.latencia_ms
        )


FILTROS: Sequence[dict[str, object]] = [
    {"municipios": ("1100114",)},
    {"municipios": ("3304557", "5003207")},
    {"tipos": (TipoAto.CONTRATO,)},
    {"data_inicio": date(2025, 11, 5)},
    {"data_fim": date(2025, 11, 5)},
    {"municipios": ("3304557",), "tipos": (TipoAto.LICITACAO,), "data_inicio": date(2025, 11, 1)},
]


@pytest.mark.parametrize("filtro_vetorial", ["metadados", "sobrebusca"])
@pytest.mark.parametrize(
    ("filtro", "modo", "q"),
    list(
        itertools.product(
            FILTROS, list(ModoBusca), ["merenda escolar", "contrato de transporte", "ponte rio"]
        )
    ),
)
def test_r03_7_nenhum_resultado_viola_o_filtro(
    indice: Path, filtro_vetorial: str, filtro: dict[str, object], modo: ModoBusca, q: str
) -> None:
    b = Buscador(indice, EmbedderHash(), filtro_vetorial=filtro_vetorial)  # type: ignore[arg-type]
    resposta = b.buscar(ConsultaBusca(q=q, modo=modo, **filtro))  # type: ignore[arg-type]
    for r in resposta.resultados:
        if "municipios" in filtro:
            assert r.municipio.id in filtro["municipios"]  # type: ignore[operator]
        if "tipos" in filtro:
            assert r.tipo in filtro["tipos"]  # type: ignore[operator]
        if "data_inicio" in filtro:
            assert r.data >= filtro["data_inicio"]  # type: ignore[operator]
        if "data_fim" in filtro:
            assert r.data <= filtro["data_fim"]  # type: ignore[operator]


def test_r03_6_as_duas_estrategias_de_filtro_concordam(indice: Path) -> None:
    for filtro in FILTROS:
        a = _ids(
            Buscador(indice, EmbedderHash(), filtro_vetorial="metadados"),
            q="merenda",
            modo=ModoBusca.VETORIAL,
            **filtro,
        )
        b = _ids(
            Buscador(indice, EmbedderHash(), filtro_vetorial="sobrebusca"),
            q="merenda",
            modo=ModoBusca.VETORIAL,
            **filtro,
        )
        assert a == b, filtro


def test_r03_14_mesma_consulta_mesma_ordem(buscador: Buscador) -> None:
    ordens = {tuple(_ids(buscador, q="merenda escolar contrato")) for _ in range(5)}
    assert len(ordens) == 1


def test_r03_9_um_resultado_por_ato(buscador: Buscador) -> None:
    ids = _ids(buscador, q="aviso de licitação pregão eletrônico objeto")
    assert len(ids) == len(set(ids))


def test_r03_12_hidratacao(buscador: Buscador) -> None:
    r = buscador.buscar(ConsultaBusca(q="merenda escolar rede municipal", limite=1)).resultados[0]
    assert r.ato_id == "rj-merenda"
    assert r.municipio.nome == "Rio de Janeiro" and r.municipio.uf == "RJ"
    assert r.url_pdf == "https://x.invalid/3304557.pdf#page=4"
    assert r.campos is not None and r.campos.tipo == "licitacao"
    assert any(t.destaque for t in r.snippet)


def test_r03_12_campos_invalidos_viram_none(buscador: Buscador) -> None:
    r = buscador.buscar(ConsultaBusca(q="recapeamento asfáltico", limite=1)).resultados[0]
    assert r.ato_id == "rj-obra" and r.campos is None


def test_r03_17_latencia_por_estagio_com_debug(buscador: Buscador) -> None:
    resposta = buscador.buscar(ConsultaBusca(q="merenda", debug=True))
    assert resposta.debug is not None
    assert set(resposta.debug.latencia_ms) == {
        "normalizacao",
        "embedding",
        "bm25",
        "vetorial",
        "fusao",
        "hidratacao",
    }
    assert resposta.debug.consulta_normalizada == "merend"
    assert buscador.buscar(ConsultaBusca(q="merenda")).debug is None


class _RerankInverso:
    """Reranker falso: prefere o texto mais curto."""

    @property
    def nome(self) -> str:
        return "inverso"

    def pontuar(self, consulta: str, textos: Sequence[str]) -> list[float]:
        assert all(" | " in t.split("\n", 1)[0] for t in textos)  # contexto na primeira linha
        return [-float(len(t)) for t in textos]


def test_r03_10_rerank_reordena_e_preenche_score(indice: Path) -> None:
    b = Buscador(indice, EmbedderHash(), _RerankInverso(), n_rerank=3)
    sem = b.buscar(ConsultaBusca(q="objeto contrato licitação merenda transporte"))
    com = b.buscar(ConsultaBusca(q="objeto contrato licitação merenda transporte", rerank=True))
    assert com.rerank_aplicado and not sem.rerank_aplicado
    notas = [r.scores.rerank for r in com.resultados[:3]]
    assert all(n is not None for n in notas)
    assert notas == sorted(notas, reverse=True)  # type: ignore[type-var]
    assert {r.ato_id for r in com.resultados[:3]} == {r.ato_id for r in sem.resultados[:3]}
    assert all(r.scores.rerank is None for r in com.resultados[3:])


def test_r03_10_sem_reranker_nao_aplica(buscador: Buscador) -> None:
    assert not buscador.buscar(ConsultaBusca(q="merenda", rerank=True)).rerank_aplicado


def test_r03_5_consulta_sem_termos(buscador: Buscador) -> None:
    with pytest.raises(ConsultaInvalidaError):
        buscador.buscar(ConsultaBusca(q="de para a"))


def test_r03_2_modelo_diferente_do_indice_e_erro(indice: Path) -> None:
    with pytest.raises(ModeloIncompativelError):
        Buscador(indice, EmbedderHash(dimensao=128))


def test_r03_15_cli_search(indice: Path) -> None:
    resultado = CliRunner().invoke(
        app_busca,
        ["search", "transporte escolar", "--indice", str(indice), "--tipo", "contrato", "--debug"],
    )
    assert resultado.exit_code == 0, resultado.output
    assert "EXTRATO DO CONTRATO Nº 120/2025" in resultado.output
    assert "latência:" in resultado.output
    invalida = CliRunner().invoke(app_busca, ["search", "de a", "--indice", str(indice)])
    assert invalida.exit_code != 0


def test_r03_15_cli_sem_indice(tmp_path: Path) -> None:
    resultado = CliRunner().invoke(
        app_busca, ["search", "x", "--indice", str(tmp_path / "n.sqlite")]
    )
    assert resultado.exit_code != 0
    assert "não encontrado" in resultado.output


def test_indice_somente_leitura(indice: Path) -> None:
    with pytest.raises(sqlite3.OperationalError):
        esquema.abrir(indice).execute("DELETE FROM atos")
