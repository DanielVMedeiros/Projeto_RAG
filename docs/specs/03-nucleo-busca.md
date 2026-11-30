# 03. Núcleo de busca e índice

Status: 🟨 parcial (9/12 feitas, 9 aguardando aprovação, 3 parciais)
Depende de: 00, 04
Bloqueia: 02, 07, 08

## Objetivo

Biblioteca Python pura que constrói o índice a partir do warehouse e responde consultas com busca híbrida: BM25, vetorial, fusão por RRF, deduplicação por ato e rerank opcional. Cada estágio deve ser isolável para a avaliação (ablação).

## Escopo

Dentro: normalização de texto, construção do `index.sqlite`, embeddings, BM25, vetorial, fusão, rerank, snippet, CLI de desenvolvimento.
Fora: HTTP (spec 02), segmentação (spec 04), métricas (spec 07).

## Esquema do índice

O índice é reconstruído inteiro a cada geração. Nunca sofre update nem delete, o que simplifica o FTS5.

```sql
CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);

CREATE TABLE edicoes (
  id TEXT PRIMARY KEY, municipio_id TEXT NOT NULL, municipio_nome TEXT NOT NULL, uf TEXT,
  data TEXT NOT NULL, numero_edicao TEXT, extra INTEGER NOT NULL, url_pdf TEXT NOT NULL,
  qualidade_texto REAL, metodo_extracao TEXT
);

CREATE TABLE atos (
  id TEXT PRIMARY KEY, edicao_id TEXT NOT NULL REFERENCES edicoes(id),
  tipo TEXT NOT NULL, titulo TEXT, texto TEXT NOT NULL,
  pagina_inicio INTEGER NOT NULL, pagina_fim INTEGER NOT NULL, campos_json TEXT
);

CREATE TABLE chunks (          -- o texto do chunk é substr(atos.texto, inicio + 1, fim - inicio)
  id INTEGER PRIMARY KEY, ato_id TEXT NOT NULL REFERENCES atos(id),
  ordem INTEGER NOT NULL, inicio INTEGER NOT NULL, fim INTEGER NOT NULL
);

CREATE VIRTUAL TABLE chunks_fts USING fts5(
  texto_stem, content='', tokenize='unicode61 remove_diacritics 2'
);                               -- rowid = chunks.id

CREATE VIRTUAL TABLE chunks_vec USING vec0(embedding float[384]);   -- rowid = chunks.id

CREATE TABLE alertas_recentes (tema_slug TEXT, ato_id TEXT, casou_em TEXT);
```

Confira na versão fixada de sqlite-vec se `distance_metric=cosine` e colunas de metadados em `vec0` estão disponíveis. Com vetores normalizados, a ordenação por distância L2 equivale à de cosseno.

## Decisões de design

- **Texto do chunk por deslocamento.** O chunk guarda `inicio` e `fim` no texto do ato em vez de duplicar o conteúdo. Mantém o índice dentro do orçamento de tamanho.
- **FTS5 sem conteúdo.** Guarda só os radicais (stems). `bm25()` funciona, mas `snippet()` e `highlight()` não, e de todo modo mostrariam texto radicalizado. O snippet é gerado em Python a partir do texto original.
- **Stemming antes do FTS5.** O FTS5 não tem stemmer de português. A função `normalizar_para_busca` aplica Snowball em português e é a mesma na indexação e na consulta. Se divergirem, o BM25 degrada em silêncio, por isso há teste de simetria.
- **E5 com prefixos.** Para a família multilingual-e5, documentos levam `passage: ` e consultas `query: `. Esquecer o prefixo piora a qualidade sem gerar erro.
- **Contexto no embedding.** O texto embutido de cada chunk é `"{tipo} | {municipio} | {data} | {titulo}\n{texto}"`. O contexto não entra no texto exibido.
- **Filtros no vetorial por medição.** Duas estratégias: sobre-buscar (por exemplo 5 vezes N) e filtrar depois, ou usar colunas de metadados do `vec0`. A escolha vai para o ADR 0009 com números.
- **Onde cada peça mora.** No core: `normalizar_para_busca` (`diarios_core/texto/`), o esquema, o `Embedder`, o buscador, o snippet e o rerank (`diarios_core/busca/`), que a API usa. Na pipeline: `construir_indice` (`diarios_pipeline/indice/`), que precisa do chunking da spec 04, e os comandos `pipeline index` e `diarios search`. O contexto do chunk (R04.8) mora no core, porque o rerank também o usa.
- **sqlite-vec 0.1.9** (conferido em 2026-11-27): tem `distance_metric=cosine` e colunas de metadados com `=`, `IN`, `OR` e intervalo, então os filtros cabem no `vec0` (estratégia `metadados`, padrão). O `vec0` não aceita outro `ORDER BY` além da própria distância, por isso o buscador pede os vizinhos numa consulta e o ato de cada chunk em outra. A estratégia `sobrebusca` também está implementada; as duas devolvem o mesmo resultado nos testes, e a medição de latência fica para o ADR 0009, com o modelo real e um índice de tamanho real.
- **Radical estável e acento restaurado (R03.1).** Para a função ser idempotente, o Snowball é aplicado até o radical parar de mudar, o que encurta alguns termos ("aquisição" vira "aqu"); como a mesma função roda dos dois lados, a busca continua simétrica. O Snowball só reconhece "-ção" e "-são" com acento: em palavra sem acento nenhum ("licitacao", comum na consulta e no OCR), o sufixo ganha o acento antes do radical, e "licitacao", "licitação" e "licitacoes" chegam todos a `licit`. Radical que coincide com stopword ("seria" vira "ser") sai.
- **Modelo e tokenização (ADR 0003).** O modelo é o `multilingual-e5-small` em ONNX int8 (118 MB, 384 dimensões), em `data/modelos/e5-small/`. O vocabulário vem do `sentencepiece.bpe.model` pela biblioteca `sentencepiece`, e não do `tokenizer.json`: os ids são os mesmos (há teste de integração), mas a biblioteca `tokenizers` gastava cerca de 250 MB de RAM só com o vocabulário. Com isso e a arena do ONNX Runtime desligada, o processo com o modelo carregado caiu de 446 MB para 233 MB.
- **Filtro do vetorial (ADR 0009).** Medido num índice sintético de 80 mil chunks: a estratégia `metadados` é mais rápida em todos os cenários e devolve todos os vizinhos; a `sobrebusca` com fator 5 devolve 11% deles quando o município tem 2% dos chunks. Fica `metadados` como padrão (`make eval-filtro-vetorial`).
- **`EmbedderHash` para testes.** Os testes unitários não carregam modelo. O `EmbedderHash` espalha os tokens normalizados em 384 dimensões por hash: é determinístico, não é semântico (o vetorial com ele se comporta como um BM25 sem pesos) e serve também para rodar a fatia vertical antes do download do modelo. O nome do modelo vai para o `meta` do índice, e o buscador recusa um índice gerado com outro modelo (`ModeloIncompativelError`).
- **Janela fixa no índice (R04.9).** O construtor aceita `estrategia="janela_fixa"` para a ablação: o FTS e o embedding usam a janela inteira, e os deslocamentos do chunk guardam só a parte dentro do ato de maior sobreposição.
- **Índice mini gerado no teste.** A suíte de consultas conhecidas roda sobre um índice construído no próprio teste a partir de um warehouse sintético, com o `EmbedderHash`. O arquivo `tests/fixtures/mini_index.sqlite` com o modelo real fica para a spec 07 (`eval-mini`).

## Requisitos

- R03.1 `normalizar_para_busca(texto)` deve aplicar NFKC, minúsculas, remoção de pontuação, remoção de stopwords (lista própria em `backend/core/diarios_core/texto/stopwords_pt.txt`) e stemming Snowball em português. Deve ser idempotente e usada igualmente na indexação e na consulta.
- R03.2 `construir_indice(warehouse, destino, config)` deve gerar `index.sqlite` de forma determinística: mesmo warehouse, mesma configuração e mesmos modelos produzem o mesmo conteúdo lógico. `meta` deve registrar versão do esquema, hash do warehouse, versões dos modelos, data de geração e contagens.
- R03.3 O índice deve conter apenas atos cujo `tipo` esteja em `tipos_indexados` (padrão: `licitacao` e `contrato`) e cuja edição tenha `qualidade_texto` acima do limiar configurado.
- R03.4 `Embedder` deve expor `embed_query` e `embed_passages(lote)`, aplicar prefixos `query: ` e `passage: `, usar média ponderada pela máscara e normalização L2, truncar em 512 tokens e rodar via ONNX Runtime com modelo quantizado int8.
- R03.5 A consulta BM25 deve ser montada com tokens normalizados entre aspas duplas, combinados por OR. Se a consulta não tiver tokens após a normalização, então o sistema deve levantar `ConsultaInvalidaError`.
- R03.6 A busca vetorial deve retornar os `n_candidatos` mais próximos (padrão 50), respeitando os filtros.
- R03.7 Os filtros de município, tipo e período devem ser respeitados em todos os modos. Deve haver teste de propriedade: nenhum resultado viola o filtro.
- R03.8 A fusão deve usar RRF com `k=60` (configurável): `score = soma(1 / (k + posicao))` sobre as duas listas. Empates devem ser desfeitos por menor `chunk_id`.
- R03.9 Após a fusão, o sistema deve deduplicar por ato mantendo o chunk de melhor posição.
- R03.10 Quando o rerank estiver ligado, o sistema deve reordenar os `n_rerank` primeiros (padrão 20) com um cross-encoder ONNX, usando o texto do chunk com o contexto, e preencher `scores.rerank`.
- R03.11 O snippet deve ser gerado em Python: janela de cerca de 240 caracteres no texto original do chunk, centrada na região de maior densidade de tokens da consulta (comparados após normalização), devolvida como `TrechoSnippet[]` com destaques.
- R03.12 A hidratação do resultado deve incluir município, campos extraídos (se houver) e `url_pdf` terminando em `#page=N`, com N igual à página inicial do ato.
- R03.13 Os modos `bm25` e `vetorial` devem estar disponíveis isoladamente, para alimentar a ablação.
- R03.14 A mesma consulta sobre o mesmo índice deve devolver a mesma ordem.
- R03.15 Deve existir o comando `diarios search "consulta" [--modo] [--rerank] [--municipio] [--tipo] [--debug]` para uso em desenvolvimento. O índice é gerado por `pipeline index [--warehouse] [--destino] [--estrategia por_ato|janela_fixa]`.
- R03.16 O construtor deve gerar um relatório de tamanho por tabela, e o arquivo final deve ter no máximo 150 MB (meta).
- R03.17 O buscador deve medir a latência por estágio (normalização, embedding, bm25, vetorial, fusão, rerank, hidratação) e devolvê-la quando `debug` for pedido.

## Critérios de aceitação

- Suíte de consultas conhecidas sobre o índice mini devolve os atos esperados no top 5.
- Teste de simetria da normalização e teste de propriedade dos filtros passam.
- A ablação básica (`bm25`, `vetorial`, `hibrido`) roda pela spec 07 sem alterar o buscador.
- Relatório de tamanho do índice gerado e dentro da meta, ou ADR explicando o desvio.
- O modelo e o índice carregam e respondem em uma máquina com 512 MB de RAM (verificação manual, resultado em `docs/medidas.md`).

## Testes

Unitários: normalização, RRF (casos de empate), geração de snippet, montagem da consulta FTS5 com aspas e operadores no texto do usuário. Propriedade: filtros e determinismo. Integração (`@pytest.mark.integration`): embeddings reais conferindo que `query: ` e `passage: ` estão sendo aplicados (similaridade de um par conhecido).

## Tarefas

- [?] `normalizar_para_busca` com stopwords e testes de simetria
- [?] Esquema do índice e `construir_indice` com relatório de tamanho
- [?] `Embedder` ONNX com prefixos, pooling e quantização
- [?] BM25 via FTS5 com sanitização
- [?] Vetorial via sqlite-vec com filtros (e medição das duas estratégias)
- [?] RRF, deduplicação por ato e determinismo
- [?] Snippet em Python
- [~] Rerank ONNX opcional (código pronto e testado com reranker falso; falta escolher e baixar o cross-encoder, ADR 0004)
- [?] Hidratação e latência por estágio
- [?] CLI `diarios search` (e `pipeline index`)
- [~] Índice mini em `tests/fixtures/mini_index.sqlite` e suíte de consultas (suíte pronta sobre índice gerado no teste; o arquivo com o modelo real fica para a spec 07)
- [~] ADR 0001 (SQLite), 0003 (embedding), 0004 (rerank), 0009 (filtro vetorial) (0003 e 0009 escritos; faltam 0001 e 0004)
