# 07. Avaliação

Status: ⬜ não iniciada (0/11 feitas)
Depende de: 03 (mínimo: busca BM25 funcionando)
Bloqueia: nenhuma, mas todas as decisões de qualidade dependem dela

## Objetivo

Medir a qualidade da busca de forma reproduzível e com intervalos de confiança, comparar configurações do sistema peça por peça (ablação) e travar regressões no CI. Esta é a parte que transforma o projeto de demonstração em engenharia.

## Escopo

Dentro: golden set, geração e revisão de perguntas, métricas, ablação, relatórios, regressão no CI, análise de erros.
Fora: avaliação de segmentação (R04.12) e de extração (R06.11), que esta spec apenas agrega.

## Decisões de design

- **Avaliação no nível do ato.** O usuário quer o ato, não um trecho. Resultados repetidos do mesmo ato contam uma vez, o que também torna `por_ato` e `janela_fixa` comparáveis.
- **Perguntas sintéticas com cuidado.** Perguntas geradas por LLM a partir do ato tendem a copiar palavras dele, o que inflaciona o BM25. Mitigações: instrução de parafrasear, filtro automático por sobreposição de trigramas, perguntas escritas à mão e relatório separado por origem.
- **Split fixo dev e teste.** Hiperparâmetros (`k` do RRF, `n_candidatos`, `n_rerank`) são ajustados só no dev. Os números oficiais saem do teste.
- **Intervalos de confiança.** Com 100 a 200 perguntas, diferenças pequenas são ruído. Bootstrap sobre as perguntas mostra quando uma melhoria é real.
- **Mini avaliação no CI.** O índice completo não vai para o CI. Um índice mini e 40 perguntas pegam regressões grosseiras em minutos.

## Formato do golden set (`data/eval/golden/vN.jsonl`)

```json
{"id": "q0042", "pergunta": "quem fornece a merenda das escolas de Niterói em 2026?",
 "ato_ids_relevantes": ["a1b2c3d4e5f60718"], "tipo_pergunta": "por_campo",
 "origem": "manual", "revisada": true, "split": "teste", "municipio_filtro": null}
```

`tipo_pergunta`: `lexical` (as palavras da pergunta aparecem no ato), `semantica` (paráfrase, sem coincidência de termos) ou `por_campo` (depende de valor, órgão ou contratado). `origem`: `manual` ou `sintetica`.

## Requisitos

- R07.1 O golden set deve ter de 100 a 200 perguntas, no formato acima, com pelo menos 30 escritas à mão como alguém que procura um ato de verdade (por exemplo, um jornalista).
- R07.2 A geração sintética deve usar atos amostrados com estratificação por município e tipo, de 1 a 2 perguntas por ato, com instrução de parafrasear. O sistema deve descartar perguntas que tenham algum trigrama de palavras em comum com o ato.
- R07.3 Todas as perguntas do split de teste devem ser revisadas à mão (`revisada: true`). A taxa de rejeição na revisão deve ser registrada.
- R07.4 O split deve ser 30% dev e 70% teste, fixado por semente, e gravado no arquivo.
- R07.5 As métricas devem ser calculadas no nível do ato: recall@{1,5,10,20}, MRR@10 e nDCG@10, mais latência p50 e p95 por estágio.
- R07.6 Todas as métricas devem vir com intervalo de confiança de 95% por bootstrap (1000 reamostragens sobre as perguntas, semente fixa).
- R07.7 A matriz de ablação deve cobrir `bm25`, `vetorial`, `hibrido`, `hibrido_rerank`, cruzados com chunking `por_ato` e `janela_fixa` e com o modelo de embedding padrão e uma alternativa maior (esta só offline). Cada célula é uma configuração nomeada e reproduzível (`hibrido_rerank/por_ato/e5-small`).
- R07.8 O relatório deve quebrar as métricas por `tipo_pergunta` e por `origem`, para expor o viés lexical das perguntas sintéticas.
- R07.9 A saída deve ser `data/eval/resultados/AAAA-MM-DDTHHMM.json` e `latest.json`, ambos no formato `ResumoAvaliacao` (spec 00), mais um `relatorio.md` gerado. Deve incluir versão do golden set, hash do índice e commit.
- R07.10 `make eval-mini` deve usar 40 perguntas e `tests/fixtures/mini_index.sqlite` e terminar em menos de 2 minutos no CI (meta).
- R07.11 O CI deve falhar se, no `eval-mini`, o recall@10 do `hibrido` cair mais de 2 pontos percentuais ou o nDCG@10 cair mais de 0,02 em relação a `data/eval/baseline.json`. Atualizar o baseline exige commit separado com justificativa.
- R07.12 Um script deve listar as 20 piores perguntas (sem ato relevante no top 10), e a análise manual da causa provável deve ir para `docs/analise-de-erros.md`.
- R07.13 `make eval` deve agregar os relatórios de busca, de segmentação (R04.12) e de extração (R06.11) em `data/eval/resultados/`.
- R07.14 O ajuste de hiperparâmetros deve gravar a grade testada e os resultados no dev em `data/eval/resultados/tuning.json`.

## Critérios de aceitação

- `data/eval/resultados/latest.json` válido contra `ResumoAvaliacao`, com todas as configurações da matriz.
- O CI trava um PR que degrade a busca de propósito (verifique uma vez com uma mudança deliberadamente ruim).
- A tabela de ablação do README é gerada do `latest.json`, sem edição manual.
- `docs/analise-de-erros.md` existe, com as piores perguntas e a causa de cada uma.
- O relatório mostra explicitamente onde o rerank ou o vetorial não ajudaram, se for o caso.

## Testes

Unitários das métricas com casos pequenos calculados à mão (recall, MRR, nDCG). Teste do bootstrap com semente fixa. Teste do filtro de trigramas. Validação do JSON de saída contra o modelo Pydantic.

## Tarefas

- [ ] Formato do golden set e validador
- [ ] Escrever à mão as 30 perguntas iniciais
- [ ] Gerador sintético com filtro de trigramas
- [ ] Revisão do split de teste e registro da taxa de rejeição
- [ ] Métricas no nível do ato e bootstrap
- [ ] Runner de configurações nomeadas (ablação)
- [ ] Relatórios por `tipo_pergunta` e por `origem`
- [ ] Saída `latest.json` e `relatorio.md`
- [ ] Índice mini, `eval-mini` e regra de regressão no CI
- [ ] Ajuste de hiperparâmetros no dev
- [ ] Script e documento de análise de erros
