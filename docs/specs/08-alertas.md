# 08. Alertas

Status: ⬜ não iniciada (0/10 feitas)
Depende de: 03, 06
Bloqueia: nenhuma

## Objetivo

Avisar sobre atos novos que casam com temas monitorados (merenda escolar, obras, dispensa de licitação, por exemplo), usando canais públicos do Telegram, sem armazenar nenhum dado de usuário.

## Escopo

Dentro: temas em arquivo de configuração, casamento sobre atos novos, calibração de limiar, envio, idempotência, feed para a API e o front.
Fora: alertas por pessoa com cadastro (ver decisão de design), e-mail.

## Decisões de design

- **Temas curados em arquivo, canais públicos.** Os hosts gratuitos têm disco efêmero. Alertas por usuário exigiriam um banco externo e tratamento de dados pessoais. Com temas em `config/alertas.yml` e um canal público por tema, quem quer receber entra no canal e o sistema não guarda nada sobre ninguém. A decisão vai para o ADR 0007, e alertas por pessoa ficam no roadmap.
- **Limiar fora do RRF.** O score do RRF depende só de posições e não é comparável entre consultas, então não serve de limiar. O casamento usa palavra-chave obrigatória e, opcionalmente, similaridade de cosseno com um mínimo calibrado por tema.
- **Registrar só depois do envio.** O envio é gravado em `alertas_envios` após resposta 2xx do Telegram. Se a pipeline cair no meio, a próxima execução reenvia só o que faltou.
- **Resumo quando há muitos.** O Telegram limita a taxa de mensagens por chat. Mais de 10 casamentos de um tema na mesma execução viram uma mensagem-resumo.

## Configuração (`config/alertas.yml`)

```yaml
temas:
  - slug: merenda-escolar
    titulo: Merenda escolar
    descricao: Aquisição de gêneros alimentícios e serviços de alimentação escolar.
    palavras_chave: ["merenda", "alimentacao escolar", "generos alimenticios"]   # qualquer uma
    consulta: "aquisição de gêneros alimentícios para merenda escolar"
    tipos: [licitacao, contrato]
    municipios: []              # vazio significa todos
    cos_min: 0.80               # opcional; calibrado em data/eval/alertas/
    canal_chat_id: "@exemplo_canal_merenda"
    canal_url: "https://t.me/exemplo_canal_merenda"
```

## Requisitos

- R08.1 Os temas devem ser lidos de `config/alertas.yml`, validados com Pydantic na carga. Configuração inválida deve falhar com mensagem clara.
- R08.2 Após cada ingestão, o sistema deve avaliar o casamento de cada tema apenas sobre atos sem registro em `alertas_envios` para aquele tema.
- R08.3 Um ato casa com um tema se contiver ao menos uma das `palavras_chave` (comparadas após normalização) e, se `cos_min` estiver definido, se a similaridade de cosseno entre a `consulta` do tema e o melhor chunk do ato for maior ou igual a `cos_min`. Os filtros `tipos` e `municipios` devem ser aplicados antes.
- R08.4 Para cada tema, 30 casamentos devem ser rotulados à mão (relevante ou não) e `cos_min` ajustado para precisão de pelo menos 0,8 (meta). Os rótulos e o resultado ficam em `data/eval/alertas/`.
- R08.5 O envio deve usar a Bot API do Telegram (`sendMessage`, `parse_mode=HTML`, com escape de todo texto vindo do ato), com o token em `TELEGRAM_BOT_TOKEN`.
- R08.6 A mensagem deve trazer tipo, município, data, título, valor e contratado quando extraídos, o link do ato no front e o link do PDF na página do ato.
- R08.7 Se um tema tiver mais de 10 casamentos na execução, então o sistema deve enviar uma única mensagem-resumo com os 10 primeiros e a contagem total.
- R08.8 O sistema deve gravar o par `(tema_slug, ato_id)` em `alertas_envios` somente após resposta 2xx. Reexecutar não deve reenviar.
- R08.9 Em 429, o sistema deve respeitar `retry_after`. Erro persistente deve deixar o item sem registro, para a próxima execução, com limite de tentativas por execução.
- R08.10 O CLI deve aceitar `pipeline alert [--dry-run] [--baseline]`. `--dry-run` imprime sem enviar. `--baseline` registra os casamentos como enviados sem notificar, para a primeira carga e depois de mudar a segmentação (que muda ids de ato).
- R08.11 O sistema deve manter em `alertas_recentes` do índice os 20 últimos casamentos por tema, para `GET /alertas/temas` e para a tela de alertas.
- R08.12 O sistema não deve armazenar nenhum identificador de usuário.

## Critérios de aceitação

- Com `--dry-run`, um diário recém-ingerido produz as mensagens esperadas para os temas de teste.
- Execução real em um canal de teste entrega as mensagens, e uma segunda execução não envia nada.
- Teste de escape: um título de ato com `<`, `>` e `&` não quebra o HTML da mensagem.
- Precisão por tema calculada e registrada (meta: pelo menos 0,8).
- A primeira carga com `--baseline` não dispara nenhuma mensagem.

## Testes

Unitários: casamento por palavra-chave e por cosseno, escape HTML, montagem do resumo. Cliente do Telegram falso para testar 429 com `retry_after` e falha persistente. Teste de idempotência com o par gravado só após 2xx.

## Tarefas

- [ ] Schema e carregador de `config/alertas.yml`
- [ ] Casamento por palavra-chave e cosseno sobre atos novos
- [ ] Rotular casamentos e calibrar `cos_min` por tema
- [ ] Cliente do Telegram com escape e tratamento de 429
- [ ] Formatação da mensagem e do resumo
- [ ] Idempotência via `alertas_envios`
- [ ] `--dry-run` e `--baseline`
- [ ] Gravar `alertas_recentes` no índice
- [ ] Criar os canais e registrar `canal_url` nos temas
- [ ] ADR 0007 (alertas sem estado)
