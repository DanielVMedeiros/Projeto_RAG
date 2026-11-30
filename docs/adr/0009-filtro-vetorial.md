# 0009. Filtros do vetorial nas colunas de metadados do vec0

Status: aceita
Data: 2026-11-27

## Contexto

Os filtros de município, tipo e período precisam valer em todos os modos de busca (R03.7), e o vetorial tem que devolver os `n_candidatos` mais próximos que passam no filtro (R03.6). O sqlite-vec 0.1.9 permite duas formas de fazer isso:

- **`metadados`:** colunas `municipio_id`, `tipo` e `data` na própria tabela `vec0`, com o filtro no `WHERE` do KNN.
- **`sobrebusca`:** pedir `fator × n_candidatos` vizinhos sem filtro e descartar depois, na junção com `atos` e `edicoes`.

## Decisão

Usamos `metadados`, que é o padrão do `Buscador`. A `sobrebusca` continua implementada (`filtro_vetorial="sobrebusca"`) só para reproduzir esta medição.

## Alternativas

| Alternativa | Por que não |
|-------------|-------------|
| `sobrebusca` com fator 5 | Mais lenta em todos os cenários e perde quase todos os vizinhos quando o filtro é seletivo: com um município de 2% dos chunks, devolve 11% do que deveria. |
| `sobrebusca` com fator adaptativo (aumentar até preencher) | Mais consultas por busca e latência imprevisível justamente nos filtros raros, sem vantagem sobre o filtro na própria tabela. |
| Uma tabela `vec0` por município (partição) | Não resolve tipo e período, e multiplica tabelas a cada município novo. |

## Consequências

- O `vec0` guarda as três colunas de metadados por chunk (60 kB para os 74 chunks do índice de teste, contra 1,5 MB dos vetores).
- O `vec0` não aceita outro `ORDER BY` além da distância, então o buscador pede os vizinhos numa consulta e o ato de cada chunk em outra (`_vizinhos` e `_ato_dos_chunks`).
- A busca no `vec0` é força bruta. Em 80 mil chunks, que é perto do teto de 150 MB do índice, o vetorial leva cerca de 100 ms. Se o índice crescer além disso, o orçamento de tamanho estoura antes do de latência, e os dois pedem um novo ADR.

## Evidência

`make eval-filtro-vetorial` (`backend/eval/diarios_eval/filtro_vetorial.py`) monta um índice sintético de 80 mil chunks com vetores aleatórios normalizados de 384 dimensões (138 MB) e municípios com participação de 40%, 20%, 15%, 12%, 11% e 2%. Ele roda 30 consultas por cenário no modo `vetorial` com `n_candidatos=50`. A cobertura é a fração dos vizinhos devolvidos pela estratégia `metadados` (busca exata) que a outra estratégia também devolve. Resultado em `data/eval/resultados/filtro_vetorial.json`, medido em 2026-11-27 no Windows 11:

| Cenário | Estratégia | p50 (ms) | p95 (ms) | Cobertura |
|---------|------------|---------:|---------:|----------:|
| sem filtro | metadados | 121,7 | 136,7 | 1,000 |
| sem filtro | sobrebusca | 131,7 | 147,7 | 1,000 |
| município grande (40%) | metadados | 112,0 | 118,5 | 1,000 |
| município grande (40%) | sobrebusca | 134,8 | 146,2 | 1,000 |
| município raro (2%) | metadados | 98,2 | 128,9 | 1,000 |
| município raro (2%) | sobrebusca | 134,7 | 159,9 | 0,109 |
| raro + contrato + 1 mês (~0,07%) | metadados | 101,5 | 114,3 | 1,000 |
| raro + contrato + 1 mês (~0,07%) | sobrebusca | 130,5 | 143,8 | 0,006 |

No índice real de teste, com 74 chunks, o vetorial leva 1,5 ms (p50).
