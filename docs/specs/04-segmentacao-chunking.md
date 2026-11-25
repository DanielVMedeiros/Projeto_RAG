# 04. Segmentação em atos e chunking

Status: ⬜ não iniciada (0/9 feitas)
Depende de: 00, 05
Bloqueia: 03, 06

## Objetivo

Transformar o texto por página de uma edição em atos (unidade jurídica) e, dentro de cada ato, em chunks indexáveis. É a parte que mais afeta a qualidade da busca e a que mais rende material para o README.

## Escopo

Dentro: detecção de cabeçalhos, classificação de tipo, limpeza de cabeçalhos e rodapés de página, fallback, divisão de atos longos, estratégia de janela fixa para comparação, avaliação da segmentação.
Fora: extração de campos (spec 06) e embeddings (spec 03).

## Algoritmo

1. Carregar as páginas da edição e remover linhas repetidas em mais da metade das páginas (cabeçalho e rodapé do jornal).
2. Normalizar cada linha para casamento: maiúsculas, sem acento, espaços colapsados, letras soltas juntadas ("P O R T A R I A" vira "PORTARIA").
3. Casar a linha normalizada com os padrões de cabeçalho. Casou, inicia um ato.
4. O ato termina na linha anterior ao próximo cabeçalho ou no fim da edição.
5. Trechos longos sem cabeçalho viram atos `outro` por parágrafo (fallback).
6. Para cada ato com tipo indexável, gerar os chunks.

Padrões iniciais (ajuste com os fixtures reais, em `backend/pipeline/segmentacao/padroes.yml`):

| Tipo | Início de linha (após normalização) |
|------|--------------------------------------|
| `licitacao` | `AVISO DE (LICITACAO\|PREGAO\|ABERTURA)`, `EDITAL DE (LICITACAO\|PREGAO\|CHAMAMENTO)`, `RESULTADO DE (LICITACAO\|JULGAMENTO)`, `PREGAO (ELETRONICO\|PRESENCIAL)`, `DISPENSA DE LICITACAO`, `INEXIGIBILIDADE`, `HOMOLOGACAO` |
| `contrato` | `EXTRATO (DO\|DE) (CONTRATO\|TERMO ADITIVO\|ADITIVO\|CONVENIO)`, `TERMO ADITIVO`, `CONTRATO N` |
| `portaria` | `PORTARIA N` |
| `decreto` | `DECRETO N` |

## Decisões de design

- **O chunk natural é o ato.** Um aviso de licitação responde a uma pergunta inteira. Janela fixa corta o ato ao meio e mistura atos vizinhos no mesmo chunk, o que o rerank e a extração depois sofrem para corrigir.
- **Ato longo divide por seção.** Editais têm seções ("DO OBJETO", "CLAUSULA"). Dividir nesses pontos mantém cada chunk coerente.
- **Padrões em arquivo de dados.** Facilita ajustar sem mexer em código e testar em tabela.
- **Janela fixa como baseline, não como estratégia.** Fica implementada só para a ablação, e o mapeamento da janela para o ato por maior sobreposição de caracteres penaliza a janela de forma justa.
- **Id estável do ato** pelo conteúdo (spec 00). Reprocessar com as mesmas fronteiras não troca ids.

## Requisitos

- R04.1 O segmentador deve receber as páginas de uma edição em ordem e devolver atos com `tipo`, `titulo`, `texto`, `pagina_inicio`, `pagina_fim` e `metodo_segmentacao`.
- R04.2 Os padrões de cabeçalho devem ficar em `backend/pipeline/segmentacao/padroes.yml`, aplicados a linhas normalizadas, tolerando ruído de OCR (letras separadas por espaço, acentos perdidos, `0` no lugar de `O`).
- R04.3 Quando uma linha casar com um padrão, então o sistema deve iniciar um novo ato nela. O ato deve terminar na linha anterior ao próximo cabeçalho ou no fim da edição.
- R04.4 Antes de segmentar, o sistema deve remover linhas que se repitam em mais de 50% das páginas da edição.
- R04.5 Se um trecho com mais de 1500 caracteres ficar sem cabeçalho, então o sistema deve gerá-lo como atos `outro` com `metodo_segmentacao='fallback'`, divididos por parágrafo, em vez de anexá-lo ao ato anterior.
- R04.6 O `tipo` do ato deve vir do padrão que casou. Sem padrão, `outro`.
- R04.7 Um ato de até 400 tokens deve virar um chunk. Um ato maior deve ser dividido preferindo cabeçalhos de seção (`CLAUSULA`, `DO OBJETO`, numeração `1.` e `1.1`) e, na falta deles, parágrafos, com no máximo 400 tokens por chunk e sobreposição de 50 tokens apenas quando a divisão cair no meio de um parágrafo. Contagem de tokens com o tokenizer do modelo de embedding.
- R04.8 Cada chunk deve guardar `inicio` e `fim` como deslocamentos em caracteres no texto do ato, e a string de contexto `"{tipo} | {municipio} | {data} | {titulo}"` deve ser calculada na hora, sem ser gravada no texto.
- R04.9 O sistema deve implementar a estratégia `janela_fixa` (400 tokens, sobreposição 50, sobre o texto concatenado da edição) para a ablação, com mapeamento janela para ato por maior sobreposição de caracteres.
- R04.10 O `id` do ato deve ser `sha1(edicao_id + ':' + sha1(texto_normalizado))[:16]`.
- R04.11 O sistema deve resegmentar uma edição somente quando `versao_segmentacao` mudar ou quando as páginas mudarem.
- R04.12 Deve existir `make eval-segmentacao`, que compara a segmentação com a amostra anotada e reporta F1 de fronteiras (tolerância de uma linha), acurácia de tipo por tipo e a lista de erros.

## Metas (validar na primeira medição)

- F1 de fronteiras de `licitacao` e `contrato`: pelo menos 0,85.
- Acurácia de tipo para `licitacao` e `contrato`: pelo menos 0,90.

## Amostra anotada

30 edições em pelo menos 5 municípios, com pelo menos 5 edições vindas de OCR e 5 com múltiplas colunas. Formato em `tests/fixtures/edicoes/<id>/`: `paginas/NN.txt` e `esperado.json` (lista de atos com tipo, primeira linha e página inicial). Releia 10 edições uma semana depois para estimar a consistência da sua própria anotação e registre o número.

## Critérios de aceitação

- Metas de F1 e de acurácia atingidas, ou ADR com os números medidos e a causa.
- Todos os fixtures que já causaram bug têm teste de regressão.
- Reexecutar a segmentação duas vezes não altera ids nem contagens.
- A ablação `por_ato` contra `janela_fixa` roda pela spec 07.

## Testes

Tabela de casos para os padrões (com ruído de OCR). Teste de idempotência. Teste de limites do chunking (ato com 400, 401 e 1500 tokens). Teste de que os deslocamentos `inicio` e `fim` reconstituem o texto sem perda nem sobra.

## Tarefas

- [ ] Normalização de linha e remoção de cabeçalhos e rodapés repetidos
- [ ] Carregador de `padroes.yml` e testes em tabela
- [ ] Segmentador por cabeçalho com classificação de tipo
- [ ] Fallback por parágrafo
- [ ] Chunking por ato com divisão por seção e contagem de tokens
- [ ] Estratégia `janela_fixa` e mapeamento para ato
- [ ] Anotar a amostra e escrever `make eval-segmentacao`
- [ ] Fixtures de regressão
- [ ] ADR 0002 (chunking por ato) com a tabela de resultados
