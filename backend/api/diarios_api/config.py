"""Configuração da API por variáveis de ambiente (spec 02). Nada é lido de arquivo `.env`:
quem roda a API (Makefile, Docker, host) define o ambiente."""

import os
from dataclasses import dataclass
from pathlib import Path


def _booleano(valor: str | None) -> bool:
    return (valor or "").strip().lower() in {"1", "true", "sim", "yes", "on"}


@dataclass(frozen=True)
class Configuracao:
    index_path: Path = Path("data/index.sqlite")
    # Vazio: `EmbedderHash` (sem semântica), para testes e demonstração sem download.
    embedding_model_dir: Path | None = None
    embedding_model_file: str = "model_quantized.onnx"
    rerank_model_dir: Path | None = None
    rerank_enabled: bool = False
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)
    rate_limit_search: int = 30  # por minuto e por IP (R02.5)
    log_level: str = "INFO"
    eval_summary_path: Path = Path("data/eval/resultados/resumo.json")
    tamanho_cache_embeddings: int = 512  # R02.4

    @classmethod
    def do_ambiente(cls) -> "Configuracao":
        embedding = os.environ.get("EMBEDDING_MODEL_DIR") or ""
        rerank = os.environ.get("RERANK_MODEL_DIR") or ""
        origens = os.environ.get("CORS_ORIGINS") or "http://localhost:5173"
        return cls(
            index_path=Path(os.environ.get("INDEX_PATH") or "data/index.sqlite"),
            embedding_model_dir=Path(embedding) if embedding else None,
            embedding_model_file=os.environ.get("EMBEDDING_MODEL_FILE") or "model_quantized.onnx",
            rerank_model_dir=Path(rerank) if rerank else None,
            rerank_enabled=_booleano(os.environ.get("RERANK_ENABLED")),
            cors_origins=tuple(o.strip() for o in origens.split(",") if o.strip()),
            rate_limit_search=int(os.environ.get("RATE_LIMIT_SEARCH") or 30),
            log_level=(os.environ.get("LOG_LEVEL") or "INFO").upper(),
            eval_summary_path=Path(
                os.environ.get("EVAL_SUMMARY_PATH") or "data/eval/resultados/resumo.json"
            ),
        )
