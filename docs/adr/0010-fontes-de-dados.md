# 0010. Diários oficiais direto da fonte e PNCP, sem o Querido Diário

Status: aceita
Data: 2026-11-26

## Contexto

A spec 05 previa a API do Querido Diário como fonte única de edições. Na data desta decisão ela está fora do ar há mais de dois meses, sem previsão de volta:

- O host antigo, `api.queridodiario.ok.org.br`, recusa o handshake TLS (`ERR_SSL_VERSION_OR_CIPHER_MISMATCH`) desde pelo menos 13/09/2026 (issue #110 do `querido-diario-api`).
- O site migrou para `queridodiario.org.br` e redireciona `/api` para `api.queridodiario.org.br`, que respondeu 503 em 25/11 e não respondeu em 26/11. A issue #113 relata erro 522 em todas as consultas desde 19/10/2026.
- Não há anúncio de descontinuação. O repositório da API não está arquivado, e os raspadores do projeto seguem ativos.

Restrições: custo zero, nenhuma chave paga, idempotência e mascaramento de CPF antes de gravar. O usuário quer Rio de Janeiro, São Paulo e Petrópolis na lista de municípios.

## Decisão

As edições passam a vir direto dos sites oficiais dos diários, com um adaptador por plataforma atrás de `FonteDiarios`. O primeiro é `dionet` (plataforma DIONET/IONEWS). Os dados de licitação dos municípios entram depois pelo PNCP (Portal Nacional de Contratações Públicas), como segunda fonte. O Querido Diário sai do projeto: o cliente da API foi removido e não volta mesmo que ela volte (decisão do usuário em 2026-11-26), para manter uma única forma de coleta.

A lista de municípios privilegia quem usa a mesma plataforma, porque um adaptador atende vários:

| Município | UF | Porte | Fonte |
|-----------|----|-------|-------|
| Rio de Janeiro | RJ | metrópole | `dionet` |
| São José dos Campos | SP | grande, interior | `dionet` |
| Petrópolis | RJ | médio, interior | `petropolis` |
| Corumbá | MS | médio-pequeno | `dionet` |
| Jaru | RO | pequeno | `dionet` |

Ficam pendentes São Paulo (sem PDF por edição, ver abaixo) e Serra (ES), que usa a DIONET no portal do estado com o parâmetro `?subtheme=diariodaserra`. Campinas, Maceió, Florianópolis e Feira de Santana saíram da lista: cada um pediria um adaptador próprio, e Maceió publica em diário de associação, com vários municípios no mesmo PDF.

## Alternativas

| Alternativa | Por que não |
|-------------|-------------|
| Esperar a API do Querido Diário voltar, ou manter o cliente para quando voltar | Fora do ar há mais de dois meses e sem previsão; bloqueia o marco M1. Manter dois caminhos de coleta para o mesmo município só aumenta o que testar |
| Rodar localmente os raspadores Scrapy do Querido Diário | Traz o Scrapy e uma ponte entre a saída dele e o warehouse; não cobre São Paulo nem Petrópolis |
| Só o PNCP | Perde portarias, nomeações e decretos, e a segmentação (spec 04) deixa de ter papel |
| Só os sites oficiais | Válido, mas sem o PNCP a parte de licitação fica restrita ao que os diários publicam |

## Consequências

- Cada plataforma de diário pede um adaptador próprio, mais frágil que uma API agregadora: uma mudança no site quebra a ingestão daquele município. Os testes de integração (`@pytest.mark.integration`) servem de alarme.
- `config/municipios.yml` ganha `fonte` e, para adaptadores de site, `url_base`. O município escolhe o adaptador.
- As regras de educação com o servidor (User-Agent com contato, backoff, 2 downloads simultâneos) ficam num cliente HTTP comum, `ingestao/http.py`, e valem para todas as fontes.
- Nenhuma das fontes oferece texto extraído. O R05.9 (comparar com o `txt` da fonte) perde a linha de base que vinha do Querido Diário e fica em aberto.
- O PNCP traz dados já estruturados e não diários em PDF. Como esses dados entram no warehouse é uma decisão a tomar antes de codar essa fonte.
- Petrópolis tem adaptador próprio (`petropolis`), porque o site é uma página por dia com o link do PDF.
- São Paulo (SEI ePubli) não publica PDF por edição: cada dia é uma página HTML de ~7 MB com as matérias separadas e links com token de sessão. Ingerir São Paulo exige decidir como HTML sem página entra no warehouse.

## Evidência

Medido em 2026-11-26 com `pipeline ingest --municipio 3304557 --desde 2025-11-03 --ate 2025-11-04`:

- 4 edições (2 normais e 2 suplementos) e 1.391 páginas, todas com texto nativo, em 12 s. Foram 41 CPFs mascarados, e nenhum CPF formatado sobrou no texto gravado.
- A segunda execução levou 1,5 s, pulou as 4 edições e não gravou duplicata.
- Uma das edições, um suplemento de 1.050 páginas, ficou com `qualidade_texto` 0,56, abaixo do limiar de 0,6. O texto nativo está correto: são listas de placas e números de auto de infração, quase sem palavras. É um caso para o ADR 0008, não um defeito de extração.
- Petrópolis, `pipeline ingest --municipio 3303906 --desde 2025-11-01 --ate 2025-11-07`: 6 edições, `qualidade_texto` de 0,90 a 0,96 e 4 CPFs mascarados. A segunda execução pulou as 6 edições.
- O teste `test_integracao_dionet_rio_lista_e_baixa_uma_edicao` passou contra `doweb.rio.rj.gov.br`.
- Os outros municípios da DIONET, `pipeline ingest --desde 2025-11-03 --ate 2025-11-04`: São José dos Campos com 2 edições (6 e 8 páginas, qualidade 0,61 e 0,68), Corumbá com 2 (17 e 14 páginas, 0,89 e 0,83) e Jaru com 3, incluindo um suplemento (qualidade de 0,65 a 0,93). Todas com texto nativo e nenhuma falha. A segunda execução de Jaru pulou as 3 edições em 1,3 s.
- A API do PNCP (`/api/consulta/v1/contratacoes/publicacao`) respondeu com pregões de Petrópolis de novembro de 2025.
