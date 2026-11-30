# Medidas

Números medidos, com data, comando e o que foi medido. Metas e orçamentos ficam nas specs 01, 02, 03 e 09; aqui só entra o que foi medido.

## Front (spec 01)

| Data | Medida | Valor | Meta | Como |
|------|--------|-------|------|------|
| 2026-11-26 | Bundle inicial (JS, gzip) | 106,6 kB (`index` 90,3 kB + chunk compartilhado 16,3 kB) | ≤ 200 kB (R01.15) | `npx vite build` em `frontend/`; soma dos arquivos que `dist/index.html` carrega |
| 2026-11-26 | CSS inicial (gzip) | 2,7 kB | | idem |
| 2026-11-26 | Rotas sob demanda (JS, gzip) | ato 1,3 kB, alertas 1,0 kB, avaliação 2,2 kB | fora do bundle inicial (R01.17) | idem, um arquivo por rota |

LCP e CLS (R01.24) ainda não foram medidos.

## Busca e índice (spec 03)

| Data | Medida | Valor | Meta | Como |
|------|--------|-------|------|------|
| 2026-11-27 | RAM do processo com o e5-small carregado | 233 MB (era 446 MB com `tokenizer.json` e arena do ONNX ligada) | API em máquina de 512 MB | `EmbedderOnnx("data/modelos/e5-small")`, working set no Windows (ADR 0003) |
| 2026-11-27 | RAM após 30 buscas híbridas | 235 MB, pico 316 MB | idem | idem, `Buscador.buscar` sobre o índice de teste |
| 2026-11-27 | Pico ao embutir um lote de 32 atos (pipeline) | 705 MB | sem meta (roda no CI, não na API) | `embed_passages`, lotes de 16 com até 512 tokens |
| 2026-11-27 | Latência por estágio, p50 (índice de 74 chunks) | normalização 0,01 ms, embedding 1,8 ms, BM25 0,3 ms, vetorial 1,5 ms, fusão 0,1 ms, hidratação 4,2 ms | | 30 consultas com `debug=True` (R03.17) |
| 2026-11-27 | Vetorial em 80 mil chunks, filtro nos metadados do `vec0` | p50 98 a 122 ms, conforme o filtro | | `make eval-filtro-vetorial` (ADR 0009) |
| 2026-11-27 | Tamanho do índice sintético de 80 mil chunks | 138 MB | ≤ 150 MB (R03.16) | idem |
| 2026-11-27 | Índice de teste (Jaru, SJC, Corumbá; 6 edições, 40 atos, 74 chunks) | 1,8 MB, construído em 7,5 s | | `pipeline index` com `EMBEDDING_MODEL_DIR=data/modelos/e5-small` |

## API (spec 02)

| Data | Medida | Valor | Meta | Como |
|------|--------|-------|------|------|
| 2026-11-27 | RSS do processo da API (uvicorn, 1 worker, e5-small, sem rerank) | 255 MB, estável depois de 840 buscas | ≤ 450 MB (R02.11) | `backend/api/bench/bench.py --pid`, `psutil` |
| 2026-11-27 | `/search`, 300 requisições, concorrência 4, 120 consultas distintas | p50 31 ms, p95 40 ms, máx. 48 ms, 127 req/s | p95 ≤ 800 ms (R02.12) | `python backend/api/bench/bench.py --url http://127.0.0.1:8001` |

Medido no Windows 11, local, com o índice de teste (40 atos, 74 chunks). As metas falam de índice completo no host-alvo, então os números valem como linha de base e não fecham R02.11 nem R02.12. No Windows, use `127.0.0.1` no cliente: com `localhost`, o `httpx` tenta IPv6 antes e soma cerca de 2 s à primeira requisição de cada conexão.
