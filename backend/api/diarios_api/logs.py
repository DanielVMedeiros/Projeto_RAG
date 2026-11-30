"""Log JSON, uma linha por requisição (R02.7).

O IP nunca é gravado: só um hash HMAC com sal diário, gerado na memória do processo e
trocado a cada dia (UTC), que permite contar visitantes de um dia sem identificá-los. A
consulta vai truncada em 80 caracteres e com CPF mascarado.
"""

import hashlib
import hmac
import json
import logging
import secrets
import sys
import threading
from datetime import UTC, date, datetime
from typing import Any

from diarios_core.texto.mascaramento import mascarar_cpf

MAX_CONSULTA_LOG = 80


class FormatoJson(logging.Formatter):
    def format(self, registro: logging.LogRecord) -> str:
        evento: dict[str, Any] = {
            "ts": datetime.fromtimestamp(registro.created, UTC).isoformat(timespec="milliseconds"),
            "nivel": registro.levelname,
            "evento": registro.getMessage(),
        }
        campos = getattr(registro, "campos", None)
        if isinstance(campos, dict):
            evento.update(campos)
        if registro.exc_info:
            evento["erro"] = repr(registro.exc_info[1])
        return json.dumps(evento, ensure_ascii=False)


def configurar_logs(nivel: str) -> None:
    raiz = logging.getLogger("diarios_api")
    raiz.setLevel(nivel)
    if not any(getattr(h, "_diarios", False) for h in raiz.handlers):
        saida = logging.StreamHandler(sys.stdout)
        saida.setFormatter(FormatoJson())
        saida._diarios = True  # type: ignore[attr-defined]
        raiz.addHandler(saida)
    raiz.propagate = False


class HashIp:
    def __init__(self) -> None:
        self._segredo = secrets.token_bytes(32)
        self._trava = threading.Lock()
        self._dia: date | None = None
        self._sal = b""

    def __call__(self, ip: str | None, hoje: date | None = None) -> str | None:
        if not ip:
            return None
        hoje = hoje or datetime.now(UTC).date()
        with self._trava:
            if hoje != self._dia:
                self._dia = hoje
                self._sal = hmac.new(self._segredo, hoje.isoformat().encode(), "sha256").digest()
            sal = self._sal
        return hmac.new(sal, ip.encode(), hashlib.sha256).hexdigest()[:16]


def consulta_para_log(consulta: str) -> str:
    mascarada, _ = mascarar_cpf(consulta)
    return mascarada[:MAX_CONSULTA_LOG]
