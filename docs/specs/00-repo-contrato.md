# 00. Repositório, contrato e dados compartilhados

Status: 👀 aguardando aprovação (10/10 feitas, 10 aguardando aprovação)
Depende de: nada
Bloqueia: todas as outras

## Objetivo

Montar a estrutura do monorepo, as ferramentas de qualidade e o contrato que as demais partes usam: modelos Pydantic, OpenAPI e esquema do warehouse. Ao final, front e backend podem ser desenvolvidos em paralelo contra a mesma definição.

## Escopo

Dentro: layout do repositório, uv workspace, Makefile, CI mínimo, `core.contrato`, geração de OpenAPI e de tipos TypeScript, DDL do warehouse, exemplos de contrato, `.env.example`.

Fora: lógica de busca, ingestão ou interface.

## Estrutura Python

uv workspace com quatro pacotes em `backend/`: `core`, `api`, `pipeline` e `eval`. Os três últimos dependem de `core`. O `core` não importa FastAPI, PyMuPDF, ocrmypdf nem bibliotecas de LLM. O motivo é prático: a imagem Docker da API precisa ser pequena, e ela só leva `core` e `api`.

A raiz é agrupada por papel: código Python (servidor, pipeline e avaliação) em `backend/`, React em `frontend/`, documentação (specs, ADRs, arquitetura, status) em `docs/`, e `contract/` com o `openapi.json` e os exemplos, que são lidos pelos dois lados. Os dados versionados da avaliação ficam em `data/eval/`, e o resto de `data/` é local.

## Contrato (`backend/core/diarios_core/contrato.py`)

Fonte única dos tipos trocados entre API e front. Todos os modelos herdam de `Base`, com `extra="forbid"`.

```python
from datetime import date, datetime
from enum import StrEnum
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class Base(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

class TipoAto(StrEnum):
    LICITACAO = "licitacao"
    CONTRATO = "contrato"
    PORTARIA = "portaria"
    DECRETO = "decreto"
    OUTRO = "outro"

class ModoBusca(StrEnum):
    HIBRIDO = "hibrido"
    BM25 = "bm25"
    VETORIAL = "vetorial"

class Municipio(Base):
    id: str                       # IBGE com 7 dígitos, ou "PT" para a fonte portuguesa
    nome: str
    uf: str | None = None

class TrechoSnippet(Base):
    texto: str
    destaque: bool                # o front renderiza como elemento, nunca como HTML bruto

class ScoresResultado(Base):
    posicao_bm25: int | None      # 1 é a melhor; None se fora do top-N
    posicao_vetorial: int | None
    rrf: float
    rerank: float | None = None

# CamposExtraidos é definido na spec 06 (união discriminada por "tipo").
class ResultadoItem(Base):
    ato_id: str
    chunk_id: int
    titulo: str | None
    tipo: TipoAto
    municipio: Municipio
    data: date
    pagina_inicio: int = Field(ge=1)
    url_pdf: str                  # termina em #page=N
    snippet: list[TrechoSnippet]
    campos: "CamposExtraidos | None"
    scores: ScoresResultado

class DebugBusca(Base):
    consulta_normalizada: str
    latencia_ms: dict[str, float] # normalizacao, embedding, bm25, vetorial, fusao, rerank, hidratacao
    n_candidatos_bm25: int
    n_candidatos_vetorial: int

class RespostaBusca(Base):
    consulta: str
    modo: ModoBusca
    rerank_aplicado: bool
    resultados: list[ResultadoItem]
    debug: DebugBusca | None = None

class EdicaoResumo(Base):
    id: str
    data: date
    numero_edicao: str | None
    extra: bool
    url_pdf: str
    qualidade_texto: float | None
    metodo_extracao: Literal["nativo", "ocr", "misto"]

class AtoDetalhe(Base):
    ato_id: str
    titulo: str | None
    tipo: TipoAto
    municipio: Municipio
    pagina_inicio: int
    pagina_fim: int
    texto: str
    campos: "CamposExtraidos | None"
    edicao: EdicaoResumo

class AtoResumo(Base):
    ato_id: str
    titulo: str | None
    tipo: TipoAto
    municipio: Municipio
    data: date
    url_pdf: str

class MunicipioCobertura(Base):
    municipio: Municipio
    n_atos: int
    data_min: date
    data_max: date

class TemaAlerta(Base):
    slug: str
    titulo: str
    descricao: str
    canal_url: str | None
    recentes: list[AtoResumo]

class Saude(Base):
    status: Literal["ok", "iniciando"]
    indice_versao: str
    indice_gerado_em: datetime
    n_atos: int
    modelos: dict[str, str]

class IntervaloMetrica(Base):
    valor: float
    ic95_inf: float
    ic95_sup: float

class ConfigAvaliada(Base):
    nome: str                     # ex.: "hibrido_rerank/por_ato/e5-small"
    metricas: dict[str, IntervaloMetrica]   # recall@1, recall@5, recall@10, recall@20, mrr@10, ndcg@10
    latencia_ms_p50: float | None
    latencia_ms_p95: float | None

class ResumoAvaliacao(Base):
    gerado_em: datetime
    golden_versao: str
    n_perguntas_teste: int
    indice_hash: str
    commit: str
    configs: list[ConfigAvaliada]

class ErroAPI(Base):
    codigo: Literal["consulta_invalida", "limite_de_taxa", "indice_indisponivel", "nao_encontrado"]
    mensagem: str
```

## Warehouse (DDL aplicado por `core.warehouse.criar`)

```sql
CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);   -- schema_versao, etc.

CREATE TABLE edicoes (
  id TEXT PRIMARY KEY,                 -- "{fonte}:{fonte_id}"
  fonte TEXT NOT NULL,                 -- 'querido_diario' | 'dre'
  municipio_id TEXT NOT NULL,          -- IBGE (7 dígitos) ou 'PT'
  municipio_nome TEXT NOT NULL,
  uf TEXT,
  data TEXT NOT NULL,                  -- ISO 8601
  numero_edicao TEXT,
  extra INTEGER NOT NULL DEFAULT 0,
  url_pdf TEXT NOT NULL,
  pdf_sha256 TEXT,
  n_paginas INTEGER,
  metodo_extracao TEXT,                -- 'nativo' | 'ocr' | 'misto'
  qualidade_texto REAL,                -- 0..1
  versao_ingestao TEXT NOT NULL,
  ingerida_em TEXT NOT NULL
);
CREATE INDEX idx_edicoes_mun_data ON edicoes(municipio_id, data);

CREATE TABLE paginas (
  edicao_id TEXT NOT NULL REFERENCES edicoes(id),
  numero INTEGER NOT NULL,
  texto TEXT NOT NULL,                 -- já mascarado (CPF)
  PRIMARY KEY (edicao_id, numero)
);

CREATE TABLE atos (
  id TEXT PRIMARY KEY,                 -- sha1(edicao_id || ':' || sha1(texto_normalizado))[:16]
  edicao_id TEXT NOT NULL REFERENCES edicoes(id),
  ordem INTEGER NOT NULL,
  tipo TEXT NOT NULL,
  titulo TEXT,
  texto TEXT NOT NULL,
  pagina_inicio INTEGER NOT NULL,
  pagina_fim INTEGER NOT NULL,
  metodo_segmentacao TEXT NOT NULL,    -- 'cabecalho' | 'fallback'
  versao_segmentacao TEXT NOT NULL,
  campos_json TEXT,
  extracao_status TEXT NOT NULL DEFAULT 'pendente',  -- pendente|ok|invalida|nao_aplicavel|erro
  versao_extracao TEXT
);
CREATE INDEX idx_atos_edicao ON atos(edicao_id);

CREATE TABLE extracoes_cache (
  texto_sha256 TEXT NOT NULL,
  provedor TEXT NOT NULL,
  modelo TEXT NOT NULL,
  versao_prompt TEXT NOT NULL,
  resultado_json TEXT NOT NULL,
  criado_em TEXT NOT NULL,
  PRIMARY KEY (texto_sha256, provedor, modelo, versao_prompt)
);

CREATE TABLE alertas_envios (
  tema_slug TEXT NOT NULL,
  ato_id TEXT NOT NULL,
  enviado_em TEXT NOT NULL,
  PRIMARY KEY (tema_slug, ato_id)
);
```

## Requisitos

- R00.1 O repositório deve seguir o layout do `CLAUDE.md`, com uv workspace e os pacotes `core`, `api`, `pipeline` e `eval`.
- R00.2 O `core` não deve depender de FastAPI, PyMuPDF, ocrmypdf nem de bibliotecas de LLM. Um teste de arquitetura (import-linter ou teste próprio) deve falhar se isso ocorrer.
- R00.3 Os modelos de `core.contrato` devem ser a única definição dos tipos trocados entre API e front.
- R00.4 Quando `make openapi` rodar, o sistema deve gerar `contract/openapi.json` de forma determinística (chaves ordenadas, `operationId` estáveis). O CI deve falhar se o arquivo versionado divergir do gerado.
- R00.5 O front deve gerar `frontend/src/api/schema.d.ts` a partir de `contract/openapi.json`. O CI deve falhar se a geração produzir diff.
- R00.6 Os JSONs em `contract/exemplos/` devem validar contra os modelos Pydantic (teste no `core`) e servir como respostas dos mocks do front.
- R00.7 O warehouse deve ser criado por `core.warehouse.criar(path)`, que aplica o DDL e grava `schema_versao` em `meta`. Se a versão do arquivo for menor que a do código, então a abertura deve aplicar migrações numeradas de `backend/core/diarios_core/migracoes/` (`NNNN_descricao.sql`, contíguas a partir de `0001_inicial.sql`, que contém o DDL acima). As migrações ficam dentro do pacote para irem junto na instalação. Cada migração roda numa transação com a atualização de `schema_versao`. Se o arquivo for mais novo que o código, a abertura deve falhar.
- R00.8 O repositório deve ter `.env.example` com todos os nomes de variáveis de ambiente e um comentário de uma linha para cada.
- R00.9 Quando um PR for aberto, o CI deve rodar `make lint` e `make test`.
- R00.10 `make setup && make test` deve passar em um clone limpo.

## Decisões de design

- **Dinheiro em centavos inteiros com campo `moeda`.** Evita erro de ponto flutuante e prepara o euro da fonte portuguesa.
- **Id do ato derivado do conteúdo.** O mesmo texto gera o mesmo id mesmo que a ordem na edição mude, o que protege a deduplicação de alertas. Consequência: se a segmentação mudar as fronteiras de um ato, o id muda. Por isso o alerta tem a opção `--baseline` (spec 08).
- **Snippet como lista de trechos.** O front nunca injeta HTML vindo da API.
- **Warehouse separado do índice.** O warehouse é canônico e cresce. O índice é descartável e pequeno, reconstruído do warehouse (spec 03).

## Critérios de aceitação

- Clone limpo, `make setup && make test`: verde.
- `make openapi` duas vezes seguidas não gera diff.
- Os exemplos de `contract/exemplos/` validam e o front consegue rodar contra um mock servido por MSW usando só esses arquivos.
- O teste de arquitetura do R00.2 falha de propósito se alguém importar FastAPI no `core` (verifique uma vez).

## Tarefas

- [?] Criar o repositório, a estrutura de pastas e o `pyproject.toml` raiz do workspace
- [?] Configurar ruff, mypy (estrito no `core`), pytest e o marcador `integration`
- [?] Escrever `core.contrato` e os exemplos em `contract/exemplos/`
- [?] Escrever `core.warehouse` (criação, migrações, helpers de conexão)
- [?] Criar o Makefile com os alvos do `CLAUDE.md`
- [?] Gerar `contract/openapi.json` e o schema TypeScript, com checagem de diff
- [?] Criar o esqueleto do `frontend/` (Vite, TypeScript estrito, ESLint, Vitest)
- [?] Escrever `.env.example`
- [?] Criar `ci.yml` mínimo (lint e test)
- [?] Criar `docs/adr/0000-template.md` (contexto, decisão, alternativas, consequências, evidência)
