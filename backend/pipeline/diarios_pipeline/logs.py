"""Logs da pipeline: uma linha JSON por evento, em stderr.

Nunca registre texto de ato nem dado pessoal. Os campos são métricas e identificadores.
"""

import json
import sys
from datetime import UTC, datetime
from typing import TextIO


def registrar(evento: str, *, saida: TextIO | None = None, **campos: object) -> None:
    linha = {"ts": datetime.now(UTC).isoformat(timespec="seconds"), "evento": evento, **campos}
    print(json.dumps(linha, ensure_ascii=False, default=str), file=saida or sys.stderr)
