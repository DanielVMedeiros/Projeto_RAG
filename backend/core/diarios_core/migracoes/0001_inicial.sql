-- Esquema inicial do warehouse (spec 00).
CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);

CREATE TABLE edicoes (
  id TEXT PRIMARY KEY,                 -- "{fonte}:{fonte_id}"
  fonte TEXT NOT NULL,                 -- 'dionet' | 'petropolis' | 'dre' (ADR 0010)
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
