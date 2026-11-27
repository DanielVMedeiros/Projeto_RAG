"""Spec 03: normalização, consulta FTS5, RRF, deduplicação, snippet e embedder de hash."""

import sqlite3
from pathlib import Path

import numpy as np
import pytest

from diarios_core.busca.contexto import contexto, texto_com_contexto
from diarios_core.busca.embedder import EmbedderHash
from diarios_core.busca.esquema import IndiceIndisponivelError, abrir
from diarios_core.busca.fusao import (
    Candidato,
    ConsultaInvalidaError,
    deduplicar_por_ato,
    montar_consulta_fts,
    rrf,
)
from diarios_core.busca.snippet import TAMANHO_JANELA, gerar_snippet
from diarios_core.texto import normalizar_para_busca, tokens_busca
from diarios_core.texto.normalizacao import stopwords

# --- R03.1 normalização ---


def test_r03_1_minusculas_pontuacao_stopwords_e_radical() -> None:
    assert normalizar_para_busca(
        "Aquisição de MERENDA escolar, para a rede!"
    ) == normalizar_para_busca("aquisicao merenda escolar rede")
    assert "de" not in tokens_busca("pregão de merenda")
    assert tokens_busca("Pregão Eletrônico nº 012/2026") == ["preg", "eletron", "012", "2026"]


def test_r03_1_idempotente() -> None:
    textos = [
        "Aquisição de gêneros alimentícios para a merenda escolar",
        "EXTRATO DO CONTRATO Nº 045/2026 - Empresa Exemplo de Alimentos Ltda",
        "licitações, contratações, seria, poderia, ações",
    ]
    for texto in textos:
        uma = normalizar_para_busca(texto)
        assert normalizar_para_busca(uma) == uma


def test_r03_1_simetria_indexacao_e_consulta() -> None:
    """A consulta do usuário e o texto do ato chegam ao mesmo token, com acento ou sem
    (OCR perde acento), em maiúsculas ou não."""
    indexado = set(tokens_busca("AVISO DE LICITAÇÃO - contratação de transporte escolar"))
    for consulta in ["licitacao", "Licitações", "CONTRATAÇÕES", "transportes escolares"]:
        assert set(tokens_busca(consulta)) <= indexado, consulta


def test_r03_1_stopwords_vem_do_arquivo() -> None:
    sw = stopwords()
    assert {"de", "para", "que", "não"} - sw == {"não"}  # "não" fica: muda o sentido
    assert "pregão" not in sw and "contrato" not in sw


def test_r03_1_nfkc() -> None:
    assert tokens_busca("ﬁscal") == tokens_busca("fiscal")  # ligadura do PDF


# --- R03.5 consulta FTS5 ---


def test_r03_5_tokens_entre_aspas_com_or() -> None:
    assert montar_consulta_fts("merenda escolar") == '"merend" OR "escol"'


@pytest.mark.parametrize(
    "texto",
    ['merenda" OR "x', "merenda AND escola", "merend*", "-merenda NEAR(a b)", "a:b ^c {d}"],
)
def test_r03_5_operadores_do_usuario_nao_escapam(texto: str) -> None:
    consulta = montar_consulta_fts(texto)
    conexao = sqlite3.connect(":memory:")
    conexao.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
    conexao.execute("INSERT INTO t VALUES ('merend escol')")
    conexao.execute("SELECT * FROM t WHERE t MATCH ?", (consulta,)).fetchall()  # não levanta
    assert all(parte.startswith('"') and parte.endswith('"') for parte in consulta.split(" OR "))


@pytest.mark.parametrize("texto", ["", "   ", "de para a", "!!! ??", "—"])
def test_r03_5_consulta_sem_tokens_e_invalida(texto: str) -> None:
    with pytest.raises(ConsultaInvalidaError):
        montar_consulta_fts(texto)


def test_r03_5_tokens_repetidos_entram_uma_vez() -> None:
    assert montar_consulta_fts("merenda merendas merenda") == '"merend"'


# --- R03.8 e R03.9 fusão ---


def test_r03_8_rrf_soma_inversos() -> None:
    fundidos = rrf([(1, "a"), (2, "b")], [(2, "b"), (3, "c")], k=60)
    assert [c.chunk_id for c in fundidos] == [2, 1, 3]
    assert fundidos[0].rrf == pytest.approx(1 / 62 + 1 / 61)
    assert (fundidos[0].posicao_bm25, fundidos[0].posicao_vetorial) == (2, 1)
    assert fundidos[2].posicao_bm25 is None


def test_r03_8_empate_desfeito_pelo_menor_chunk_id() -> None:
    fundidos = rrf([(9, "x"), (4, "y")], [(4, "y"), (9, "x")], k=60)
    assert [c.chunk_id for c in fundidos] == [4, 9]
    so_um = rrf([(7, "a")], [(3, "b")], k=60)
    assert [c.chunk_id for c in so_um] == [3, 7]


def test_r03_8_k_configuravel() -> None:
    assert rrf([(1, "a")], [], k=10)[0].rrf == pytest.approx(1 / 11)


def test_r03_9_um_resultado_por_ato_com_o_melhor_chunk() -> None:
    lista = [
        Candidato(5, "a", 1, None, 0.3),
        Candidato(6, "b", 2, None, 0.2),
        Candidato(7, "a", 3, None, 0.1),
    ]
    assert [c.chunk_id for c in deduplicar_por_ato(lista)] == [5, 6]


# --- R03.11 snippet ---

TEXTO_LONGO = (
    "Considerando o disposto na lei, a prefeitura torna público o seguinte. " * 4
    + "Objeto: aquisição de gêneros alimentícios para a merenda escolar da rede municipal. "
    + "Disposições finais e outras providências administrativas. " * 4
)


def test_r03_11_janela_centrada_nos_termos_com_destaque() -> None:
    trechos = gerar_snippet(TEXTO_LONGO, "merenda escolar")
    texto = "".join(t.texto for t in trechos)
    assert len(texto) <= TAMANHO_JANELA + 4
    destacados = [t.texto.lower() for t in trechos if t.destaque]
    assert destacados == ["merenda", "escolar"]
    assert trechos[0].texto == "…" and trechos[-1].texto == "…"


def test_r03_11_casa_por_radical_e_sem_acento() -> None:
    trechos = gerar_snippet("Contratação de transportes escolares", "contratacao transporte escola")
    assert [t.texto for t in trechos if t.destaque] == ["Contratação", "transportes", "escolares"]


def test_r03_11_texto_curto_inteiro_e_sem_casamento() -> None:
    trechos = gerar_snippet("Nomeia servidor.", "merenda")
    assert [(t.texto, t.destaque) for t in trechos] == [("Nomeia servidor.", False)]


def test_r03_11_nao_corta_palavra_e_colapsa_espacos() -> None:
    trechos = gerar_snippet(TEXTO_LONGO.replace(" ", "\n  "), "merenda")
    for t in trechos:
        assert "\n" not in t.texto and "  " not in t.texto
    miolo = [t.texto for t in trechos if t.texto != "…"]
    assert miolo[0][0].isalnum() or miolo[0][0] == " "


def test_r03_11_deterministico() -> None:
    assert gerar_snippet(TEXTO_LONGO, "prefeitura merenda") == gerar_snippet(
        TEXTO_LONGO, "prefeitura merenda"
    )


# --- R03.4 embedder (o de hash; o ONNX tem teste de integração) ---


def test_r03_4_embedder_hash_normalizado_e_deterministico() -> None:
    e = EmbedderHash()
    v = e.embed_query("merenda escolar")
    assert v.shape == (384,) and v.dtype == np.float32
    assert float(np.linalg.norm(v)) == pytest.approx(1.0, abs=1e-5)
    assert np.array_equal(v, e.embed_query("Merenda Escolar"))
    lote = e.embed_passages(["merenda escolar", "transporte"])
    assert lote.shape == (2, 384)
    assert float(lote[0] @ v) == pytest.approx(1.0, abs=1e-5)
    assert e.embed_passages([]).shape == (0, 384)


def test_r04_8_contexto_no_texto_embutido() -> None:
    assert (
        contexto("contrato", "Jaru - RO", "2025-11-03", None) == "contrato | Jaru - RO | 2025-11-03"
    )
    assert texto_com_contexto("licitacao", "Natal - RN", "2026-03-10", "AVISO", "Pregão.") == (
        "licitacao | Natal - RN | 2026-03-10 | AVISO\nPregão."
    )


# --- abrir o índice ---


def test_abrir_indice_inexistente_ou_sem_esquema(tmp_path: Path) -> None:
    with pytest.raises(IndiceIndisponivelError, match="não encontrado"):
        abrir(tmp_path / "nada.sqlite")
    vazio = tmp_path / "vazio.sqlite"
    sqlite3.connect(vazio).execute("CREATE TABLE x (y)").connection.close()
    with pytest.raises(IndiceIndisponivelError, match="sem esquema"):
        abrir(vazio)
