"""Cache LRU de embeddings de consulta (R02.4)."""

import threading
from collections import OrderedDict
from collections.abc import Sequence

from diarios_core.busca.embedder import Embedder, Vetores
from diarios_core.texto import normalizar_para_busca


class EmbedderComCache:
    """Embrulha um `Embedder`: `embed_query` guarda as últimas `tamanho` consultas,
    chaveadas pela consulta normalizada. O resto passa direto."""

    def __init__(self, embedder: Embedder, tamanho: int = 512) -> None:
        self._embedder = embedder
        self._tamanho = tamanho
        self._itens: OrderedDict[str, Vetores] = OrderedDict()
        self._trava = threading.Lock()
        self.acertos = 0
        self.faltas = 0

    @property
    def nome(self) -> str:
        return self._embedder.nome

    @property
    def dimensao(self) -> int:
        return self._embedder.dimensao

    def __len__(self) -> int:
        return len(self._itens)

    def embed_query(self, texto: str) -> Vetores:
        chave = normalizar_para_busca(texto)
        with self._trava:
            vetor = self._itens.get(chave)
            if vetor is not None:
                self._itens.move_to_end(chave)
                self.acertos += 1
                return vetor
            self.faltas += 1
        vetor = self._embedder.embed_query(texto)
        vetor.setflags(write=False)  # compartilhado entre requisições
        with self._trava:
            self._itens[chave] = vetor
            self._itens.move_to_end(chave)
            while len(self._itens) > self._tamanho:
                self._itens.popitem(last=False)
        return vetor

    def embed_passages(self, textos: Sequence[str]) -> Vetores:
        return self._embedder.embed_passages(textos)

    def contar_tokens(self, texto: str) -> int:
        return self._embedder.contar_tokens(texto)
