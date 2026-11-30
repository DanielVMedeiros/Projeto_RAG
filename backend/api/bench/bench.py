"""Benchmark de `/search` (R02.11 e R02.12): p50, p95 e RSS do processo da API.

Suba a API com o rate limit alto, senão o próprio benchmark leva 429:

    RATE_LIMIT_SEARCH=100000 uvicorn diarios_api.main:app --port 8000
    python backend/api/bench/bench.py --url http://127.0.0.1:8000 --pid <pid do uvicorn>

As consultas variam para não medir só o cache de embeddings (R02.4); `--repetir` controla
quantas vezes cada uma volta. Com `--pid`, o RSS é lido pelo `psutil` antes e depois.
O resultado sai em JSON (`--saida`) para colar em `docs/medidas.md`.

A spec previa k6 ou Locust; um script em Python com `httpx` mede o mesmo (latência do
cliente, com concorrência) sem instalar outra ferramenta, e roda igual no host-alvo.
"""

import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

TERMOS = [
    "merenda escolar", "transporte escolar", "aquisição de medicamentos", "reforma de escola",
    "limpeza urbana", "combustível para a frota", "material de expediente", "pavimentação",
    "contratação de show", "locação de veículos", "obra de drenagem", "uniformes escolares",
    "equipamentos hospitalares", "serviço de vigilância", "coleta de lixo", "iluminação pública",
    "gêneros alimentícios", "construção de creche", "manutenção predial", "software de gestão",
]  # fmt: skip
MODIFICADORES = ["", " 2025", " pregão", " dispensa", " contrato", " registro de preços"]


def consultas(n: int, repetir: int) -> list[str]:
    unicas = [t + m for m in MODIFICADORES for t in TERMOS]
    base = unicas[: max(1, n // repetir)]
    repetidas = [q for q in base for _ in range(repetir)]
    return [repetidas[i % len(repetidas)] for i in range(n)]


def rss_mb(pid: int | None) -> float | None:
    if pid is None:
        return None
    import psutil

    return round(psutil.Process(pid).memory_info().rss / 2**20, 1)


def _percentil(valores: list[float], p: float) -> float:
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, round(p * (len(ordenados) - 1)))]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url", default="http://127.0.0.1:8000"
    )  # no Windows, "localhost" tenta IPv6 antes e soma 2 s
    parser.add_argument("--requisicoes", type=int, default=300)
    parser.add_argument("--concorrencia", type=int, default=4)
    parser.add_argument("--repetir", type=int, default=2, help="vezes que cada consulta volta")
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--pid", type=int, help="PID da API, para medir o RSS")
    parser.add_argument("--saida", type=Path)
    args = parser.parse_args(argv)

    with httpx.Client(base_url=args.url, timeout=30) as cliente:
        saude = cliente.get("/health")
        if saude.status_code != 200:
            print(f"API não está pronta: {saude.status_code} {saude.text}", file=sys.stderr)
            return 1
        rss_antes = rss_mb(args.pid)
        lista = consultas(args.requisicoes, args.repetir)

        def uma(q: str) -> tuple[float, int]:
            inicio = time.perf_counter()
            r = cliente.get("/search", params={"q": q, "rerank": str(args.rerank).lower()})
            return (time.perf_counter() - inicio) * 1000, r.status_code

        inicio = time.perf_counter()
        with ThreadPoolExecutor(args.concorrencia) as executor:
            medidas = list(executor.map(uma, lista))
        duracao = time.perf_counter() - inicio
        rss_depois = rss_mb(args.pid)

    latencias = [ms for ms, codigo in medidas if codigo == 200]
    erros = sum(1 for _, codigo in medidas if codigo != 200)
    relatorio = {
        "url": args.url,
        "requisicoes": len(medidas),
        "erros": erros,
        "concorrencia": args.concorrencia,
        "consultas_distintas": len(set(lista)),
        "rerank": args.rerank,
        "p50_ms": round(statistics.median(latencias), 1) if latencias else None,
        "p95_ms": round(_percentil(latencias, 0.95), 1) if latencias else None,
        "max_ms": round(max(latencias), 1) if latencias else None,
        "req_por_s": round(len(medidas) / duracao, 1),
        "rss_mb_antes": rss_antes,
        "rss_mb_depois": rss_depois,
        "n_atos": saude.json()["n_atos"],
    }
    texto = json.dumps(relatorio, ensure_ascii=False, indent=2)
    print(texto)
    if args.saida:
        args.saida.write_text(texto + "\n", "utf-8")
    return 0 if erros == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
