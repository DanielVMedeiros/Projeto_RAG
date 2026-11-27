"""Embeddings de consulta e de trecho (spec 03, R03.4).

`EmbedderOnnx` é o modelo de verdade (família multilingual-e5, ONNX int8). Para a família
E5, consultas levam `query: ` e trechos `passage: `; esquecer o prefixo piora a busca sem
gerar erro, por isso o prefixo mora aqui e em nenhum outro lugar.

`EmbedderHash` não é semântico: espalha os tokens normalizados em 384 dimensões por hash.
Serve aos testes (que não carregam modelo grande) e a uma demonstração sem download; o
vetorial com ele se comporta como um BM25 sem pesos.
"""

import hashlib
import os
from collections.abc import Sequence
from functools import cached_property
from pathlib import Path
from typing import Protocol

import numpy as np
import numpy.typing as npt

from diarios_core.texto import tokens_busca

Vetores = npt.NDArray[np.float32]

PREFIXO_CONSULTA = "query: "
PREFIXO_TRECHO = "passage: "
MAX_TOKENS_MODELO = 512


class Embedder(Protocol):
    """Gera vetores normalizados (L2). `contar_tokens` alimenta o chunking (spec 04)."""

    @property
    def nome(self) -> str: ...

    @property
    def dimensao(self) -> int: ...

    def embed_query(self, texto: str) -> Vetores: ...

    def embed_passages(self, textos: Sequence[str]) -> Vetores: ...

    def contar_tokens(self, texto: str) -> int: ...


def normalizar_l2(vetores: Vetores) -> Vetores:
    normas = np.linalg.norm(vetores, axis=1, keepdims=True)
    normas[normas == 0] = 1.0
    resultado: Vetores = (vetores / normas).astype(np.float32)
    return resultado


class EmbedderHash:
    """Embedder determinístico e sem modelo (testes e demonstração offline)."""

    def __init__(self, dimensao: int = 384) -> None:
        self._dimensao = dimensao

    @property
    def nome(self) -> str:
        return f"hash-{self._dimensao}"

    @property
    def dimensao(self) -> int:
        return self._dimensao

    def _vetor(self, texto: str) -> npt.NDArray[np.float32]:
        vetor = np.zeros(self._dimensao, dtype=np.float32)
        for token in tokens_busca(texto):
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            indice = int.from_bytes(digest[:4], "little") % self._dimensao
            sinal = 1.0 if digest[4] & 1 else -1.0
            vetor[indice] += sinal
        return vetor

    def embed_query(self, texto: str) -> Vetores:
        vetor: Vetores = normalizar_l2(self._vetor(texto)[None, :])[0]
        return vetor

    def embed_passages(self, textos: Sequence[str]) -> Vetores:
        if not textos:
            return np.zeros((0, self._dimensao), dtype=np.float32)
        return normalizar_l2(np.stack([self._vetor(t) for t in textos]))

    def contar_tokens(self, texto: str) -> int:
        return len(texto.split())


class EmbedderOnnx:
    """multilingual-e5 em ONNX Runtime (R03.4).

    `diretorio` tem `tokenizer.json` e o modelo ONNX quantizado (`arquivo_modelo`).
    """

    def __init__(
        self,
        diretorio: Path | str,
        *,
        arquivo_modelo: str = "model_quantized.onnx",
        nome: str | None = None,
        tamanho_lote: int = 16,
        threads: int | None = None,
    ) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self._diretorio = Path(diretorio)
        caminho_modelo = self._diretorio / arquivo_modelo
        if not caminho_modelo.exists():
            raise FileNotFoundError(f"modelo ONNX não encontrado: {caminho_modelo}")
        self._tokenizer = Tokenizer.from_file(str(self._diretorio / "tokenizer.json"))
        self._tokenizer.enable_truncation(MAX_TOKENS_MODELO)
        self._tokenizer.enable_padding()
        opcoes = ort.SessionOptions()
        opcoes.intra_op_num_threads = threads or min(4, os.cpu_count() or 1)
        self._sessao = ort.InferenceSession(
            str(caminho_modelo), opcoes, providers=["CPUExecutionProvider"]
        )
        self._entradas = {i.name for i in self._sessao.get_inputs()}
        self._caminho_modelo = caminho_modelo
        self._nome = nome or self._diretorio.name
        self._lote = tamanho_lote

    @property
    def nome(self) -> str:
        return self._nome

    @cached_property
    def versao(self) -> str:
        """sha256 curto do arquivo do modelo, registrado no `meta` do índice (R03.2)."""
        h = hashlib.sha256()
        with self._caminho_modelo.open("rb") as arquivo:
            for pedaco in iter(lambda: arquivo.read(1 << 20), b""):
                h.update(pedaco)
        return h.hexdigest()[:12]

    @property
    def dimensao(self) -> int:
        forma = self._sessao.get_outputs()[0].shape
        return int(forma[-1])

    def _embed(self, textos: Sequence[str]) -> Vetores:
        partes: list[Vetores] = []
        for k in range(0, len(textos), self._lote):
            codificados = self._tokenizer.encode_batch(list(textos[k : k + self._lote]))
            ids = np.array([c.ids for c in codificados], dtype=np.int64)
            mascara = np.array([c.attention_mask for c in codificados], dtype=np.int64)
            entradas = {"input_ids": ids, "attention_mask": mascara}
            if "token_type_ids" in self._entradas:
                entradas["token_type_ids"] = np.zeros_like(ids)
            ultima = np.asarray(self._sessao.run(None, entradas)[0], dtype=np.float32)
            # Média ponderada pela máscara: tokens de preenchimento não entram na conta.
            peso = mascara[:, :, None].astype(np.float32)
            media = (ultima * peso).sum(axis=1) / np.clip(peso.sum(axis=1), 1e-9, None)
            partes.append(normalizar_l2(media.astype(np.float32)))
        if not partes:
            return np.zeros((0, self.dimensao), dtype=np.float32)
        juntos: Vetores = np.concatenate(partes)
        return juntos

    def embed_query(self, texto: str) -> Vetores:
        vetor: Vetores = self._embed([PREFIXO_CONSULTA + texto])[0]
        return vetor

    def embed_passages(self, textos: Sequence[str]) -> Vetores:
        return self._embed([PREFIXO_TRECHO + t for t in textos])

    def contar_tokens(self, texto: str) -> int:
        """Tokens do modelo, sem os especiais. A truncagem em 512 não atrapalha: o chunking
        só precisa saber se o trecho passa de 400."""
        return len(self._tokenizer.encode(texto, add_special_tokens=False).ids)


def embedder_do_ambiente() -> Embedder:
    """`EMBEDDING_MODEL_DIR` aponta o modelo ONNX; sem ele, o `EmbedderHash` (com aviso
    no `meta` do índice, porque o nome do modelo fica registrado)."""
    diretorio = os.environ.get("EMBEDDING_MODEL_DIR")
    if diretorio:
        arquivo = os.environ.get("EMBEDDING_MODEL_FILE") or "model_quantized.onnx"
        return EmbedderOnnx(diretorio, arquivo_modelo=arquivo)
    return EmbedderHash()
