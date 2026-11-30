"""Rerank opcional com cross-encoder (spec 03, R03.10). O modelo é escolhido no ADR 0004."""

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np


class Reranker(Protocol):
    @property
    def nome(self) -> str: ...

    def pontuar(self, consulta: str, textos: Sequence[str]) -> list[float]:
        """Um score por texto; maior é mais relevante."""
        ...


class RerankerOnnx:
    """Cross-encoder em ONNX Runtime: (consulta, texto) vira um logit de relevância."""

    def __init__(
        self,
        diretorio: Path | str,
        *,
        arquivo_modelo: str = "model_quantized.onnx",
        max_tokens: int = 512,
        threads: int | None = None,
    ) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self._diretorio = Path(diretorio)
        self._tokenizer = Tokenizer.from_file(str(self._diretorio / "tokenizer.json"))
        self._tokenizer.enable_truncation(max_tokens)
        self._tokenizer.enable_padding()
        opcoes = ort.SessionOptions()
        opcoes.enable_cpu_mem_arena = False  # ver EmbedderOnnx
        opcoes.intra_op_num_threads = threads or min(4, os.cpu_count() or 1)
        self._sessao = ort.InferenceSession(
            str(self._diretorio / arquivo_modelo), opcoes, providers=["CPUExecutionProvider"]
        )
        self._entradas = {i.name for i in self._sessao.get_inputs()}

    @property
    def nome(self) -> str:
        return self._diretorio.name

    def pontuar(self, consulta: str, textos: Sequence[str]) -> list[float]:
        if not textos:
            return []
        codificados = self._tokenizer.encode_batch([(consulta, t) for t in textos])
        ids = np.array([c.ids for c in codificados], dtype=np.int64)
        entradas = {
            "input_ids": ids,
            "attention_mask": np.array([c.attention_mask for c in codificados], dtype=np.int64),
        }
        if "token_type_ids" in self._entradas:
            entradas["token_type_ids"] = np.array([c.type_ids for c in codificados], dtype=np.int64)
        logits = np.asarray(self._sessao.run(None, entradas)[0], dtype=np.float32)
        return [float(x) for x in logits.reshape(len(textos), -1)[:, 0]]


def reranker_do_ambiente() -> Reranker | None:
    """`RERANK_MODEL_DIR` liga o rerank; sem ele, não há rerank."""
    diretorio = os.environ.get("RERANK_MODEL_DIR")
    return RerankerOnnx(diretorio) if diretorio else None
