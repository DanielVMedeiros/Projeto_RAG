# Arquitetura e decisões do diarios-rag

Este documento reúne todas as decisões de arquitetura do projeto: as que estão nas specs, as que foram tomadas na implementação da spec 00 e as que ainda estão em aberto. Ele serve para ler o projeto inteiro de uma vez. A fonte de verdade continua sendo cada spec em `docs/specs/`. Se este documento divergir de uma spec, vale a spec, e este arquivo deve ser corrigido.

Cada decisão aparece com uma etiqueta:

- **[spec NN]**: decidida na spec indicada, ainda não implementada, salvo menção.
- **[implementado]**: já existe no código (spec 00).
- **[em aberto]**: ainda sem decisão; vira ADR em `docs/adr/` quando for tomada.

Atualizado em 2026-11-24, ao fim da implementação da spec 00.

---

## 1. O que o sistema é

O sistema faz busca e alertas sobre diários oficiais municipais e dados de licitação em português. A pessoa digita uma pergunta ("quem fornece a merenda das escolas em 2026?") e recebe os **atos** (portarias, avisos de licitação, extratos de contrato) mais relevantes. Cada resultado traz o trecho destacado, os campos estruturados (valor, contratado, vigência) e o link para a página exata do PDF original.

É um projeto de portfólio com três ambições, que explicam a maioria das decisões:

1. **Custo de infraestrutura zero.** Tudo roda em planos gratuitos, e por isso a API cabe em 512 MB, o disco é efêmero e há cold start.
2. **Qualidade medida.** Toda alegação de qualidade tem número gerado por script, com intervalo de confiança.
3. **Engenharia legível.** Specs, ADRs, contrato único e testes que citam requisitos.

## 2. Visão geral

```text
                       GitHub Actions (cron diário)
 ┌───────────────────────────────────────────────────────────────────────┐
 │  Diários / PNCP ──► ingest ──► segment ──► extract ──► build-index    │
 │   (sites, API)      (05)        (04)        (06)          (03)        │
 │                       │           │           │             │         │
 │                       ▼           ▼           ▼             ▼         │
 │                   ┌──────────────────────────────┐   ┌────────────┐   │
 │                   │   warehouse.sqlite (canônico) │──►│ index.sqlite│   │
 │                   └──────────────────────────────┘   └─────┬──────┘   │
 │                       eval (07) ◄────────────────────────┤           │
 │                       alert (08) ──► Telegram (canais públicos)       │
 │  publica warehouse + índice no release `data-latest` (com sha256)     │
 └──────────────────────────────────────────────┬────────────────────────┘
                                                │ deploy hook
                                                ▼
                     Imagem Docker da API (02): índice + modelos ONNX embutidos
                                                │ HTTP (JSON, contrato único)
                                                ▼
                            Front estático React (01) em GitHub/Cloudflare Pages
```

Há dois bancos SQLite, com papéis diferentes:

| | `warehouse.sqlite` | `index.sqlite` |
|---|---|---|
| Papel | Canônico: tudo o que a pipeline produziu | Artefato de busca, descartável |
| Escrita | Pipeline, incremental | Reconstruído inteiro a cada geração |
| Leitura | Pipeline | API, em modo somente leitura |
| Tamanho | Cresce com o tempo | Orçamento de 150 MB (meta) |
| Onde vive | Release `data-latest` | Embutido na imagem da API |

## 3. Invariantes (valem para todas as partes)

Vêm do `CLAUDE.md`. Quebrar qualquer uma delas é bug, não escolha.

| Invariante | Por quê | Como é garantida |
|---|---|---|
| Custo zero | Projeto de portfólio sustentável | `docs/custos.md` com limite e data de cada serviço (spec 09) |
| Nenhum segredo no repositório | Segurança | Variáveis de ambiente, `.env.example` **[implementado]**, gitleaks no CI (spec 09) |
| CPF mascarado na ingestão, antes de gravar | LGPD e publicação aberta dos dados | Mascaramento na spec 05; nada com CPF chega ao warehouse, ao índice, aos logs ou ao release |
| Toda etapa idempotente | A pipeline roda por cron e pode cair no meio | Ids derivados do conteúdo, caches, `alertas_envios` gravado após o envio |
| Qualidade só com número de script | Credibilidade | `backend/eval/` gera os números; o README só cita o que vem de lá |
| Testes unitários sem rede nem modelo grande | CI rápido e determinístico | Marcador `@pytest.mark.integration`, excluído por padrão **[implementado]** |
| Orçamentos de recurso só mudam com ADR | Caber no plano gratuito | Specs 02, 03 e 09 |

## 4. Organização do código

### 4.1 Monorepo com uv workspace **[implementado]**

```text
backend/core/      diarios_core      biblioteca pura: contrato, texto, busca, índice, warehouse
backend/api/       diarios_api       FastAPI (depende de core)
backend/pipeline/  diarios_pipeline  CLI Typer: ingestão, segmentação, extração, índice, alertas
backend/eval/      diarios_eval      código da avaliação: métricas, ablação, relatórios
frontend/                            React + Vite (projeto npm separado)
contract/                            openapi.json e exemplos JSON: a ponte entre API e front
data/eval/                           dados versionados da avaliação (golden set, resultados)
docs/                                specs, ADRs, arquitetura e status
```

**Decisão: agrupar a raiz por papel** (código Python em `backend/`, React em `frontend/`, documentação em `docs/`). Antes, os quatro pacotes, o front, as specs e os documentos soltos dividiam a raiz, e era difícil saber onde procurar. `backend/` reúne todo o Python, inclusive a pipeline e a avaliação, que não são servidor mas rodam do mesmo lado e compartilham o `core`. O `openapi.json` mora em `contract/` porque é o artefato que os dois lados leem. Os dados da avaliação ficam em `data/eval/`, separados do código em `backend/eval/`. O resto de `data/` (índice, modelos, warehouse) é local e ignorado pelo git.

**Por que `backend/core/diarios_core/` repete o nome.** A pasta de fora é o pacote do workspace (tem o `pyproject.toml` e os testes). A de dentro é o módulo importável (`import diarios_core`). O prefixo `diarios_` evita colisão com nomes genéricos como `core` e `api` no ambiente Python.

**Decisão: o `core` não importa FastAPI, PyMuPDF, ocrmypdf nem bibliotecas de LLM** (R00.2).
O motivo é prático: a imagem Docker da API leva só `core` e `api`. Se o `core` arrastasse PyMuPDF ou um SDK de LLM, a imagem cresceria e o orçamento de memória (450 MB) ficaria mais difícil de cumprir. Um teste de arquitetura (`backend/core/tests/test_arquitetura.py`) lê o código do `core` (AST) e as dependências do `backend/core/pyproject.toml`, e falha se encontrar alguma proibida. A falha foi verificada de propósito uma vez.

**Decisão: o pacote raiz do workspace é virtual** (`package = false`). Ele só agrega os quatro membros, para que `uv sync` instale tudo de uma vez.

**Decisão: pastas de pacote sem `src/`** (`backend/core/diarios_core/`). O layout segue o que a spec descreve. O backend de build é o `uv_build`, com `module-root = ""`.

### 4.2 Convenções

- Identificadores de domínio em português sem acento (`ato`, `edicao`, `licitacao`). Termos técnicos consagrados ficam em inglês (`chunk`, `embedding`, `rerank`).
- Datas em ISO 8601. Dinheiro em **centavos inteiros** com campo `moeda` (`BRL` ou `EUR`). Isso evita erro de ponto flutuante e prepara a fonte portuguesa.
- Logs em JSON, uma linha por evento, sem texto completo de ato e sem dados pessoais.

## 5. O contrato entre API e front **[implementado]**

### 5.1 Fonte única de tipos

`backend/core/diarios_core/contrato.py` define, em Pydantic v2, todos os tipos trocados por HTTP (R00.3). O fluxo de geração é:

```text
backend/core/diarios_core/contrato.py  (Pydantic, escrito à mão)
        │  FastAPI
        ▼
contract/openapi.json               (gerado, versionado)
        │  openapi-typescript
        ▼
frontend/src/api/schema.d.ts        (gerado, versionado)
        │  openapi-fetch
        ▼
frontend/src/api/cliente.ts         (cliente tipado; nenhum tipo de resposta escrito à mão)
```

Detalhes das decisões:

- **`extra="forbid"` e `frozen=True` em todos os modelos.** Campo inesperado é erro, não silêncio. Modelos imutáveis podem ser compartilhados entre threads (a API usa um buscador singleton).
- **Geração determinística** (R00.4): `python -m diarios_api.openapi` grava o JSON com chaves ordenadas, indentação fixa e UTF-8. O `operationId` de cada rota é o nome da função (`buscar`, `obter_ato`, `listar_municipios`, `listar_temas_alerta`, `resumo_avaliacao`, `saude`), e não o padrão do FastAPI, que muda quando a rota muda.
- **Checagem de diff no CI** (R00.4, R00.5): `make openapi-check` regenera os dois arquivos e falha se divergirem dos versionados. Assim, mudar o contrato sem atualizar o front é impossível.
- **`separate_input_output_schemas=False`**, para que cada modelo apareça uma vez só no OpenAPI e os nomes de tipo no front sejam estáveis.
- **Snippet como lista de trechos** (`TrechoSnippet[]`, com `destaque: bool`). A API nunca devolve HTML, e o front renderiza elementos React. Isso fecha a porta para XSS (R01.5).
- **`CamposExtraidos` é uma união discriminada por `tipo`** (`CamposLicitacao | CamposContrato`). O front escolhe o componente com um `switch` exaustivo verificado pelo `tsc`. A estrutura já está em `backend/core/diarios_core/schemas/atos.py` porque o contrato depende dela. Os validadores (CNPJ, janelas de data, faixas de valor) são da spec 06.
- **Erros sempre em `ErroAPI`** (`codigo` + `mensagem`), com códigos fechados: `consulta_invalida`, `limite_de_taxa`, `indice_indisponivel` e `nao_encontrado`.

### 5.2 Exemplos do contrato

`contract/exemplos/*.json` tem uma resposta de exemplo por rota (dados fictícios). Os exemplos servem a dois lados ao mesmo tempo (R00.6):

- O `core` valida cada um contra o modelo Pydantic (`backend/core/tests/test_exemplos_contrato.py`), incluindo ida e volta sem perda.
- O front usa esses mesmos arquivos como respostas do MSW (`frontend/src/mocks/handlers.ts`).

A consequência é que o front pode ser desenvolvido sem backend, com a garantia de que os mocks têm a forma real.

## 6. Warehouse **[implementado: esquema e migrações]**

Arquivo SQLite com as tabelas `meta`, `edicoes`, `paginas`, `atos`, `extracoes_cache` e `alertas_envios`. O DDL completo está em `backend/core/diarios_core/migracoes/0001_inicial.sql`.

Decisões:

- **Migrações numeradas são a única fonte do esquema.** O DDL inicial é a migração `0001`. `criar(path)` aplica todas, e `abrir(path)` aplica só as que faltam (R00.7). Assim não existe "esquema atual" separado das migrações para divergir delas.
- **As migrações ficam dentro do pacote** (`backend/core/diarios_core/migracoes/`). A spec original dizia `core/migracoes/`; a mudança, registrada no R00.7, garante que elas vão junto quando o pacote é instalado (por exemplo, na imagem Docker).
- **Uma transação por migração**, junto com a atualização de `meta.schema_versao`. Uma migração que falha não deixa o arquivo pela metade nem avança a versão (há teste para isso).
- **Arquivo mais novo que o código é erro.** Isso evita que uma versão antiga do código escreva num esquema que não conhece.
- **Conexões com `PRAGMA foreign_keys = ON`** e modo somente leitura disponível (`mode=ro`), que a API vai usar no índice.
- **Id do ato derivado do conteúdo:** `sha1(edicao_id || ':' || sha1(texto_normalizado))[:16]` **[spec 00, usado na 04]**. O mesmo texto gera o mesmo id mesmo que a ordem na edição mude, o que protege a deduplicação de alertas. Contrapartida: se a segmentação mudar a fronteira de um ato, o id muda. Por isso o alerta tem a opção `--baseline` (spec 08).
- **Warehouse separado do índice.** O warehouse cresce e é canônico. O índice é pequeno e reconstruível a qualquer momento.

## 7. Pipeline de dados

### 7.1 Ingestão (spec 05) **[spec 05]**

```text
FonteDiarios.listar -> baixar PDF -> sha256 -> texto por página
   -> (OCR se necessário) -> qualidade -> mascarar CPF -> gravar edicoes e paginas
```

- **Fonte atrás de um Protocol** (`FonteDiarios`). Cada município escolhe o adaptador; as implementações em uso são `Dionet` (Rio de Janeiro, São José dos Campos, Corumbá e Jaru) e `Petropolis`, lidas direto dos sites oficiais; o projeto deixou de usar a API do Querido Diário (ADR 0010). O PNCP e o adaptador português (DRE) entram depois sem tocar no resto.
- **Texto próprio, extraído por página** (PyMuPDF, com ocrmypdf quando o texto nativo é ruim), em vez de só o `txt` da fonte. Citar a página exata exige texto por página, e guardá-lo permite resegmentar sem baixar o PDF de novo. O PDF em si não é persistido. O `txt` da fonte vira linha de base de comparação (ADR 0008).
- **Mascaramento de CPF antes de qualquer gravação** (ADR 0006).
- **Estágios versionados** (`versao_ingestao`, `versao_segmentacao`, `versao_extracao`). Mudar uma regra reprocessa só o necessário.
- **Cliente educado:** paginação, `User-Agent` identificado, backoff em 429/5xx, no máximo 2 downloads simultâneos.
- Meta: execução diária incremental de 5 a 10 municípios em até 30 min no runner do Actions.

### 7.2 Segmentação e chunking (spec 04) **[spec 04]**

- **O chunk natural é o ato.** Um aviso de licitação responde a uma pergunta inteira. A janela fixa corta atos ao meio e mistura atos vizinhos.
- **Detecção por cabeçalho**: remove cabeçalho e rodapé repetidos do jornal, normaliza a linha (maiúsculas, sem acento, "P O R T A R I A" vira "PORTARIA") e casa com padrões por tipo.
- **Padrões em arquivo de dados** (`backend/pipeline/segmentacao/padroes.yml`), para ajustar sem mexer no código e testar em tabela.
- **Fallback**: trechos sem cabeçalho viram atos `outro` por parágrafo. É a segmentação ingênua do marco M1.
- **Ato longo divide por seção** ("DO OBJETO", "CLÁUSULA").
- **Janela fixa existe só como baseline da ablação**, mapeada ao ato por maior sobreposição (ADR 0002).

### 7.3 Extração estruturada (spec 06) **[spec 06]**

- Só para atos `licitacao` e `contrato`; os demais ficam `nao_aplicavel`.
- **Tudo opcional, exceto `tipo` e `moeda`.** Campo ausente é `null`, e é isso que permite medir alucinação (previsto não nulo quando o gabarito é nulo).
- **Validação como segunda opinião**: dígito verificador de CNPJ, datas em até ±5 anos da edição, `vigencia_fim >= vigencia_inicio` e centavos de 0 até menos de 10^13. Se a validação falhar, o erro volta ao modelo em até 2 novas tentativas.
- **Dois extratores atrás de um Protocol** (`ExtratorLLM`): API gratuita (Gemini) e modelo local (Ollama), comparados no mesmo gabarito. O nome do modelo vem de configuração, nunca do código.
- **Cache por (sha256 do texto, provedor, modelo, versão do prompt)**: reexecutar não gasta chamada. Token bucket (`EXTRACTION_RPM`) e teto por execução (`EXTRACTION_MAX_CALLS_PER_RUN`) mantêm a extração dentro do plano gratuito.
- Prompt versionado em `backend/pipeline/extracao/prompts/vN.md`.

## 8. Busca (spec 03) **[spec 03]**

```text
consulta -> normalizar (Snowball pt) -> ┬-> BM25 (FTS5)        ─┐
                                        └-> embedding -> vetorial (sqlite-vec) ─┤
                                                     RRF ◄─────────────────────┘
                                   -> dedup por ato -> (rerank opcional) -> snippet -> hidratação
```

- **SQLite para tudo** (FTS5 + sqlite-vec) num arquivo só, somente leitura. Não exige servidor de banco nem vetorial, o que mantém o custo zero (ADR 0001).
- **Stemming feito em Python antes do FTS5**, porque o FTS5 não tem stemmer de português. A mesma função `normalizar_para_busca` roda na indexação e na consulta, e um teste de simetria protege contra divergência, que degradaria o BM25 em silêncio.
- **FTS5 sem conteúdo** (`content=''`) guarda só os radicais. Por isso o snippet é gerado em Python a partir do texto original.
- **Chunk guardado por deslocamento** (`inicio`, `fim` no texto do ato), sem duplicar texto, para caber no orçamento de 150 MB.
- **Embeddings E5 multilíngues (384 dimensões) em ONNX Runtime**, com os prefixos obrigatórios `passage: ` e `query: `. O texto embutido leva contexto (`tipo | município | data | título`), que não aparece no texto exibido (ADR 0003).
- **Fusão por RRF**: combina posições, não scores, então BM25 e vetorial não precisam de calibração entre si. Consequência: o score do RRF não serve de limiar absoluto (ver alertas).
- **Rerank opcional**, desligável por `RERANK_ENABLED`, porque é o primeiro corte se o orçamento de memória apertar (ADR 0004).
- **Filtros no vetorial decididos por medição**: sobre-buscar e filtrar depois, ou usar metadados do `vec0` (ADR 0009).
- Cada estágio é isolável, para a ablação.

## 9. API (spec 02) **[implementada; benchmark no host-alvo pendente]**

Rotas: `GET /search`, `/atos/{id}`, `/municipios`, `/alertas/temas`, `/eval/summary` e `/health`.

- **Estado zero:** a API não grava nada em disco nem guarda sessão. Escala a zero e reinicia sem perder nada, o que é obrigatório num host gratuito de disco efêmero.
- **Um worker `uvicorn`**: os modelos ocupam memória, então a concorrência vem de `async` e de threadpool para a CPU.
- **Modelos carregados uma vez** no lifespan, numa thread, e compartilhados; cada thread do threadpool abre a própria conexão somente leitura com o índice, porque o `sqlite3` não compartilha conexão entre threads.
- **`/health` responde 503** enquanto o índice e os modelos carregam. O front usa isso para acordar o servidor (cold start).
- Validação rígida (`q` de 2 a 300 caracteres, `limite` de 1 a 20, no máximo 20 municípios), rate limit por IP (30/min), CORS restrito, `Cache-Control` por rota e IP registrado só como hash com sal diário.
- Orçamentos: RSS até 450 MB e p95 de `/search` até 800 ms, sem rerank (metas).

**O que existe hoje:** as seis rotas respondem sobre o índice local (`make api`), com cache de embeddings, rate limit, CORS, `Cache-Control`, log JSON e erros no formato `ErroAPI`. `/alertas/temas` devolve lista vazia até a spec 08 criar `config/alertas.yml`, e `/eval/summary` responde 404 até a spec 07 publicar o resumo. Com o índice de teste (40 atos) e o e5-small, o processo ocupa 255 MB e `/search` tem p95 de 40 ms (`docs/medidas.md`).

## 10. Front (spec 01) **[esqueleto implementado; telas na spec 01]**

- **React 19.3, Vite, TypeScript estrito, TanStack Query, react-router.** CSS Modules com tokens em variáveis CSS e nenhuma biblioteca de componentes pesada (bundle inicial até 200 kB gzip).
- **Cliente gerado** (`openapi-fetch` + `schema.d.ts`). Nenhum tipo de resposta escrito à mão.
- **Busca como função da URL.** Uma URL reproduz a busca e serve de link compartilhável. Só o `BuscaProvider` sabe que o estado mora na URL.
- **Cold start como parte do design.** O front chama `/health` ao carregar e mostra "servidor acordando" se a resposta passar de 3 s, com backoff por até 90 s.
- **Componentes compostos** (`Resultado.Raiz`, `.Snippet`, `.Scores`…) em vez de props booleanas, e variantes explícitas para cada tipo de campo extraído.
- **Divisão por rota**, pré-carregamento por intenção (hover/foco), `staleTime` alinhado ao `Cache-Control` da API e `<ViewTransition>` nativo, respeitando `prefers-reduced-motion`.
- Acessibilidade: operável só por teclado, contraste AA e axe nos testes. As cores dos retrievers (laranja BM25, azul vetorial) diferem também na forma (quadrado e círculo).

**O que existe hoje** (`frontend/`): Vite + React 19.3.1, TypeScript 5.9 estrito, ESLint com regras `strictTypeChecked` e `no-explicit-any` como erro, Vitest + Testing Library, MSW 3 servindo `contract/exemplos/`, tokens de cor dos dois temas e uma tela provisória que mostra o `/health`.

Decisões técnicas do esqueleto:

- **TypeScript 5.9 em vez do 7**: o typescript-eslint e o openapi-typescript ainda não aceitam o 7.
- **Os exemplos JSON são tipados por uma função de asserção**, não por `satisfies`: o TypeScript infere `string` para literais de JSON e rejeitaria os enums. A forma real é garantida pelo teste Pydantic do `core`.
- **O cliente resolve o `fetch` a cada chamada**: o openapi-fetch guardaria a referência antes de o MSW instalar a interceptação.
- **MSW só entra em desenvolvimento**, com `VITE_API_MOCK=true`, por import dinâmico; ele não vai para o bundle de produção.

## 11. Avaliação (spec 07) **[spec 07]**

- **Avaliação no nível do ato**: o usuário quer o ato, não o trecho. Resultados repetidos do mesmo ato contam uma vez, o que torna as estratégias de chunking comparáveis.
- **Golden set versionado** (`data/eval/golden/vN.jsonl`), com tipo de pergunta (`lexical`, `semantica`, `por_campo`) e origem (`manual` ou `sintetica`).
- **Cuidado com perguntas sintéticas**: perguntas geradas por LLM copiam palavras do ato e inflam o BM25. As mitigações são paráfrase, filtro por sobreposição de trigramas, perguntas manuais e relatório separado por origem.
- **Split fixo dev/teste**: hiperparâmetros só no dev; os números oficiais vêm do teste.
- **Intervalo de confiança por bootstrap**: com 100 a 200 perguntas, diferenças pequenas são ruído.
- **Ablação**: troca uma peça por vez (modo de busca, chunking, embedding, rerank).
- **Mini avaliação no CI** (40 perguntas, índice mini, menos de 2 min) para travar regressões grosseiras.

## 12. Alertas (spec 08) **[spec 08]**

- **Temas curados em arquivo** (`config/alertas.yml`) e **um canal público do Telegram por tema**. Quem quer receber entra no canal, e o sistema não guarda nada sobre ninguém. Alertas por pessoa exigiriam banco externo e tratamento de dados pessoais (ADR 0007).
- **Limiar fora do RRF**: palavra-chave obrigatória e, opcionalmente, cosseno mínimo calibrado por tema (precisão de pelo menos 0,8 em 30 casamentos rotulados).
- **Registra o envio só depois da resposta 2xx** do Telegram. Se a pipeline cair, a próxima execução reenvia só o que faltou.
- **Mensagem-resumo** quando um tema tem mais de 10 casamentos numa execução (limite de taxa do Telegram).

## 13. CI, deploy e publicação (spec 09)

- **CI mínimo [implementado]** (`.github/workflows/ci.yml`): em PR e em push na `main`, roda `make setup`, `make lint` e `make test` com cache de uv e npm. A versão completa (build do front, Playwright, eval-mini, gitleaks, no máximo 10 min) é da spec 09.
- **Pipeline diária por cron** [spec 09]: restaura o warehouse do release `data-latest`, roda todos os estágios, avalia, alerta e publica em duas fases (para não expor artefato parcial), depois chama o deploy hook da API.
- **Índice e modelos embutidos na imagem** [spec 09]: baixar centenas de MB a cada partida, num host com disco efêmero e cold start, seria inviável. O build verifica o sha256.
- **Release do GitHub como armazenamento** (limite de 2 GB por arquivo), sem custo.
- **Imagem multi-stage, usuário não root, `HEALTHCHECK`**, até 800 MB (meta).
- **Front estático** em GitHub Pages ou Cloudflare Pages.

## 14. Ferramentas e qualidade **[implementado]**

| Ferramenta | Configuração | Motivo |
|---|---|---|
| uv | workspace, `uv.lock` versionado, Python 3.12 | Instalação reprodutível e rápida |
| ruff | lint + format, linha de 100, regras E/F/W/I/UP/B/SIM/RUF/N | Um só ferramental de estilo |
| mypy | `--strict` em `core`, `disallow_untyped_defs` no resto, plugin pydantic | O `core` é a biblioteca compartilhada e merece o nível mais alto |
| pytest | `--strict-markers`, `-m 'not integration'` por padrão, `importlib` | Testes sem rede por padrão; marcador explícito para os demais |
| Makefile | alvos do `CLAUDE.md`, receitas em POSIX sh | Mesmo comando local e no CI |
| `.gitattributes` | `eol=lf` em tudo | No Windows o git converteria para CRLF e a checagem do OpenAPI falharia num clone |

Escolhas pequenas tomadas na spec 00:

- **Markdown fora do `ruff format`**: o ruff formataria os blocos de código dentro das specs.
- **`httpx` (e não `httpx2`) para o TestClient**: o Starlette sugere `httpx2` num aviso, mas a legitimidade do pacote não foi verificada. O aviso é filtrado no pytest. Vale reavaliar quando o Starlette documentar a troca.
- **`make demo`, `eval`, `eval-mini` e `pipeline` falham com mensagem clara** até que as specs correspondentes existam, em vez de fingirem sucesso.
- **Nomes de variáveis acrescentados ao `.env.example`** que as specs pedem mas não nomeiam: `GEMINI_API_KEY`, `OLLAMA_HOST` e `VITE_API_MOCK`.
- **Nome `diarios-rag` mantido.** O `CLAUDE.md` o chama de provisório; renomear agora exigiria trocar os quatro pacotes (`diarios_core` e os demais) num único commit.

## 15. ADRs previstos

O template está em `docs/adr/0000-template.md` (contexto, decisão, alternativas, consequências, evidência).

| ADR | Assunto | Spec |
|---|---|---|
| 0001 | SQLite (FTS5 + sqlite-vec) como índice | 03 |
| 0002 | Chunking por ato, com tabela de resultados | 04 |
| 0003 | Modelo de embedding | 03 |
| 0004 | Reranker que cabe no orçamento de memória | 03 |
| 0005 | Host da API, com cold start medido e plano B | 09 |
| 0006 | Mascaramento de dados pessoais | 05 |
| 0007 | Alertas sem estado (canais públicos) | 08 |
| 0008 | Texto próprio contra o `txt` da fonte | 05 |
| 0009 | Estratégia de filtro no vetorial | 03 |

## 16. Decisões em aberto **[em aberto]**

1. Quais municípios entram (5 a 10, de portes diferentes), conferindo a cobertura na fonte de cada um (ADR 0010).
2. Qual LLM faz a extração na API gratuita e qual modelo local entra na comparação.
3. Provedor de hospedagem da API (critérios na spec 09: plano gratuito sem cartão se possível, pelo menos 512 MB, build por Dockerfile, deploy hook).
4. Qual reranker cabe no orçamento de memória.
5. Escopo da fonte portuguesa: tipos de ato e formato de acesso.
6. Licença dos dados e termos de uso de cada fonte.
7. Nome definitivo do projeto (hoje `diarios-rag`).

## 17. Ordem de construção

| Marco | Conteúdo | Critério |
|---|---|---|
| M1. Fatia vertical | 00, 05 mínima, 04 fallback, 03 mínima, 02, 01 | `make demo` responde no terminal e o front mostra resultados reais |
| M2. Linha de base | 07 parcial | `data/eval/resultados/latest.json` commitado, com `bm25` e `vetorial` |
| M3. Qualidade | 04, 06, 03 e 07 completas | Tabela de ablação no README com intervalos de confiança |
| M4. Produto | 08, 09, DRE opcional | Alertas, deploy, ADRs e README final |

Se o prazo apertar, corte nesta ordem: fonte portuguesa, comparação com modelo de embedding maior, rerank em produção.

O andamento de cada spec e de cada tarefa fica em [`docs/status.md`](status.md), gerado por `scripts/status_specs.py` a partir dos marcadores das tarefas (`[ ]`, `[>]`, `[~]`, `[?]`, `[x]`; a convenção está em `docs/specs/README.md`). Ele é atualizado sozinho a cada edição em `docs/specs/` feita pelo Claude Code, e `make lint` falha se estiver desatualizado.
