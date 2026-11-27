"""R03.4 com o modelo real. Precisa de `EMBEDDING_MODEL_DIR` (multilingual-e5 em ONNX)."""

import os

import numpy as np
import pytest

from diarios_core.busca.embedder import PREFIXO_CONSULTA, PREFIXO_TRECHO, EmbedderOnnx

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def embedder() -> EmbedderOnnx:
    diretorio = os.environ.get("EMBEDDING_MODEL_DIR")
    if not diretorio:
        pytest.skip("EMBEDDING_MODEL_DIR não definido")
    return EmbedderOnnx(
        diretorio, arquivo_modelo=os.environ.get("EMBEDDING_MODEL_FILE") or "model_quantized.onnx"
    )


def test_r03_4_vetores_normalizados_e_dimensao(embedder: EmbedderOnnx) -> None:
    v = embedder.embed_query("merenda escolar")
    assert v.shape == (embedder.dimensao,)
    assert float(np.linalg.norm(v)) == pytest.approx(1.0, abs=1e-4)
    assert embedder.embed_passages(["a", "b", "c"]).shape == (3, embedder.dimensao)


def test_r03_4_par_conhecido_mais_proximo_que_par_aleatorio(embedder: EmbedderOnnx) -> None:
    consulta = embedder.embed_query("compra de alimentos para escolas")
    relevante, irrelevante = embedder.embed_passages(
        [
            "Aviso de licitação: aquisição de gêneros alimentícios para a merenda escolar.",
            "Portaria que concede férias a servidor da secretaria de obras.",
        ]
    )
    assert float(consulta @ relevante) > float(consulta @ irrelevante)


def test_r03_4_prefixos_sao_aplicados(embedder: EmbedderOnnx) -> None:
    """Com prefixo, a consulta não é igual ao mesmo texto como trecho: o modelo vê
    `query: ` e `passage: `. Sem prefixo nenhum, o vetor seria idêntico."""
    texto = "merenda escolar"
    consulta = embedder.embed_query(texto)
    trecho = embedder.embed_passages([texto])[0]
    assert float(consulta @ trecho) < 0.9999
    sem_prefixo = embedder._embed([texto])[0]
    com_query = embedder._embed([PREFIXO_CONSULTA + texto])[0]
    com_passage = embedder._embed([PREFIXO_TRECHO + texto])[0]
    assert np.allclose(consulta, com_query) and np.allclose(trecho, com_passage)
    assert not np.allclose(sem_prefixo, com_query)
