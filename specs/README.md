# Specs

Cada arquivo descreve uma parte do projeto com objetivo, escopo, requisitos testáveis, decisões de design, critérios de aceitação e tarefas. Elas são lidas por pessoas e por agentes de código, então escreva e mantenha pensando nos dois.

## Formato

Requisitos usam a notação EARS e carregam um identificador estável (`R03.2` é o segundo requisito da spec 03):

- Contínuo: "O sistema deve ..."
- Evento: "Quando [evento], o sistema deve ..."
- Condição: "Se [condição], então o sistema deve ..."
- Estado: "Enquanto [estado], o sistema deve ..."

Números marcados como **(meta)** são hipóteses de trabalho. Na primeira medição real, confirme ou corrija o valor. Se a meta for inalcançável, registre um ADR com o número medido.

## Partes e dependências

| Spec | Parte | Depende de | Status |
|------|-------|------------|--------|
| 00 | Repositório, contrato e dados compartilhados | nada | [ ] |
| 05 | Ingestão e extração de texto | 00 | [ ] |
| 04 | Segmentação em atos e chunking | 00, 05 | [ ] |
| 03 | Núcleo de busca e índice | 00, 04 | [ ] |
| 02 | API | 00, 03 | [ ] |
| 01 | Front | 00 (mock), 02 (real) | [ ] |
| 07 | Avaliação | 03 | [ ] |
| 06 | Extração estruturada | 00, 04 | [ ] |
| 08 | Alertas | 03, 06 | [ ] |
| 09 | CI, deploy e documentação | todas | [ ] |

A numeração segue as camadas do sistema. A ordem de construção segue os marcos abaixo.

## Marcos

**M1. Fatia vertical.** Um município, ingestão com texto nativo, segmentação ingênua (fallback), índice com BM25 e vetorial, `GET /search` e front funcionando. Critério: `make demo` responde uma consulta no terminal e o front mostra resultados reais. Specs: 00, 05 (mínimo), 04 (fallback), 03 (mínimo), 02, 01.

**M2. Linha de base.** Golden set v0 e avaliação rodando com `bm25` e `vetorial`. Critério: `eval/resultados/latest.json` existe e está commitado. Spec: 07 (parcial).

**M3. Qualidade.** Segmentação por cabeçalho, extração estruturada, híbrido com RRF e rerank, ablação completa. Critério: tabela de ablação no README com intervalos de confiança. Specs: 04, 06, 03 e 07 completas.

**M4. Produto.** Alertas, CI/CD, deploy, ADRs e README final. Opcional: fonte portuguesa (DRE). Specs: 08, 09 e o adaptador opcional da 05.

Se o prazo apertar, corte nesta ordem: fonte portuguesa, comparação com modelo de embedding maior, rerank em produção.

## Glossário

- **Edição:** o PDF de uma publicação do diário (um dia, ou uma edição extra).
- **Ato:** unidade jurídica dentro de uma edição (portaria, aviso de licitação, extrato de contrato).
- **Chunk:** trecho indexável de um ato. Um ato curto é um chunk. Um ato longo vira vários.
- **Warehouse:** `warehouse.sqlite`, o banco canônico da pipeline (edições, páginas, atos, caches, envios).
- **Índice:** `index.sqlite`, artefato somente leitura gerado do warehouse e servido pela API.
- **Golden set:** perguntas com os atos relevantes anotados, usadas na avaliação.
- **Ablação:** comparação de configurações do sistema mudando uma peça por vez.

## Decisões em aberto

Estas decisões ficam para o momento da implementação. Cada uma vira um ADR.

1. Quais municípios entram (5 a 10, de portes diferentes). Confira a cobertura de cada um na API do Querido Diário antes de fechar a lista.
2. Qual LLM faz a extração na API gratuita e qual modelo local entra na comparação.
3. Provedor de hospedagem da API (critérios na spec 09).
4. Qual reranker cabe no orçamento de memória.
5. Escopo da fonte portuguesa: quais tipos de ato e qual formato de acesso.
6. Licença dos dados e termos de uso de cada fonte.

## Como usar com um agente de código

Abra o repositório com `CLAUDE.md` na raiz. Peça: "Implemente a spec 00, tarefa por tarefa, e pare ao final para revisão." Revise o diff, rode `make test`, faça o commit e passe para a próxima spec da ordem dos marcos.
