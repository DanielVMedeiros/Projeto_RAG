"""Recursos carregados no startup: índice, embedder, rerank e resumo da avaliação (R02.3).

O carregamento roda numa thread para o `/health` responder 503 (`iniciando`) enquanto os
modelos sobem, em vez de o processo nem aceitar conexão. Cada thread do threadpool abre a
sua conexão somente leitura com o índice: o `sqlite3` não compartilha conexão entre threads,
e o índice nunca muda, então conexões paralelas não disputam nada. O embedder (e seu cache)
e o reranker são um só para o processo.
"""

import json
import logging
import sqlite3
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from diarios_api.cache import EmbedderComCache
from diarios_api.config import Configuracao
from diarios_core.busca import esquema
from diarios_core.busca.buscador import Buscador
from diarios_core.busca.embedder import Embedder, EmbedderHash, EmbedderOnnx
from diarios_core.busca.rerank import Reranker, RerankerOnnx
from diarios_core.contrato import ResumoAvaliacao

log = logging.getLogger("diarios_api")

Estado = Literal["iniciando", "pronto", "falhou"]


@dataclass(frozen=True)
class Modelos:
    embedder: Embedder
    reranker: Reranker | None = None


def carregar_modelos(config: Configuracao) -> Modelos:
    if config.embedding_model_dir:
        embedder: Embedder = EmbedderOnnx(
            config.embedding_model_dir, arquivo_modelo=config.embedding_model_file
        )
    else:
        embedder = EmbedderHash()
    reranker: Reranker | None = None
    if config.rerank_enabled and config.rerank_model_dir:
        reranker = RerankerOnnx(config.rerank_model_dir)
    elif config.rerank_enabled:
        log.warning("RERANK_ENABLED sem RERANK_MODEL_DIR: rerank desligado")
    return Modelos(embedder, reranker)


def ler_resumo(caminho: Path) -> ResumoAvaliacao | None:
    if not caminho.exists():
        return None
    try:
        return ResumoAvaliacao.model_validate(json.loads(caminho.read_text("utf-8")))
    except (ValueError, ValidationError):
        log.exception("resumo da avaliação inválido: %s", caminho)
        return None


class Recursos:
    def __init__(
        self,
        config: Configuracao,
        carregar: Callable[[Configuracao], Modelos] = carregar_modelos,
    ) -> None:
        self.config = config
        self._carregar = carregar
        self.estado: Estado = "iniciando"
        self.meta: dict[str, str] | None = None
        self.modelos: Modelos | None = None
        self.resumo: ResumoAvaliacao | None = None
        self._pronto = threading.Event()
        self._local = threading.local()

    # --- carga --------------------------------------------------------------------

    def carregar(self) -> None:
        try:
            conexao = esquema.abrir(self.config.index_path)
            try:
                self.meta = esquema.meta(conexao)
            finally:
                conexao.close()
            modelos = self._carregar(self.config)
            embedder = EmbedderComCache(modelos.embedder, self.config.tamanho_cache_embeddings)
            self.modelos = Modelos(embedder, modelos.reranker)
            self.resumo = ler_resumo(self.config.eval_summary_path)
            # Recusa já na carga um índice gerado com outro modelo (ModeloIncompativelError).
            Buscador(esquema.abrir(self.config.index_path), embedder).fechar()
            self.estado = "pronto"
            log.info("api_pronta")
        except Exception:
            self.estado = "falhou"
            log.exception("falha ao carregar o índice ou os modelos")
        finally:
            self._pronto.set()

    def carregar_em_segundo_plano(self) -> threading.Thread:
        thread = threading.Thread(target=self.carregar, name="carga-indice", daemon=True)
        thread.start()
        return thread

    def aguardar(self, timeout: float | None = None) -> bool:
        return self._pronto.wait(timeout)

    # --- por thread ---------------------------------------------------------------

    def conexao(self) -> sqlite3.Connection:
        conexao: sqlite3.Connection | None = getattr(self._local, "conexao", None)
        if conexao is None:
            conexao = esquema.abrir(self.config.index_path)
            self._local.conexao = conexao
        return conexao

    def buscador(self) -> Buscador:
        buscador: Buscador | None = getattr(self._local, "buscador", None)
        if buscador is None:
            assert self.modelos is not None
            buscador = Buscador(self.conexao(), self.modelos.embedder, self.modelos.reranker)
            self._local.buscador = buscador
        return buscador

    @property
    def rerank_disponivel(self) -> bool:
        return self.modelos is not None and self.modelos.reranker is not None
