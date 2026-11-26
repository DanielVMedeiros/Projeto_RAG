"""HTTP comum às fontes (R05.2): User-Agent com contato, backoff, timeout e downloads.

Toda fonte que fala HTTP usa `ClienteHttp`, então as regras de educação com o
servidor (identificar-se, esperar em 429 e 5xx, no máximo 2 downloads ao mesmo
tempo) valem igual para os diários oficiais e o PNCP.
"""

import os
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path

import httpx

from diarios_pipeline.ingestao.fonte import EdicaoFonte
from diarios_pipeline.logs import registrar

CONTATO_PADRAO = "https://github.com/DanielVMedeiros/Projeto_RAG"
DOWNLOADS_CONCORRENTES = 2  # R05.2
TENTATIVAS = 5
ESPERA_BASE_S = 1.0
ESPERA_MAXIMA_S = 60.0
STATUS_TRANSITORIOS = frozenset({429, 500, 502, 503, 504})

Params = list[tuple[str, str | int | float | bool | None]]


class FonteHttpError(RuntimeError):
    """Resposta inesperada da fonte ou falha que persistiu depois das tentativas."""


def user_agent(contato: str | None = None) -> str:
    """User-Agent identificado com contato (R05.2). O contato vem do ambiente."""
    return f"diarios-rag/0.0 (+{contato or os.environ.get('FONTES_CONTATO') or CONTATO_PADRAO})"


def espera_backoff(tentativa: int, retry_after: str | None = None) -> float:
    """Espera antes da próxima tentativa: `Retry-After` em segundos, se vier; senão 2^n."""
    if retry_after is not None:
        try:
            return min(max(float(retry_after), 0.0), ESPERA_MAXIMA_S)
        except ValueError:
            pass
    return float(min(ESPERA_BASE_S * 2**tentativa, ESPERA_MAXIMA_S))


def nome_arquivo(edicao: EdicaoFonte) -> str:
    """Nome do PDF local, seguro para qualquer sistema de arquivos."""
    return re.sub(r"[^0-9A-Za-z_-]+", "_", f"{edicao.fonte}_{edicao.fonte_id}") + ".pdf"


class ClienteHttp:
    def __init__(
        self,
        *,
        contato: str | None = None,
        transporte: httpx.BaseTransport | None = None,
        dormir: Callable[[float], None] | None = None,
        timeout_s: float = 30.0,
        timeout_download_s: float = 120.0,
    ) -> None:
        self._cliente = httpx.Client(
            headers={"User-Agent": user_agent(contato)},
            timeout=timeout_s,
            transport=transporte,
            follow_redirects=True,
        )
        self._dormir = dormir or time.sleep
        self._timeout_download = timeout_download_s
        self._downloads = threading.BoundedSemaphore(DOWNLOADS_CONCORRENTES)

    def fechar(self) -> None:
        self._cliente.close()

    def _com_retentativa(self, fazer: Callable[[], httpx.Response]) -> httpx.Response:
        for tentativa in range(TENTATIVAS):
            ultima = tentativa == TENTATIVAS - 1
            try:
                resposta = fazer()
            except httpx.TransportError as erro:
                if ultima:
                    raise FonteHttpError(f"falha de rede: {type(erro).__name__}") from erro
                espera = espera_backoff(tentativa)
                registrar("http_retentativa", motivo=type(erro).__name__, espera_s=espera)
                self._dormir(espera)
                continue
            if resposta.status_code not in STATUS_TRANSITORIOS:
                resposta.raise_for_status()
                return resposta
            if ultima:
                raise FonteHttpError(f"HTTP {resposta.status_code} após {TENTATIVAS} tentativas")
            espera = espera_backoff(tentativa, resposta.headers.get("Retry-After"))
            registrar("http_retentativa", motivo=resposta.status_code, espera_s=espera)
            resposta.close()
            self._dormir(espera)
        raise AssertionError("inalcançável")

    def get(self, url: str, params: Params | None = None) -> httpx.Response:
        return self._com_retentativa(lambda: self._cliente.get(url, params=params))

    def baixar_pdf(self, edicao: EdicaoFonte, destino: Path) -> Path:
        """Baixa `edicao.url_pdf` em `destino` (escrita atômica, no máximo 2 simultâneos)."""
        destino.mkdir(parents=True, exist_ok=True)
        caminho = destino / nome_arquivo(edicao)
        parcial = caminho.with_suffix(".pdf.parcial")
        with self._downloads:
            resposta = self._com_retentativa(
                lambda: self._cliente.get(edicao.url_pdf, timeout=self._timeout_download)
            )
            if not resposta.content.startswith(b"%PDF"):
                raise FonteHttpError(f"download de {edicao.id} não é PDF")
            parcial.write_bytes(resposta.content)
        parcial.replace(caminho)
        return caminho
