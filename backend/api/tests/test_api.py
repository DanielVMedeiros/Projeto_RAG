"""Spec 02: contrato e bordas da API sobre o índice mini (conftest)."""

import io
import json
import logging
import os
import shutil
import stat
import threading
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from diarios_api.cache import EmbedderComCache
from diarios_api.config import Configuracao
from diarios_api.estado import Modelos, carregar_modelos
from diarios_api.logs import MAX_CONSULTA_LOG, FormatoJson, HashIp
from diarios_api.taxa import LimitadorTaxa
from diarios_core.busca.embedder import EmbedderHash, Vetores
from diarios_core.contrato import AtoDetalhe, MunicipioCobertura, RespostaBusca, Saude

from .conftest import FabricaCliente

RAIZ = Path(__file__).resolve().parents[3]
CPF_VALIDO = "529.982.247-25"


def _erro(resposta: object, codigo: str) -> None:
    corpo = resposta.json()  # type: ignore[attr-defined]
    assert set(corpo) == {"codigo", "mensagem"}
    assert corpo["codigo"] == codigo


# --- R02.3 e /health -------------------------------------------------------------------


def test_r02_3_health_ok_depois_da_carga(cliente: TestClient) -> None:
    resposta = cliente.get("/health")
    assert resposta.status_code == 200
    saude = Saude.model_validate(resposta.json())
    assert saude.status == "ok"
    assert saude.n_atos == 4
    assert saude.modelos["embedding"].startswith("hash-384@")


def test_r02_3_health_503_iniciando_enquanto_os_modelos_carregam(
    config: Configuracao, novo_cliente: FabricaCliente
) -> None:
    liberar = threading.Event()

    def carregar_devagar(c: Configuracao) -> Modelos:
        liberar.wait(10)
        return carregar_modelos(c)

    cliente = novo_cliente(config, carregar=carregar_devagar, carga_em_segundo_plano=True)
    recursos = cliente.app.state.recursos  # type: ignore[attr-defined]
    for _ in range(200):  # o meta é lido antes dos modelos
        if recursos.meta is not None:
            break
        threading.Event().wait(0.01)
    iniciando = cliente.get("/health")
    assert iniciando.status_code == 503
    assert iniciando.json()["status"] == "iniciando"
    _erro(cliente.get("/search", params={"q": "merenda"}), "indice_indisponivel")
    liberar.set()
    assert recursos.aguardar(10)
    assert cliente.get("/health").status_code == 200
    assert cliente.get("/search", params={"q": "merenda"}).status_code == 200


def test_r02_3_indice_ausente_responde_503_com_erro_api(
    config: Configuracao, novo_cliente: FabricaCliente, tmp_path: Path
) -> None:
    cliente = novo_cliente(replace(config, index_path=tmp_path / "nao_existe.sqlite"))
    for rota in ("/health", "/search?q=merenda", "/municipios", "/atos/rj-merenda"):
        resposta = cliente.get(rota)
        assert resposta.status_code == 503, rota
        _erro(resposta, "indice_indisponivel")


# --- /search ---------------------------------------------------------------------------


def test_r02_1_busca_devolve_resposta_do_contrato(cliente: TestClient) -> None:
    resposta = cliente.get("/search", params={"q": "merenda escolar"})
    assert resposta.status_code == 200
    busca = RespostaBusca.model_validate(resposta.json())
    por_id = {r.ato_id: r for r in busca.resultados}
    assert {"rj-merenda", "jaru-merenda"} <= set(por_id)
    assert por_id["rj-merenda"].url_pdf.endswith("#page=4")
    assert por_id["rj-merenda"].campos is not None
    assert busca.debug is None  # só com debug=true


def test_r02_1_filtros_e_debug(cliente: TestClient) -> None:
    resposta = cliente.get(
        "/search",
        params=[
            ("q", "merenda"),
            ("municipio_id", "1100114"),
            ("tipo", "contrato"),
            ("data_inicio", "2025-11-01"),
            ("data_fim", "2025-11-30"),
            ("modo", "bm25"),
            ("limite", "5"),
            ("debug", "true"),
        ],
    )
    assert resposta.status_code == 200
    busca = RespostaBusca.model_validate(resposta.json())
    assert [r.ato_id for r in busca.resultados] == ["jaru-merenda"]
    assert busca.modo == "bm25"
    assert busca.debug is not None and "bm25" in busca.debug.latencia_ms


@pytest.mark.parametrize(
    "params",
    [
        {"q": "a"},
        {"q": "x" * 301},
        {"q": "merenda", "limite": "0"},
        {"q": "merenda", "limite": "21"},
        {"q": "merenda", "data_inicio": "03/11/2025"},
        {"q": "merenda", "tipo": "edital"},
        {"q": "merenda", "modo": "magico"},
        {"q": "merenda", "data_inicio": "2025-12-01", "data_fim": "2025-11-01"},
        {"q": "de a o"},  # só stopwords: sem termos pesquisáveis
        {},
    ],
)
def test_r02_2_entrada_invalida_vira_422_consulta_invalida(
    cliente: TestClient, params: dict[str, str]
) -> None:
    resposta = cliente.get("/search", params=params)
    assert resposta.status_code == 422
    _erro(resposta, "consulta_invalida")


def test_r02_2_no_maximo_20_municipios(cliente: TestClient) -> None:
    vinte: list[tuple[str, str | int | float | bool | None]] = [("q", "merenda")]
    vinte += [("municipio_id", str(3300000 + i)) for i in range(20)]
    assert cliente.get("/search", params=vinte).status_code == 200
    resposta = cliente.get("/search", params=[*vinte, ("municipio_id", "1100114")])
    assert resposta.status_code == 422
    _erro(resposta, "consulta_invalida")


def test_r02_2_limites_aceitos(cliente: TestClient) -> None:
    for params in ({"q": "ab", "limite": "1"}, {"q": "x" * 300, "limite": "20"}):
        assert cliente.get("/search", params=params).status_code == 200


# --- R02.4 cache de embeddings ---------------------------------------------------------


class _Contador(EmbedderHash):
    def __init__(self) -> None:
        super().__init__()
        self.chamadas = 0

    def embed_query(self, texto: str) -> Vetores:
        self.chamadas += 1
        return super().embed_query(texto)


def test_r02_4_cache_chaveado_pela_consulta_normalizada() -> None:
    base = _Contador()
    cache = EmbedderComCache(base, tamanho=2)
    a = cache.embed_query("Merenda Escolar")
    b = cache.embed_query("merenda escolar!")
    assert base.chamadas == 1 and np.array_equal(a, b) and cache.acertos == 1
    cache.embed_query("transporte")
    cache.embed_query("obra")  # passa do tamanho: sai a menos usada (merenda)
    assert len(cache) == 2
    cache.embed_query("merenda escolar")
    assert base.chamadas == 4


def test_r02_4_api_usa_o_cache(cliente: TestClient) -> None:
    cliente.get("/search", params={"q": "merenda escolar"})
    cliente.get("/search", params={"q": "MERENDA escolar"})
    embedder = cliente.app.state.recursos.modelos.embedder  # type: ignore[attr-defined]
    assert isinstance(embedder, EmbedderComCache)
    assert embedder.acertos >= 1


# --- R02.5 rate limit ------------------------------------------------------------------


def test_r02_5_rate_limit_responde_429_com_retry_after(
    config: Configuracao, novo_cliente: FabricaCliente
) -> None:
    cliente = novo_cliente(replace(config, rate_limit_search=2))
    assert cliente.get("/search", params={"q": "merenda"}).status_code == 200
    assert cliente.get("/search", params={"q": "a"}).status_code == 422  # conta também
    resposta = cliente.get("/search", params={"q": "merenda"})
    assert resposta.status_code == 429
    assert 1 <= int(resposta.headers["Retry-After"]) <= 60
    _erro(resposta, "limite_de_taxa")
    assert cliente.get("/municipios").status_code == 200  # só /search é limitado


def test_r02_5_janela_deslizante_libera_depois_de_60_s() -> None:
    agora = [0.0]
    limitador = LimitadorTaxa(2, relogio=lambda: agora[0])
    assert limitador.registrar("ip") is None
    agora[0] = 30.0
    assert limitador.registrar("ip") is None
    assert limitador.registrar("ip") == 30
    assert limitador.registrar("outro") is None
    agora[0] = 60.0
    assert limitador.registrar("ip") is None  # o primeiro acesso saiu da janela


# --- R02.6 CORS -------------------------------------------------------------------------


def test_r02_6_cors_so_para_origens_configuradas(
    config: Configuracao, novo_cliente: FabricaCliente
) -> None:
    cliente = novo_cliente(replace(config, cors_origins=("https://diarios.exemplo",)))
    ok = cliente.get("/municipios", headers={"Origin": "https://diarios.exemplo"})
    assert ok.headers["access-control-allow-origin"] == "https://diarios.exemplo"
    outra = cliente.get("/municipios", headers={"Origin": "https://mal.exemplo"})
    assert "access-control-allow-origin" not in outra.headers
    preflight = cliente.options(
        "/search",
        headers={"Origin": "https://mal.exemplo", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in preflight.headers


# --- R02.7 logs -------------------------------------------------------------------------


@pytest.fixture
def linhas_de_log() -> object:
    saida = io.StringIO()
    handler = logging.StreamHandler(saida)
    handler.setFormatter(FormatoJson())
    logger = logging.getLogger("diarios_api")
    logger.addHandler(handler)
    yield lambda: [json.loads(linha) for linha in saida.getvalue().splitlines()]
    logger.removeHandler(handler)


def test_r02_7_log_json_por_requisicao_sem_ip_e_sem_cpf(
    cliente: TestClient, linhas_de_log: object
) -> None:
    consulta = f"merenda escolar do fornecedor {CPF_VALIDO} " + "palavra " * 20
    cliente.get("/search", params={"q": consulta}, headers={"X-Forwarded-For": "1.2.3.4"})
    eventos = [e for e in linhas_de_log() if e["evento"] == "requisicao"]  # type: ignore[operator]
    assert len(eventos) == 1
    evento = eventos[0]
    assert evento["rota"] == "/search" and evento["status"] == 200
    assert len(evento["request_id"]) == 16 and evento["latencia_ms"] >= 0
    assert {"normalizacao", "embedding", "bm25", "vetorial", "fusao", "hidratacao"} <= set(
        evento["estagios_ms"]
    )
    assert len(evento["consulta"]) == MAX_CONSULTA_LOG
    assert CPF_VALIDO not in json.dumps(evento) and "[CPF]" in evento["consulta"]
    assert "testclient" not in json.dumps(evento)  # o host do TestClient não vaza
    assert len(evento["ip_hash"]) == 16


def test_r02_7_hash_do_ip_troca_de_sal_a_cada_dia() -> None:
    from datetime import date

    h = HashIp()
    dia = date(2026, 11, 27)
    assert h("10.0.0.1", dia) == h("10.0.0.1", dia) != h("10.0.0.2", dia)
    assert h("10.0.0.1", dia) != h("10.0.0.1", date(2026, 11, 28))
    assert HashIp()("10.0.0.1", dia) != h("10.0.0.1", dia)  # segredo por processo
    assert h(None) is None


# --- R02.8 rerank ----------------------------------------------------------------------


class _RerankInverso:
    nome = "rerank-falso"

    def pontuar(self, consulta: str, textos: Sequence[str]) -> list[float]:
        return [float(i) for i in range(len(textos))]  # o último vira o primeiro


def test_r02_8_rerank_desligado_e_ignorado(cliente: TestClient) -> None:
    resposta = cliente.get("/search", params={"q": "merenda escolar", "rerank": "true"})
    assert resposta.status_code == 200
    assert resposta.json()["rerank_aplicado"] is False


def test_r02_8_rerank_ligado_e_aplicado(config: Configuracao, novo_cliente: FabricaCliente) -> None:
    def com_rerank(c: Configuracao) -> Modelos:
        return Modelos(EmbedderHash(), _RerankInverso())

    cliente = novo_cliente(config, carregar=com_rerank)
    resposta = cliente.get("/search", params={"q": "merenda escolar", "rerank": "true"}).json()
    assert resposta["rerank_aplicado"] is True
    assert resposta["resultados"][0]["scores"]["rerank"] is not None
    assert cliente.get("/health").json()["modelos"]["rerank"] == "rerank-falso"


# --- R02.9 cabeçalhos de cache ---------------------------------------------------------


def test_r02_9_cache_control_por_rota(config: Configuracao, novo_cliente: FabricaCliente) -> None:
    resumo = config.eval_summary_path
    shutil.copy(RAIZ / "contract" / "exemplos" / "resumo_avaliacao.json", resumo)
    cliente = novo_cliente(config)
    publico = "public, max-age=300"
    privado = "private, max-age=60"
    esperado = {
        "/municipios": publico,
        "/alertas/temas": publico,
        "/eval/summary": publico,
        "/search?q=merenda": privado,
        "/atos/rj-merenda": privado,
    }
    for rota, valor in esperado.items():
        resposta = cliente.get(rota)
        assert resposta.status_code == 200, rota
        assert resposta.headers["cache-control"] == valor, rota
    assert "max-age" not in cliente.get("/atos/nao-existe").headers.get("cache-control", "")


# --- outras rotas ----------------------------------------------------------------------


def test_r02_1_detalhe_do_ato(cliente: TestClient) -> None:
    ato = AtoDetalhe.model_validate(cliente.get("/atos/rj-merenda").json())
    assert ato.municipio.nome == "Rio de Janeiro"
    assert ato.edicao.url_pdf == "https://x.invalid/3304557.pdf"
    assert ato.edicao.metodo_extracao == "nativo"
    assert ato.campos is not None and ato.texto.startswith("AVISO DE LICITAÇÃO")


def test_r02_1_ato_inexistente_404(cliente: TestClient) -> None:
    resposta = cliente.get("/atos/nao-existe")
    assert resposta.status_code == 404
    _erro(resposta, "nao_encontrado")


def test_r02_1_municipios_com_cobertura(cliente: TestClient) -> None:
    municipios = [MunicipioCobertura.model_validate(m) for m in cliente.get("/municipios").json()]
    assert [(m.municipio.nome, m.n_atos) for m in municipios] == [
        ("Jaru", 2),
        ("Rio de Janeiro", 2),
    ]


def test_r02_1_temas_de_alerta_vazios_ate_a_spec_08(cliente: TestClient) -> None:
    assert cliente.get("/alertas/temas").json() == []


def test_r02_1_resumo_da_avaliacao(config: Configuracao, novo_cliente: FabricaCliente) -> None:
    assert novo_cliente(config).get("/eval/summary").status_code == 404
    exemplo = RAIZ / "contract" / "exemplos" / "resumo_avaliacao.json"
    shutil.copy(exemplo, config.eval_summary_path)
    resposta = novo_cliente(config).get("/eval/summary")
    assert resposta.status_code == 200
    assert resposta.json() == json.loads(exemplo.read_text("utf-8"))


# --- R02.10, R02.13, R02.14 ------------------------------------------------------------


def test_r02_10_nenhuma_rota_grava_em_disco(
    config: Configuracao, novo_cliente: FabricaCliente, tmp_path: Path
) -> None:
    pasta = tmp_path / "somente_leitura"
    pasta.mkdir()
    indice = pasta / "index.sqlite"
    shutil.copy(config.index_path, indice)
    os.chmod(indice, stat.S_IREAD)
    antes = {p.name: p.stat().st_mtime_ns for p in pasta.iterdir()}
    try:
        cliente = novo_cliente(replace(config, index_path=indice))
        for rota in ("/health", "/search?q=merenda", "/atos/rj-merenda", "/municipios"):
            assert cliente.get(rota).status_code == 200, rota
        assert {p.name: p.stat().st_mtime_ns for p in pasta.iterdir()} == antes
    finally:
        os.chmod(indice, stat.S_IREAD | stat.S_IWRITE)


def test_r02_13_rota_desconhecida_e_erro_interno_em_erro_api(
    config: Configuracao, novo_cliente: FabricaCliente
) -> None:
    class Quebrado(EmbedderHash):
        def embed_query(self, texto: str) -> Vetores:
            raise RuntimeError("segredo interno /caminho/arquivo.py")

    cliente = novo_cliente(config, carregar=lambda c: Modelos(Quebrado()))
    _erro(cliente.get("/nao-existe"), "nao_encontrado")
    resposta = cliente.get("/search", params={"q": "merenda"})
    assert resposta.status_code == 500
    assert resposta.json() == {"codigo": "erro_interno", "mensagem": "Erro interno."}
    assert "segredo" not in resposta.text


def test_r02_14_entrada_com_sql_e_tratada_como_dado(cliente: TestClient) -> None:
    assert cliente.get("/atos/x' OR '1'='1").status_code == 404
    resposta = cliente.get(
        "/search",
        params=[("q", "merenda' OR 1=1 --"), ("municipio_id", "1' OR '1'='1")],
    )
    assert resposta.status_code == 200
    assert resposta.json()["resultados"] == []
