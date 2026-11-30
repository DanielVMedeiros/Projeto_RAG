# Status do projeto

Gerado por `scripts/status_specs.py` a partir das tarefas de `docs/specs/`. Não edite à mão: ele é refeito a cada mudança.

Legenda: ⬜ `[ ]` não iniciada · 🔄 `[>]` em andamento · 🟨 `[~]` parcial · 👀 `[?]` aguardando aprovação · ✅ `[x]` pronta

**Geral:** `██████████░░░░░░░░░░` 61/124 tarefas feitas, 37 aprovadas.

## Specs, na ordem de construção

| Spec | Parte | Status | Progresso | Detalhe |
|------|-------|--------|-----------|---------|
| [00](specs/00-repo-contrato.md) | Repositório, contrato e dados compartilhados | ✅ pronta | `██████████` | 10/10 feitas |
| [05](specs/05-ingestao.md) | Ingestão e extração de texto | 🟨 parcial | `██████░░░░` | 11/17 feitas, 1 parcial |
| [04](specs/04-segmentacao-chunking.md) | Segmentação em atos e chunking | 🟨 parcial | `███████░░░` | 6/9 feitas, 6 aguardando aprovação, 2 parciais |
| [03](specs/03-nucleo-busca.md) | Núcleo de busca e índice | 🟨 parcial | `████████░░` | 9/12 feitas, 9 aguardando aprovação, 3 parciais |
| [02](specs/02-api.md) | API | 🟨 parcial | `█████████░` | 10/11 feitas, 9 aguardando aprovação, 1 parcial |
| [01](specs/01-front.md) | Front | 🟨 parcial | `███████░░░` | 15/22 feitas, 6 parciais |
| [07](specs/07-avaliacao.md) | Avaliação | ⬜ não iniciada | `░░░░░░░░░░` | 0/11 feitas |
| [06](specs/06-extracao-estruturada.md) | Extração estruturada | 🟨 parcial | `░░░░░░░░░░` | 0/10 feitas, 1 parcial |
| [08](specs/08-alertas.md) | Alertas | ⬜ não iniciada | `░░░░░░░░░░` | 0/10 feitas |
| [09](specs/09-ci-deploy-docs.md) | CI, deploy e documentação | 🟨 parcial | `░░░░░░░░░░` | 0/12 feitas, 1 parcial |

## Marcos

- **M1. Fatia vertical:** 00 ✅ 05 🟨 04 🟨 03 🟨 02 🟨 01 🟨
- **M2. Linha de base:** 07 ⬜
- **M3. Qualidade:** 04 🟨 06 🟨 03 🟨 07 ⬜
- **M4. Produto:** 08 ⬜ 09 🟨

## Em aberto agora

### 👀 Aguardando aprovação (24)

- **04** Normalização de linha e remoção de cabeçalhos e rodapés repetidos
- **04** Carregador de `padroes.yml` e testes em tabela
- **04** Segmentador por cabeçalho com classificação de tipo (com gravação no warehouse e `pipeline segment`)
- **04** Fallback por parágrafo
- **04** Chunking por ato com divisão por seção e contagem de tokens (contador aproximado até a spec 03 escolher o modelo)
- **04** Estratégia `janela_fixa` e mapeamento para ato
- **03** `normalizar_para_busca` com stopwords e testes de simetria
- **03** Esquema do índice e `construir_indice` com relatório de tamanho
- **03** `Embedder` ONNX com prefixos, pooling e quantização
- **03** BM25 via FTS5 com sanitização
- **03** Vetorial via sqlite-vec com filtros (e medição das duas estratégias)
- **03** RRF, deduplicação por ato e determinismo
- **03** Snippet em Python
- **03** Hidratação e latência por estágio
- **03** CLI `diarios search` (e `pipeline index`)
- **02** App, lifespan e configuração por ambiente
- **02** Modelos de erro e handlers de exceção
- **02** `GET /search` com validação e tradução para `ConsultaBusca`
- **02** `GET /atos/{id}`, `/municipios`, `/alertas/temas`, `/eval/summary` (`/alertas/temas` vazio até a spec 08)
- **02** `/health` com estado de inicialização
- **02** CORS, rate limit e cabeçalhos de cache
- **02** Logs JSON com latência por estágio e IP em hash
- **02** Cache LRU de embeddings de consulta
- **02** Testes de contrato e de borda

### 🟨 Parcial (15)

- **05** Detecção de escaneado e OCR (pronto e com teste de integração; o OCR real ainda não rodou em nenhuma máquina com Tesseract)
- **04** Anotar a amostra e escrever `make eval-segmentacao` (`make eval-segmentacao` e o exportador de rascunhos prontos e testados; falta anotar à mão as 30 edições)
- **04** Fixtures de regressão (os casos reais que causaram erro, como citação repetida em Corumbá e frase "Decreto nº..." em Jaru, têm teste com as linhas reais; faltam os arquivos de edição em `tests/fixtures/edicoes/`, que vêm da anotação)
- **03** Rerank ONNX opcional (código pronto e testado com reranker falso; falta escolher e baixar o cross-encoder, ADR 0004)
- **03** Índice mini em `tests/fixtures/mini_index.sqlite` e suíte de consultas (suíte pronta sobre índice gerado no teste; o arquivo com o modelo real fica para a spec 07)
- **03** ADR 0001 (SQLite), 0003 (embedding), 0004 (rerank), 0009 (filtro vetorial) (0003 e 0009 escritos; faltam 0001 e 0004)
- **02** Script de benchmark e registro de p95 e RSS (script pronto e medido localmente com o índice de teste; falta medir no host-alvo com o índice completo)
- **01** Barra de busca, filtros e debounce com cancelamento (pronto; o cancelamento vem do `signal` do TanStack Query passado ao `openapi-fetch`, mas falta o teste que o prove)
- **01** Hook `useBackendWake` e o estado "servidor acordando" (pronto e testado o `GET /health` ao carregar; falta teste do aviso aos 3 s e do erro aos 90 s)
- **01** Acessibilidade e testes com axe (rótulos, link para pular ao conteúdo, foco nos resultados após buscar e marcadores com texto prontos; falta o axe)
- **01** Rotas sob demanda e pré-carregamento por intenção (prontos, e o build mostra as rotas fora do bundle inicial; falta teste do pré-carregamento, R01.18)
- **01** `staleTime` por endpoint e `keepPreviousData` na busca (prontos; falta teste do R01.19)
- **01** View transitions lista para ato, com variante sem movimento (prontas; falta teste do R01.22)
- **06** Schemas e validadores com testes (spec 00: schemas em `backend/core/diarios_core/schemas/atos.py`; faltam os validadores do R06.2)
- **09** `ci.yml` completo com cache e regra de regressão (spec 00: `ci.yml` mínimo com lint, test e cache de uv e npm)

## Tarefas por spec

<details>
<summary>✅ <b>00. Repositório, contrato e dados compartilhados</b>: 10/10 feitas</summary>

- ✅ Criar o repositório, a estrutura de pastas e o `pyproject.toml` raiz do workspace
- ✅ Configurar ruff, mypy (estrito no `core`), pytest e o marcador `integration`
- ✅ Escrever `core.contrato` e os exemplos em `contract/exemplos/`
- ✅ Escrever `core.warehouse` (criação, migrações, helpers de conexão)
- ✅ Criar o Makefile com os alvos do `CLAUDE.md`
- ✅ Gerar `contract/openapi.json` e o schema TypeScript, com checagem de diff
- ✅ Criar o esqueleto do `frontend/` (Vite, TypeScript estrito, ESLint, Vitest)
- ✅ Escrever `.env.example`
- ✅ Criar `ci.yml` mínimo (lint e test)
- ✅ Criar `docs/adr/0000-template.md` (contexto, decisão, alternativas, consequências, evidência)

</details>

<details>
<summary>🟨 <b>05. Ingestão e extração de texto</b>: 11/17 feitas, 1 parcial</summary>

- ✅ Protocol `FonteDiarios` e seleção do adaptador por município
- ✅ `config/municipios.yml` e carregador (Rio de Janeiro, São José dos Campos, Petrópolis, Corumbá e Jaru configurados e conferidos com ingestão real)
- ✅ Download com hash e idempotência
- ✅ Extração nativa com ordenação por colunas
- 🟨 Detecção de escaneado e OCR (pronto e com teste de integração; o OCR real ainda não rodou em nenhuma máquina com Tesseract)
- ✅ Vocabulário e métrica de qualidade
- ✅ Mascaramento de CPF e testes
- ✅ Gravação em `edicoes` e `paginas`
- ✅ CLI `pipeline ingest` com logs JSON
- ✅ Cliente HTTP comum e adaptador `Dionet` (Rio de Janeiro, São José dos Campos, Corumbá e Jaru), com ADR 0010
- ⬜ Adaptador do diário de São Paulo (falta decidir como ingerir o D.O. em HTML do SEI ePubli, sem PDF por edição)
- ✅ Adaptador do diário de Petrópolis
- ⬜ (Opcional) Serra (ES) na DIONET do portal do estado, com suporte a `?subtheme=`
- ⬜ Decidir como as contratações do PNCP entram no warehouse e escrever o adaptador (R05.16)
- ⬜ Comparação com o `txt` da fonte e ADR 0008 (falta decidir a linha de base para fontes sem `txt`; incluir o caso do suplemento do Rio de 1.050 páginas de placas e autos de infração, com texto nativo correto e `qualidade_texto` 0,56)
- ✅ ADR 0006 (mascaramento de dados pessoais; é decisão técnica, não parecer jurídico)
- ⬜ (Opcional) adaptador do Diário da República

</details>

<details>
<summary>🟨 <b>04. Segmentação em atos e chunking</b>: 6/9 feitas, 6 aguardando aprovação, 2 parciais</summary>

- 👀 Normalização de linha e remoção de cabeçalhos e rodapés repetidos
- 👀 Carregador de `padroes.yml` e testes em tabela
- 👀 Segmentador por cabeçalho com classificação de tipo (com gravação no warehouse e `pipeline segment`)
- 👀 Fallback por parágrafo
- 👀 Chunking por ato com divisão por seção e contagem de tokens (contador aproximado até a spec 03 escolher o modelo)
- 👀 Estratégia `janela_fixa` e mapeamento para ato
- 🟨 Anotar a amostra e escrever `make eval-segmentacao` (`make eval-segmentacao` e o exportador de rascunhos prontos e testados; falta anotar à mão as 30 edições)
- 🟨 Fixtures de regressão (os casos reais que causaram erro, como citação repetida em Corumbá e frase "Decreto nº..." em Jaru, têm teste com as linhas reais; faltam os arquivos de edição em `tests/fixtures/edicoes/`, que vêm da anotação)
- ⬜ ADR 0002 (chunking por ato) com a tabela de resultados

</details>

<details>
<summary>🟨 <b>03. Núcleo de busca e índice</b>: 9/12 feitas, 9 aguardando aprovação, 3 parciais</summary>

- 👀 `normalizar_para_busca` com stopwords e testes de simetria
- 👀 Esquema do índice e `construir_indice` com relatório de tamanho
- 👀 `Embedder` ONNX com prefixos, pooling e quantização
- 👀 BM25 via FTS5 com sanitização
- 👀 Vetorial via sqlite-vec com filtros (e medição das duas estratégias)
- 👀 RRF, deduplicação por ato e determinismo
- 👀 Snippet em Python
- 🟨 Rerank ONNX opcional (código pronto e testado com reranker falso; falta escolher e baixar o cross-encoder, ADR 0004)
- 👀 Hidratação e latência por estágio
- 👀 CLI `diarios search` (e `pipeline index`)
- 🟨 Índice mini em `tests/fixtures/mini_index.sqlite` e suíte de consultas (suíte pronta sobre índice gerado no teste; o arquivo com o modelo real fica para a spec 07)
- 🟨 ADR 0001 (SQLite), 0003 (embedding), 0004 (rerank), 0009 (filtro vetorial) (0003 e 0009 escritos; faltam 0001 e 0004)

</details>

<details>
<summary>🟨 <b>02. API</b>: 10/11 feitas, 9 aguardando aprovação, 1 parcial</summary>

- 👀 App, lifespan e configuração por ambiente
- 👀 Modelos de erro e handlers de exceção
- 👀 `GET /search` com validação e tradução para `ConsultaBusca`
- 👀 `GET /atos/{id}`, `/municipios`, `/alertas/temas`, `/eval/summary` (`/alertas/temas` vazio até a spec 08)
- 👀 `/health` com estado de inicialização
- 👀 CORS, rate limit e cabeçalhos de cache
- 👀 Logs JSON com latência por estágio e IP em hash
- 👀 Cache LRU de embeddings de consulta
- ✅ Exportar OpenAPI determinístico (spec 00, R00.4)
- 🟨 Script de benchmark e registro de p95 e RSS (script pronto e medido localmente com o índice de teste; falta medir no host-alvo com o índice completo)
- 👀 Testes de contrato e de borda

</details>

<details>
<summary>🟨 <b>01. Front</b>: 15/22 feitas, 6 parciais</summary>

- ✅ Esqueleto, rotas e cliente gerado do OpenAPI
- ✅ Mocks MSW alimentados por `contract/exemplos/` (spec 00)
- ✅ Estado da busca na URL (`lerEstado` e `escreverEstado` em `busca/estadoUrl.ts`, usados pelo `UrlBuscaProvider`) com testes
- 🟨 Barra de busca, filtros e debounce com cancelamento (pronto; o cancelamento vem do `signal` do TanStack Query passado ao `openapi-fetch`, mas falta o teste que o prove)
- ✅ Componente de resultado com snippet, chips e campos extraídos
- 🟨 Hook `useBackendWake` e o estado "servidor acordando" (pronto e testado o `GET /health` ao carregar; falta teste do aviso aos 3 s e do erro aos 90 s)
- ✅ Tela de ato
- ✅ Modo avançado com debug e posições por retriever
- ✅ Tela de alertas
- ✅ Tela de avaliação (tabela e gráfico)
- ✅ Estados vazio e de erro
- 🟨 Acessibilidade e testes com axe (rótulos, link para pular ao conteúdo, foco nos resultados após buscar e marcadores com texto prontos; falta o axe)
- ✅ Tema claro e escuro
- ✅ Smoke test no Playwright
- ✅ Medir o bundle e registrar o número (107 kB gzip, em `docs/medidas.md`)
- ✅ Tokens em `tokens.css` (claro e escuro) e regra de lint contra cor literal (teste `estilos/cores.test.ts`)
- ✅ `BuscaProvider` com interface `{ estado, acoes, meta }` e provider em memória para testes
- ✅ `Resultado` composto e `CamposLicitacao` / `CamposContrato` com `switch` exaustivo
- 🟨 Rotas sob demanda e pré-carregamento por intenção (prontos, e o build mostra as rotas fora do bundle inicial; falta teste do pré-carregamento, R01.18)
- 🟨 `staleTime` por endpoint e `keepPreviousData` na busca (prontos; falta teste do R01.19)
- 🟨 View transitions lista para ato, com variante sem movimento (prontas; falta teste do R01.22)
- ⬜ Medir LCP e CLS com Lighthouse e registrar em `docs/medidas.md`

</details>

<details>
<summary>⬜ <b>07. Avaliação</b>: 0/11 feitas</summary>

- ⬜ Formato do golden set e validador
- ⬜ Escrever à mão as 30 perguntas iniciais
- ⬜ Gerador sintético com filtro de trigramas
- ⬜ Revisão do split de teste e registro da taxa de rejeição
- ⬜ Métricas no nível do ato e bootstrap
- ⬜ Runner de configurações nomeadas (ablação)
- ⬜ Relatórios por `tipo_pergunta` e por `origem`
- ⬜ Saída `latest.json` e `relatorio.md`
- ⬜ Índice mini, `eval-mini` e regra de regressão no CI
- ⬜ Ajuste de hiperparâmetros no dev
- ⬜ Script e documento de análise de erros

</details>

<details>
<summary>🟨 <b>06. Extração estruturada</b>: 0/10 feitas, 1 parcial</summary>

- 🟨 Schemas e validadores com testes (spec 00: schemas em `backend/core/diarios_core/schemas/atos.py`; faltam os validadores do R06.2)
- ⬜ Protocol `ExtratorLLM` e `ExtratorFake`
- ⬜ Extrator Gemini com saída estruturada e limite de taxa
- ⬜ Extrator Ollama com saída estruturada
- ⬜ Prompt v1 e exemplos
- ⬜ Retry com mensagem de erro de validação
- ⬜ Cache e teto de chamadas por execução
- ⬜ CLI `pipeline extract`
- ⬜ Anotar o gabarito de extração
- ⬜ Script de avaliação por campo e comparação entre provedores

</details>

<details>
<summary>⬜ <b>08. Alertas</b>: 0/10 feitas</summary>

- ⬜ Schema e carregador de `config/alertas.yml`
- ⬜ Casamento por palavra-chave e cosseno sobre atos novos
- ⬜ Rotular casamentos e calibrar `cos_min` por tema
- ⬜ Cliente do Telegram com escape e tratamento de 429
- ⬜ Formatação da mensagem e do resumo
- ⬜ Idempotência via `alertas_envios`
- ⬜ `--dry-run` e `--baseline`
- ⬜ Gravar `alertas_recentes` no índice
- ⬜ Criar os canais e registrar `canal_url` nos temas
- ⬜ ADR 0007 (alertas sem estado)

</details>

<details>
<summary>🟨 <b>09. CI, deploy e documentação</b>: 0/12 feitas, 1 parcial</summary>

- 🟨 `ci.yml` completo com cache e regra de regressão (spec 00: `ci.yml` mínimo com lint, test e cache de uv e npm)
- ⬜ Varredura de segredos (gitleaks)
- ⬜ Dockerfile da API e teste local de build com hashes
- ⬜ `pipeline.yml` com restauração, etapas, publicação em duas fases e deploy hook
- ⬜ `deploy-web.yml`
- ⬜ Escolher o host da API, medir cold start e escrever o ADR 0005
- ⬜ `docs/custos.md` e `docs/medidas.md`
- ⬜ Diagrama de arquitetura em Mermaid
- ⬜ Gerar a tabela de ablação do README a partir de `latest.json`
- ⬜ Escrever os ADRs 0001 a 0009 com a evidência
- ⬜ README final, licença e seção de dados
- ⬜ Gravar o GIF ou vídeo da demo

</details>
