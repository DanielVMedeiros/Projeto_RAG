"""Rate limit por IP em memória (R02.5). Janela deslizante de 60 s.

A API roda num processo só (spec 02, worker único), então a contagem em memória basta. Ela
some quando o processo reinicia, o que é aceitável para um limite de abuso.
"""

import math
import threading
import time
from collections import deque
from collections.abc import Callable

JANELA_S = 60.0


class LimitadorTaxa:
    def __init__(self, por_minuto: int, relogio: Callable[[], float] = time.monotonic) -> None:
        self._limite = por_minuto
        self._relogio = relogio
        self._acessos: dict[str, deque[float]] = {}
        self._trava = threading.Lock()
        self._ultima_limpeza = relogio()

    def registrar(self, chave: str) -> float | None:
        """Conta um acesso. Devolve `None` se liberado, ou os segundos até liberar."""
        agora = self._relogio()
        with self._trava:
            self._limpar(agora)
            fila = self._acessos.setdefault(chave, deque())
            while fila and agora - fila[0] >= JANELA_S:
                fila.popleft()
            if len(fila) >= self._limite:
                return max(1.0, math.ceil(JANELA_S - (agora - fila[0])))
            fila.append(agora)
            return None

    def _limpar(self, agora: float) -> None:
        """Descarta IPs sem acesso na última janela, para a memória não crescer."""
        if agora - self._ultima_limpeza < JANELA_S:
            return
        self._ultima_limpeza = agora
        for chave in [k for k, f in self._acessos.items() if not f or agora - f[-1] >= JANELA_S]:
            del self._acessos[chave]
