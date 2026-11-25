# Specs

Cada arquivo descreve uma parte do projeto com objetivo, escopo, requisitos testáveis, decisões de design, critérios de aceitação e tarefas. Elas são lidas por pessoas e por agentes de código, então escreva e mantenha pensando nos dois.

## Formato

Requisitos usam a notação EARS e carregam um identificador estável (`R03.2` é o segundo requisito da spec 03):

- Contínuo: "O sistema deve ..."
- Evento: "Quando [evento], o sistema deve ..."
- Condição: "Se [condição], então o sistema deve ..."
- Estado: "Enquanto [estado], o sistema deve ..."

### Andamento das tarefas

Cada tarefa da seção `## Tarefas` leva um marcador. Ele é a única coisa que se edita à mão para registrar andamento:

| Marcador | Estado | Quando usar |
|----------|--------|-------------|
| `- [ ]` | ⬜ não iniciada | Nada feito ainda |
| `- [>]` | 🔄 em andamento | Alguém está trabalhando nela agora |
| `- [~]` | 🟨 parcial | Começada e parada, ou adiantada por outra spec; diga entre parênteses o que falta |
| `- [?]` | 👀 aguardando aprovação | Feita e verificada, falta revisão ou commit |
| `- [x]` | ✅ pronta | Aprovada e commitada |

O status de cada spec é derivado das tarefas: ✅ se todas estão prontas; 🔄 se alguma está em andamento; 👀 se todas estão feitas e alguma aguarda aprovação; 🟨 se há algo feito ou começado; ⬜ caso contrário. `scripts/status_specs.py` reescreve a linha `Status:` de cada spec, a tabela abaixo e o [`docs/status.md`](../status.md). Ele roda sozinho a cada edição do Claude Code em `docs/specs/` (hook em `.claude/settings.json`), e `make lint` falha se algo estiver desatualizado. Para rodar à mão: `make status`.

Números marcados como **(meta)** são hipóteses de trabalho. Na primeira medição real, confirme ou corrija o valor. Se a meta for inalcançável, registre um ADR com o número medido.

## Partes e dependências

<!-- status:inicio -->

| Spec | Parte | Depende de | Status | Tarefas |
|------|-------|------------|--------|---------|
| 00 | Repositório, contrato e dados compartilhados | nada | 👀 aguardando aprovação | 10/10 feitas, 10 aguardando aprovação |
| 05 | Ingestão e extração de texto | 00 | ⬜ não iniciada | 0/12 feitas |
| 04 | Segmentação em atos e chunking | 00, 05 | ⬜ não iniciada | 0/9 feitas |
| 03 | Núcleo de busca e índice | 00, 04 | ⬜ não iniciada | 0/12 feitas |
| 02 | API | 00, 03 | 🟨 parcial | 1/11 feitas, 1 aguardando aprovação, 2 parciais |
| 01 | Front | 00 (contrato e mocks), 02 (API real) | 🟨 parcial | 1/22 feitas, 1 aguardando aprovação, 2 parciais |
| 07 | Avaliação | 03 (mínimo: busca BM25 funcionando) | ⬜ não iniciada | 0/11 feitas |
| 06 | Extração estruturada | 00, 04 | 🟨 parcial | 0/10 feitas, 1 parcial |
| 08 | Alertas | 03, 06 | ⬜ não iniciada | 0/10 feitas |
| 09 | CI, deploy e documentação | todas | 🟨 parcial | 0/12 feitas, 1 parcial |

Tabela gerada por `scripts/status_specs.py` a partir dos marcadores das tarefas. Não edite à mão: mude o marcador da tarefa na spec. Detalhe em [`docs/status.md`](../status.md).

<!-- status:fim -->

A numeração segue as camadas do sistema. A ordem de construção segue os marcos abaixo.

## Marcos

**M1. Fatia vertical.** Um município, ingestão com texto nativo, segmentação ingênua (fallback), índice com BM25 e vetorial, `GET /search` e front funcionando. Critério: `make demo` responde uma consulta no terminal e o front mostra resultados reais. Specs: 00, 05 (mínimo), 04 (fallback), 03 (mínimo), 02, 01.

**M2. Linha de base.** Golden set v0 e avaliação rodando com `bm25` e `vetorial`. Critério: `data/eval/resultados/latest.json` existe e está commitado. Spec: 07 (parcial).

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
