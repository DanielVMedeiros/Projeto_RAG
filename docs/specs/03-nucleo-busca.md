# 03. Núcleo de busca e índice

Status: ⬜ não iniciada (0/12 feitas)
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

## Requisitos

- R03.1 `normalizar_para_busca(texto)` deve aplicar NFKC, minúsculas, remoção de pontuação, remoção de stopwords (lista própria em `backend/core/texto/stopwords_pt.txt`) e stemming Snowball em português. Deve ser idempotente e usada igualmente na indexação e na consulta.
- R03.2 `construir_indice(warehouse, destino, config)` deve gerar `index.sqlite` de forma determinística: mesmo warehouse, mesma configuração e mesmos modelos produzem o mesmo conteúdo lógico. `meta` deve registrar versão do esquema, hash do warehouse, versões dos modelos, data de geração e contagens.
- R03.3 O índice deve conter apenas atos cujo `tipo` esteja em `tipos_indexados` (padrão: `licitacao` e `contrato`) e cuja edição tenha `qualidade_texto` acima do limiar configurado.
- R03.4 `Embedder` deve expor `embed_query` e `embed_passages(lote)`, aplicar prefixos `query: ` e `passage: `, usar média ponderada pela máscara e normalização L2, truncar em 512 tokens e rodar via ONNX Runtime com modelo quantizado int8.
- R03.5 A consulta BM25 deve ser montada com tokens normalizados entre aspas duplas, combinados por OR. Se a consulta não tiver tokens após a normalização, então o sistema deve levantar `ConsultaInvalida`.
- R03.6 A busca vetorial deve retornar os `n_candidatos` mais próximos (padrão 50), respeitando os filtros.
- R03.7 Os filtros de município, tipo e período devem ser respeitados em todos os modos. Deve haver teste de propriedade: nenhum resultado viola o filtro.
- R03.8 A fusão deve usar RRF com `k=60` (configurável): `score = soma(1 / (k + posicao))` sobre as duas listas. Empates devem ser desfeitos por menor `chunk_id`.
- R03.9 Após a fusão, o sistema deve deduplicar por ato mantendo o chunk de melhor posição.
- R03.10 Quando o rerank estiver ligado, o sistema deve reordenar os `n_rerank` primeiros (padrão 20) com um cross-encoder ONNX, usando o texto do chunk com o contexto, e preencher `scores.rerank`.
- R03.11 O snippet deve ser gerado em Python: janela de cerca de 240 caracteres no texto original do chunk, centrada na região de maior densidade de tokens da consulta (comparados após normalização), devolvida como `TrechoSnippet[]` com destaques.
- R03.12 A hidratação do resultado deve incluir município, campos extraídos (se houver) e `url_pdf` terminando em `#page=N`, com N igual à página inicial do ato.
- R03.13 Os modos `bm25` e `vetorial` devem estar disponíveis isoladamente, para alimentar a ablação.
- R03.14 A mesma consulta sobre o mesmo índice deve devolver a mesma ordem.
- R03.15 Deve existir o comando `diarios search "consulta" [--modo] [--rerank] [--municipio] [--tipo] [--debug]` para uso em desenvolvimento.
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

- [ ] `normalizar_para_busca` com stopwords e testes de simetria
- [ ] Esquema do índice e `construir_indice` com relatório de tamanho
- [ ] `Embedder` ONNX com prefixos, pooling e quantização
- [ ] BM25 via FTS5 com sanitização
- [ ] Vetorial via sqlite-vec com filtros (e medição das duas estratégias)
- [ ] RRF, deduplicação por ato e determinismo
- [ ] Snippet em Python
- [ ] Rerank ONNX opcional
- [ ] Hidratação e latência por estágio
- [ ] CLI `diarios search`
- [ ] Índice mini em `tests/fixtures/mini_index.sqlite` e suíte de consultas
- [ ] ADR 0001 (SQLite), 0003 (embedding), 0004 (rerank), 0009 (filtro vetorial)
