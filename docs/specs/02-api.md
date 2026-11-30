# 02. API

Status: 🟨 parcial (10/11 feitas, 9 aguardando aprovação, 1 parcial)
Depende de: 00, 03
Bloqueia: 01 (integração real), 09

## Objetivo

Expor o núcleo de busca por HTTP de forma estável, rápida e sem estado, rodando dentro dos limites de um host gratuito (512 MB de RAM, disco efêmero, cold start).

## Escopo

Dentro: rotas, validação, erros, CORS, rate limit, logs, health, benchmark.
Fora: lógica de busca (spec 03), autenticação, escrita de qualquer dado.

## Endpoints

| Método e rota | Resposta | Observação |
|---------------|----------|------------|
| `GET /search` | `RespostaBusca` | Parâmetros: `q`, `municipio_id` (repetível), `tipo` (repetível), `data_inicio`, `data_fim`, `limite`, `modo`, `rerank`, `debug`. |
| `GET /atos/{id}` | `AtoDetalhe` | 404 com `ErroAPI` se não existir. |
| `GET /municipios` | `list[MunicipioCobertura]` | Cobertura e intervalo de datas por município. |
| `GET /alertas/temas` | `list[TemaAlerta]` | Temas e últimos casamentos, lidos do índice. |
| `GET /eval/summary` | `ResumoAvaliacao` | Lido de um JSON embutido na imagem. |
| `GET /health` | `Saude` | 503 enquanto índice e modelos não estiverem carregados. |

## Estrutura

`backend/api/diarios_api/` com `main.py` (app e lifespan), `rotas/`, `config.py` (variáveis de ambiente), `dependencias.py` (buscador singleton), `logs.py`.

Também `config.py`, `estado.py` (carga e conexões), `cache.py`, `taxa.py` e `erros.py`; benchmark em `backend/api/bench/bench.py`.

Variáveis: `INDEX_PATH`, `EMBEDDING_MODEL_DIR`, `EMBEDDING_MODEL_FILE`, `RERANK_MODEL_DIR`, `RERANK_ENABLED`, `CORS_ORIGINS`, `RATE_LIMIT_SEARCH`, `LOG_LEVEL`, `EVAL_SUMMARY_PATH`. A `MODELS_DIR` saiu: cada modelo tem a própria pasta (ADR 0003).

## Requisitos

- R02.1 A API deve expor exatamente os endpoints da tabela, com `operationId` estáveis e descrições em português no OpenAPI.
- R02.2 Em `GET /search`, `q` deve ter de 2 a 300 caracteres, `limite` de 1 a 20 (padrão 10), no máximo 20 municípios, datas em ISO 8601 e `tipo` dentro de `TipoAto`. Entrada inválida deve produzir 422 com `ErroAPI` (`consulta_invalida`).
- R02.3 No startup (lifespan), a API deve abrir o índice em modo somente leitura (`mode=ro`), carregar a extensão sqlite-vec e os modelos ONNX. Enquanto isso não terminar, `/health` deve responder 503 com `status="iniciando"`.
- R02.4 A API deve manter cache LRU de embeddings de consulta (512 entradas), chaveado pela consulta normalizada.
- R02.5 A API deve aplicar rate limit por IP em `/search` (meta: 30 por minuto) e responder 429 com `Retry-After` e `ErroAPI` (`limite_de_taxa`).
- R02.6 A API deve aceitar CORS apenas das origens em `CORS_ORIGINS`.
- R02.7 A API deve registrar um log JSON por requisição com `request_id`, rota, status, latência total e latência por estágio. O IP deve ser registrado apenas como hash com sal diário. O texto da consulta deve ser truncado em 80 caracteres no log.
- R02.8 Quando `RERANK_ENABLED=false` e `rerank=true` for pedido, então a API deve ignorar o rerank e devolver `rerank_aplicado=false`.
- R02.9 A API deve enviar `Cache-Control: public, max-age=300` em `/municipios`, `/alertas/temas` e `/eval/summary`, e `private, max-age=60` em `/search` e `/atos/{id}`.
- R02.10 A API não deve gravar nada em disco.
- R02.11 Com índice completo e rerank desligado, o RSS do processo deve ficar em no máximo 450 MB (meta), medido e registrado.
- R02.12 Com índice completo e rerank desligado, a latência p95 de `/search` deve ser no máximo 800 ms (meta), medida no host-alvo com `backend/api/bench/bench.py`.
- R02.13 Todo erro deve usar o formato `ErroAPI`. Exceções não tratadas devem virar 500 com `ErroAPI` genérico, sem stack trace na resposta.
- R02.14 Toda consulta SQL deve ser parametrizada. Nenhuma concatenação de entrada do usuário.

## Decisões de design

- **Estado zero.** Sem escrita e sem sessão, a API escala a zero e reinicia sem perder nada. É o que torna viável um host gratuito de disco efêmero.
- **Worker único.** Os modelos ocupam memória, então um processo `uvicorn` com um worker. A concorrência vem do `async` e de `run_in_threadpool` para as partes de CPU.
- **Modelos únicos, conexões por thread.** O embedder (com o cache) e o reranker são carregados uma vez, no lifespan. Cada thread do threadpool abre a própria conexão somente leitura e o próprio `Buscador`, porque o `sqlite3` não compartilha conexão entre threads; como o índice nunca muda, as conexões não disputam nada.
- **Carga em segundo plano.** O lifespan dispara a carga numa thread e a API já aceita conexões. Assim o `/health` consegue responder 503 durante a carga (R02.3), em vez de o processo nem aceitar conexão. O `meta` do índice é lido primeiro, então o 503 já traz um `Saude` com `status="iniciando"`. Antes disso, ou se a carga falhar, o corpo é um `ErroAPI` com `indice_indisponivel`.
- **`erro_interno` no contrato (R02.13).** O `ErroAPI.codigo` ganhou `erro_interno` para o 500 genérico, que não cabia em nenhum dos quatro códigos anteriores.
- **Latência por estágio sempre no log (R02.7).** A rota sempre pede `debug` ao buscador, registra as latências e só devolve o `debug` a quem pediu.
- **CPF mascarado também no log.** A consulta vai para o log truncada em 80 caracteres e com CPF mascarado (`diarios_core.texto.mascaramento`, que saiu da pipeline para o core).
- **IP em hash.** O hash é um HMAC com sal derivado de um segredo aleatório do processo e da data UTC. Conta visitantes de um dia, não identifica ninguém e muda quando o processo reinicia.
- **Rate limit em memória.** Janela deslizante de 60 s por IP, que basta com um processo só. Requisições inválidas também contam.
- **Temas de alerta e resumo da avaliação.** `/alertas/temas` devolve lista vazia até a spec 08 criar `config/alertas.yml`. `/eval/summary` lê `EVAL_SUMMARY_PATH` na carga e responde 404 (`nao_encontrado`) enquanto a spec 07 não publicar o resumo.
- **Benchmark em Python.** A spec previa k6 ou Locust. Um script com `httpx` e threads mede o mesmo (latência do cliente com concorrência e RSS do processo) sem instalar outra ferramenta e roda igual no host-alvo.

## Critérios de aceitação

- Testes de contrato (TestClient) passam contra `tests/fixtures/mini_index.sqlite`, incluindo 422, 404 e 429.
- `contract/openapi.json` está versionado e sem diff.
- Relatório de `backend/api/bench/` com p50 e p95 e o RSS medido, commitado em `docs/medidas.md`.
- `/health` muda de 503 para 200 após o startup, verificado em teste.

## Testes

Contrato com `httpx` e TestClient sobre o índice mini. Testes de borda da validação (limites de `q`, `limite`, datas invertidas). Teste do rate limit com limite baixo por configuração. Teste de que nenhuma rota escreve em disco (diretório somente leitura no teste).

## Tarefas

- [?] App, lifespan e configuração por ambiente
- [?] Modelos de erro e handlers de exceção
- [?] `GET /search` com validação e tradução para `ConsultaBusca`
- [?] `GET /atos/{id}`, `/municipios`, `/alertas/temas`, `/eval/summary` (`/alertas/temas` vazio até a spec 08)
- [?] `/health` com estado de inicialização
- [?] CORS, rate limit e cabeçalhos de cache
- [?] Logs JSON com latência por estágio e IP em hash
- [?] Cache LRU de embeddings de consulta
- [x] Exportar OpenAPI determinístico (spec 00, R00.4)
- [~] Script de benchmark e registro de p95 e RSS (script pronto e medido localmente com o índice de teste; falta medir no host-alvo com o índice completo)
- [?] Testes de contrato e de borda
