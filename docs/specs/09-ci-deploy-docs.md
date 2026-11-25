# 09. CI, deploy e documentação

Status: 🟨 parcial (0/12 feitas, 1 parcial)
Depende de: todas
Bloqueia: nenhuma

## Objetivo

Automatizar testes, avaliação, pipeline diária e deploy a custo zero, e deixar o repositório legível para quem avalia: README com diagrama, resultados reais, decisões justificadas e custos documentados.

## Escopo

Dentro: workflows do GitHub Actions, Dockerfile da API, publicação de artefatos, deploy do front e da API, ADRs, README, `docs/custos.md`.
Fora: observabilidade além de logs, health e badge.

## Visão da publicação

```text
cron diário -> restaura warehouse (release data-latest)
            -> ingest -> segment -> extract -> build-index -> eval -> alert
            -> publica warehouse.sqlite e index.sqlite (com sha256)
            -> chama o deploy hook da API
deploy da API: Docker build baixa o índice e os modelos (verificando sha256) e embute na imagem
deploy do front: build estático com VITE_API_URL
```

## Decisões de design

- **Índice dentro da imagem.** O host gratuito tem disco efêmero e cold start. Baixar centenas de megabytes a cada partida seria inviável. O índice é embutido no build da imagem, e a pipeline diária dispara um redeploy.
- **Release como armazenamento.** O warehouse e o índice vivem como assets do release `data-latest` (limite de 2 GB por arquivo). Publicação em duas fases evita expor artefato parcial.
- **Provedor por ADR.** Os limites dos planos gratuitos mudam. A escolha do host da API é decidida e datada no ADR 0005, com plano B.
- **Custo como requisito documentado.** `docs/custos.md` registra cada serviço, o limite e a data da verificação.

## Requisitos

- R09.1 O workflow `ci.yml` deve rodar em PR e em push na `main`: ruff, mypy, pytest sem integração, verificação de diff do OpenAPI e dos tipos do front, eslint, tsc, Vitest, build do front, smoke test do Playwright contra o mock e `make eval-mini` com a regra de regressão. Com cache de uv e npm. Duração total de no máximo 10 minutos (meta).
- R09.2 O workflow `pipeline.yml` deve rodar por cron diário em horário de baixa e por `workflow_dispatch`. Deve restaurar o warehouse do release `data-latest`, rodar `ingest`, `segment`, `extract` (com teto de chamadas), `build-index`, a avaliação completa sobre o índice novo e `alert`, e então publicar warehouse e índice. Deve usar `concurrency: pipeline` sem cancelamento e `timeout-minutes` explícito.
- R09.3 Se qualquer etapa falhar, o sistema não deve publicar warehouse nem índice parciais, e o último release bom deve continuar valendo. A publicação deve subir os arquivos com nome temporário, verificar o sha256 e só então promovê-los.
- R09.4 O workflow `deploy-web.yml` deve construir o front com `VITE_API_URL` e publicá-lo em GitHub Pages ou Cloudflare Pages.
- R09.5 O Dockerfile da API deve ser multi-stage, usar usuário não root e um único worker `uvicorn`, receber `INDEX_URL`, `INDEX_SHA256`, `MODELS_URL` e `MODELS_SHA256` como argumentos de build e verificar os hashes, e ter `HEALTHCHECK` em `/health`. A imagem final deve ter no máximo 800 MB (meta).
- R09.6 O provedor de hospedagem da API deve ser escolhido no ADR 0005 com estes critérios: plano gratuito sem cartão se possível, pelo menos 512 MB de memória, build por Dockerfile, deploy hook, cold start medido. Os limites devem ser verificados na data da decisão e registrados em `docs/custos.md`, com um plano B.
- R09.7 Segredos devem existir apenas em GitHub Secrets e nas variáveis do provedor. O CI deve rodar uma varredura de segredos (gitleaks).
- R09.8 `docs/custos.md` deve ter uma tabela com serviço, uso, limite do plano gratuito, data da verificação e o que fazer se o limite mudar.
- R09.9 O sistema deve medir o cold start da API no host escolhido e registrar o número em `docs/medidas.md`.
- R09.10 O README deve seguir a estrutura abaixo, com resumo curto em inglês no topo.
- R09.11 Os ADRs listados abaixo devem existir, cada um com contexto, decisão, alternativas, consequências e evidência (números ou links para relatórios).
- R09.12 O repositório deve ter licença MIT para o código e uma seção no README sobre os dados: fontes, termos de uso e o aviso de que o projeto não substitui a consulta ao diário oficial.
- R09.13 O release `data-latest` deve manter apenas os 3 últimos índices.
- R09.14 O README deve exibir o badge de status do último `pipeline.yml`.

## Estrutura do README

1. Resumo em português e em inglês, GIF ou vídeo curto da demo e link para o ar.
2. Por que o projeto existe (um parágrafo).
3. Arquitetura, com diagrama (Mermaid).
4. Resultados: tabela de ablação com intervalos de confiança (gerada do `latest.json`), acurácia de extração por campo, F1 de segmentação.
5. Decisões: lista de ADRs com uma linha cada.
6. Como rodar localmente.
7. Custo zero: a tabela de `docs/custos.md`.
8. Limitações conhecidas e análise de erros.
9. Roadmap (fonte portuguesa, alertas por pessoa, avaliação com usuários).

## ADRs obrigatórios

| Nº | Título |
|----|--------|
| 0001 | SQLite (FTS5 e sqlite-vec) em vez de Postgres ou Qdrant |
| 0002 | Chunking por ato |
| 0003 | Modelo de embedding |
| 0004 | Rerank em produção: memória contra ganho |
| 0005 | Hospedagem e custo zero |
| 0006 | Mascaramento de dados pessoais |
| 0007 | Alertas sem estado |
| 0008 | Extração de texto: nativo, OCR e comparação com o texto da fonte |
| 0009 | Estratégia de filtro na busca vetorial |

## Critérios de aceitação

- Um PR com teste quebrado, regressão de avaliação ou segredo vazado é bloqueado pelo CI (verifique cada caso uma vez).
- Rodar `pipeline.yml` manualmente publica um índice novo, a API reinicia com ele e `/health` mostra a nova versão e a data de geração.
- Uma falha forçada no meio da pipeline não altera o release `data-latest`.
- Uma pessoa que não conhece o projeto, só lendo o README, entende o que faz, vê os números e consegue rodar localmente em até 15 minutos.
- `docs/custos.md` e `docs/medidas.md` existem e estão datados.

## Tarefas

- [~] `ci.yml` completo com cache e regra de regressão (spec 00: `ci.yml` mínimo com lint, test e cache de uv e npm)
- [ ] Varredura de segredos (gitleaks)
- [ ] Dockerfile da API e teste local de build com hashes
- [ ] `pipeline.yml` com restauração, etapas, publicação em duas fases e deploy hook
- [ ] `deploy-web.yml`
- [ ] Escolher o host da API, medir cold start e escrever o ADR 0005
- [ ] `docs/custos.md` e `docs/medidas.md`
- [ ] Diagrama de arquitetura em Mermaid
- [ ] Gerar a tabela de ablação do README a partir de `latest.json`
- [ ] Escrever os ADRs 0001 a 0009 com a evidência
- [ ] README final, licença e seção de dados
- [ ] Gravar o GIF ou vídeo da demo
