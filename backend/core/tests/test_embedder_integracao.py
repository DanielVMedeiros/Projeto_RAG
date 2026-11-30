"""R03.4 com o modelo real. Precisa de `EMBEDDING_MODEL_DIR` (multilingual-e5 em ONNX)."""

import os
from pathlib import Path

import numpy as np
import pytest

from diarios_core.busca.embedder import (
    MAX_TOKENS_MODELO,
    PREFIXO_CONSULTA,
    PREFIXO_TRECHO,
    EmbedderOnnx,
)
from diarios_core.busca.tokenizacao import (
    ARQUIVO_SENTENCEPIECE,
    ARQUIVO_TOKENIZERS,
    TokenizadorHf,
    TokenizadorXlmr,
)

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


def test_r03_4_sentencepiece_gera_os_mesmos_ids_que_o_tokenizer_json() -> None:
    """O `TokenizadorXlmr` (leve) substitui o `tokenizer.json` sem mudar nenhum id."""
    diretorio = os.environ.get("EMBEDDING_MODEL_DIR")
    if not diretorio:
        pytest.skip("EMBEDDING_MODEL_DIR não definido")
    pasta = Path(diretorio)
    if not (pasta / ARQUIVO_SENTENCEPIECE).exists() or not (pasta / ARQUIVO_TOKENIZERS).exists():
        pytest.skip("precisa dos dois arquivos de vocabulário")
    leve = TokenizadorXlmr(pasta / ARQUIVO_SENTENCEPIECE, MAX_TOKENS_MODELO)
    referencia = TokenizadorHf(pasta / ARQUIVO_TOKENIZERS, MAX_TOKENS_MODELO)
    textos = [
        "query: compra de comida para escola",
        "passage: AVISO DE LICITAÇÃO Nº 12/2025 — R$ 1.074,00 ½ “aspas” ﬁ   espaços\n quebra",
        "Ação, São João; 1º, 2ª; CNPJ 45.107.793/0001-80",
        "emoji 🙂, 中文 e ❤",
        "",
        "palavra " * 700,  # passa de 512 e trunca
    ]
    ids_leve, mascara_leve = leve.codificar(textos)
    ids_ref, mascara_ref = referencia.codificar(textos)
    assert np.array_equal(mascara_leve, mascara_ref)
    # O preenchimento difere (o `tokenizer.json` usa 0, o XLM-R reserva 1 para `<pad>`),
    # mas a máscara o exclui da atenção e da média, então só as posições reais importam.
    assert np.array_equal(ids_leve[mascara_leve == 1], ids_ref[mascara_ref == 1])
    for texto in textos[:4]:
        assert leve.contar(texto) == referencia.contar(texto)
