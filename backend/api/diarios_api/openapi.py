"""Exporta `contract/openapi.json` de forma determinística (R00.4).

Uso:
    python -m diarios_api.openapi          # grava o arquivo
    python -m diarios_api.openapi --check  # falha (código 1) se o versionado divergir
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from diarios_api.main import criar_app

DESTINO = Path(__file__).resolve().parents[3] / "contract" / "openapi.json"


def gerar() -> str:
    esquema: dict[str, Any] = criar_app().openapi()
    return json.dumps(esquema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="só compara, sem gravar")
    args = parser.parse_args(argv)

    conteudo = gerar()
    if args.check:
        atual = DESTINO.read_text(encoding="utf-8") if DESTINO.exists() else ""
        if atual != conteudo:
            print(f"{DESTINO} desatualizado: rode `make openapi`.", file=sys.stderr)
            return 1
        return 0
    DESTINO.write_bytes(conteudo.encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
