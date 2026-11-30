"""Tokenização para os modelos ONNX (spec 03, R03.4).

O `tokenizer.json` da família XLM-R (multilingual-e5) tem 250 mil peças, e a biblioteca
`tokenizers` gasta cerca de 250 MB de RAM só para carregá-lo: metade do orçamento de 512 MB
da API. O mesmo vocabulário em `sentencepiece.bpe.model` custa cerca de 40 MB. Por isso,
quando a pasta do modelo tem esse arquivo, `TokenizadorXlmr` é usado; o `tokenizer.json`
fica como alternativa para modelos de outra família. Um teste de integração confere que os
dois produzem os mesmos ids (`test_embedder_integracao.py`).
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np
import numpy.typing as npt

Ids = npt.NDArray[np.int64]

ARQUIVO_SENTENCEPIECE = "sentencepiece.bpe.model"
ARQUIVO_TOKENIZERS = "tokenizer.json"


class Tokenizador(Protocol):
    def codificar(self, textos: Sequence[str]) -> tuple[Ids, Ids]:
        """`(input_ids, attention_mask)` com tokens especiais, truncados e alinhados."""
        ...

    def contar(self, texto: str) -> int:
        """Tokens do texto, sem os especiais. Pode truncar no limite do modelo: o chunking
        só precisa saber se o trecho passa de 400."""
        ...


def _alinhar(sequencias: Sequence[list[int]], pad: int) -> tuple[Ids, Ids]:
    largura = max((len(s) for s in sequencias), default=0)
    ids = np.full((len(sequencias), largura), pad, dtype=np.int64)
    mascara = np.zeros((len(sequencias), largura), dtype=np.int64)
    for i, s in enumerate(sequencias):
        ids[i, : len(s)] = s
        mascara[i, : len(s)] = 1
    return ids, mascara


class TokenizadorXlmr:
    """Vocabulário XLM-R lido do SentencePiece, com o deslocamento do fairseq.

    O XLM-R reserva `<s>`=0, `<pad>`=1, `</s>`=2 e `<unk>`=3 e soma 1 aos ids do
    SentencePiece, cujo id 0 é o desconhecido (vira 3). A sequência é `<s> peças </s>`.
    """

    BOS, PAD, EOS, UNK = 0, 1, 2, 3

    def __init__(self, caminho: Path | str, max_tokens: int) -> None:
        import sentencepiece

        self._sp = sentencepiece.SentencePieceProcessor(model_file=str(caminho))
        self._max = max_tokens

    def _pecas(self, texto: str) -> list[int]:
        return [i + 1 if i else self.UNK for i in self._sp.encode(texto)]

    def codificar(self, textos: Sequence[str]) -> tuple[Ids, Ids]:
        corpo = self._max - 2
        return _alinhar([[self.BOS, *self._pecas(t)[:corpo], self.EOS] for t in textos], self.PAD)

    def contar(self, texto: str) -> int:
        return len(self._sp.encode(texto))


class TokenizadorHf:
    """`tokenizer.json` pela biblioteca `tokenizers` (modelos de outras famílias)."""

    def __init__(self, caminho: Path | str, max_tokens: int) -> None:
        from tokenizers import Tokenizer

        self._tk = Tokenizer.from_file(str(caminho))
        self._tk.enable_truncation(max_tokens)
        self._tk.enable_padding()

    def codificar(self, textos: Sequence[str]) -> tuple[Ids, Ids]:
        codificados = self._tk.encode_batch(list(textos))
        ids = np.array([c.ids for c in codificados], dtype=np.int64)
        mascara = np.array([c.attention_mask for c in codificados], dtype=np.int64)
        return ids, mascara

    def contar(self, texto: str) -> int:
        return len(self._tk.encode(texto, add_special_tokens=False).ids)


def carregar_tokenizador(diretorio: Path | str, max_tokens: int) -> Tokenizador:
    """SentencePiece quando a pasta tiver (bem mais leve); senão, `tokenizer.json`."""
    pasta = Path(diretorio)
    if (pasta / ARQUIVO_SENTENCEPIECE).exists():
        return TokenizadorXlmr(pasta / ARQUIVO_SENTENCEPIECE, max_tokens)
    if (pasta / ARQUIVO_TOKENIZERS).exists():
        return TokenizadorHf(pasta / ARQUIVO_TOKENIZERS, max_tokens)
    raise FileNotFoundError(f"nem {ARQUIVO_SENTENCEPIECE} nem {ARQUIVO_TOKENIZERS} em {pasta}")
