# 05. Ingestão e extração de texto

Status: 🟨 parcial (11/17 feitas, 5 aguardando aprovação, 1 parcial)
Depende de: 00
Bloqueia: 04, 06

## Objetivo

Coletar edições de diários oficiais de forma incremental e idempotente, extrair o texto por página com a ordem de leitura correta (inclusive em PDFs escaneados e em várias colunas), mascarar dados pessoais e gravar tudo no warehouse.

## Escopo

Dentro: adaptadores das fontes (diários oficiais direto do site e PNCP; ADR 0010), download, extração de texto nativo e por OCR, métrica de qualidade, mascaramento de CPF, CLI, adaptador opcional da fonte portuguesa.
Fora: segmentação (spec 04) e extração de campos (spec 06).

## Fluxo

```text
FonteDiarios.listar -> baixar PDF -> sha256 -> extrair texto por página
   -> (OCR se necessário) -> qualidade -> mascarar CPF -> gravar edicoes e paginas
```

## Decisões de design

- **Fonte atrás de uma interface.** `FonteDiarios` (Protocol) com `listar(territorios, desde, ate)` e `baixar(edicao)`. Cada município escolhe o adaptador em `config/municipios.yml`. O adaptador português entra depois sem tocar no resto.
- **Diários direto da fonte (ADR 0010).** A API do Querido Diário saiu do ar (TLS recusado desde set/2026, 503 e 522 depois), e o projeto deixou de usá-la. As edições vêm do site oficial de cada diário, com um adaptador por plataforma, e a lista de municípios privilegia plataformas compartilhadas. O primeiro adaptador é `dionet` (DIONET/IONEWS), que atende Rio de Janeiro, São José dos Campos, Corumbá e Jaru: `GET {url_base}/apifront/portal/edicoes/edicoes_from_data/AAAA-MM-DD.json`, uma requisição por dia, e PDF em `{url_base}/portal/edicoes/download/{id}`. O `id` da plataforma é estável, então `fonte_id = {municipio_id}:{id}`; `suplemento = 1` vira `extra`.
- **Petrópolis direto do site.** O D.O. de Petrópolis tem uma página por dia (`{url_base}?data=AAAA-MM-DD`) com o link do PDF e o rótulo `D.O. Nº NNNN <small>Suplemento</small>` (vazio na edição normal). O adaptador `petropolis` confere que o cabeçalho da página mostra a data pedida e que o número do rótulo bate com o nome do arquivo; se não, falha em vez de gravar edição no dia errado. `fonte_id = {municipio_id}:{numero}`.
- **São Paulo fica pendente.** O Diário Oficial da Cidade (SEI ePubli) não publica PDF por edição: cada dia é uma página HTML de ~7 MB com as matérias já separadas e links com token de sessão. A pipeline assume PDF e página, então São Paulo precisa de uma decisão antes do adaptador (por exemplo, ingerir as matérias do HTML como páginas, ou como atos já segmentados).
- **HTTP comum.** User-Agent com contato (`FONTES_CONTATO`), backoff e o limite de 2 downloads ficam em `ingestao/http.py`, usado por todas as fontes. O download recusa resposta que não comece com `%PDF` (página de erro ou de login servida com 200).
- **Texto por página no warehouse.** Citar a página exata exige o texto por página, e guardá-lo permite resegmentar sem baixar o PDF de novo. O PDF em si não é persistido.
- **Texto próprio.** Extrair o texto do PDF dá a página e a ordem de colunas. Nenhuma das fontes atuais oferece texto extraído para servir de linha de base (R05.9 em aberto).
- **Mascarar antes de gravar.** Nada com CPF chega ao warehouse, logo nada chega ao índice, aos logs nem ao release público.
- **Estágios com versão.** Cada estágio grava a própria versão (`versao_ingestao`). Mudar uma regra de extração de texto reprocessa só o necessário.
- **Pular sem baixar.** Descobrir o sha256 exige baixar o PDF, o que impediria a segunda execução de terminar em segundos. Por isso a edição é pulada sem download quando já está no warehouse com a mesma `url_pdf` e a mesma `versao_ingestao`. Com `--reprocessar`, ou se a URL mudou, o PDF é baixado e o sha256 decide (R05.4).
- **Atos invalidados, não apagados.** Quando o PDF muda, os atos da edição recebem `versao_segmentacao = 'invalidada'` e a spec 04 os resegmenta. Isso não exige coluna nova no warehouse e preserva o histórico até a resegmentação.
- **Qualidade no fim da execução.** O vocabulário do R05.7 é montado depois que as edições da execução foram gravadas, a partir das edições nativas do warehouse (até 500, as mais recentes). Uma palavra só entra se aparecer em ao menos 2 edições. A nota é `fração no vocabulário × (1 − 2 × fração de símbolos estranhos)`, limitada a [0, 1]. Edição abaixo do limiar não ganha coluna própria: o limiar é aplicado na construção do índice (spec 03), e a contagem sai no log `ingestao_concluida`.

## Requisitos

- R05.1 O sistema deve definir `FonteDiarios` como Protocol, com um adaptador por plataforma de diário dos municípios escolhidos, começando por `Dionet` e `Petropolis` (ADR 0010).
- R05.2 Todo adaptador HTTP deve listar o período inteiro (paginando quando a fonte paginar), enviar `User-Agent` identificado com contato, aplicar backoff exponencial em 429, 5xx e erro de rede, limitar a 2 downloads concorrentes e usar timeout. Os nomes de campos da resposta devem seguir o formato vigente da fonte na data da implementação (verifique antes de codar).
- R05.3 A configuração deve ficar em `config/municipios.yml`: `id` IBGE, `nome`, `uf`, `desde`, `fonte` e, para adaptadores de site, `url_base` (https). O arquivo deve trazer a lista real, de 5 a 10 municípios de portes diferentes, e exemplos comentados dos que ainda faltam. Verifique a cobertura de cada município na fonte antes de incluí-lo.
- R05.4 A chave de edição é `(fonte, fonte_id)`. Se `pdf_sha256` não mudou, então o sistema deve pular a edição. Se mudou, então deve reprocessar as páginas e marcar os atos dependentes para resegmentação.
- R05.5 A extração nativa deve usar PyMuPDF por página (`get_text("blocks")`), ordenando os blocos por coluna (agrupamento por `x0` com limiar) e depois por `y0`.
- R05.6 Se mais da metade das páginas tiver menos de 100 caracteres úteis, então o sistema deve rodar ocrmypdf (`-l por`, `--skip-text`, `--deskew`, `--rotate-pages`) e extrair de novo. O método deve ser registrado como `nativo`, `ocr` ou `misto`.
- R05.7 O sistema deve calcular `qualidade_texto` por edição (0 a 1): proporção de tokens alfabéticos presentes em um vocabulário construído a partir de páginas de PDF nativo do próprio corpus, com penalidade para a proporção de símbolos estranhos. Edições abaixo do limiar configurável (meta: 0,6) devem receber flag, ficar fora do índice por padrão e ser contadas no relatório.
- R05.8 Antes de gravar, o sistema deve substituir CPFs válidos (com dígitos verificadores corretos, formatados ou não) por `[CPF]`. Opcionalmente, e-mails e telefones de pessoa física. CNPJ não deve ser mascarado.
- R05.9 O sistema deve comparar o texto próprio com o `txt` da fonte numa amostra de 20 edições e reportar diferenças de ordem de leitura. O resultado alimenta o ADR 0008. (Em aberto: a DIONET não oferece texto da fonte; falta decidir a linha de base, por exemplo a versão HTML do DOweb, ADR 0010.)
- R05.10 O CLI deve ser `pipeline ingest --municipio ID --desde AAAA-MM-DD [--limite N] [--reprocessar]` (Typer).
- R05.11 O sistema deve emitir uma linha de log JSON por edição com método, número de páginas, qualidade e duração.
- R05.12 Uma falha em uma edição não deve abortar a execução. O sistema deve registrar o erro e seguir, e sair com código diferente de zero se mais de 20% das edições falharem.
- R05.13 Os PDFs baixados devem ficar em `data/pdfs/` (fora do git, descartáveis).
- R05.14 Uma execução diária incremental de 5 a 10 municípios deve caber em 30 minutos no runner do Actions (meta), excluindo a carga inicial.

## Licitações do PNCP (ADR 0010)

- R05.16 O sistema deve ingerir as contratações publicadas no PNCP (`pncp.gov.br/api/consulta`) para os municípios de `config/municipios.yml`, de forma idempotente e com o mesmo cliente HTTP. (Em aberto antes de codar: como esses registros, que já vêm estruturados e não são edições em PDF, entram no warehouse e no índice.)

## Fonte portuguesa (opcional, marco M4)

- R05.15 Quando a fonte for o Diário da República, o sistema deve preferir acesso estruturado por ato se existir (verifique o que o portal oferece), mapear os tipos para `TipoAto`, usar `municipio_id='PT'` e `moeda='EUR'`. Se o acesso for estruturado, segmentação e OCR não se aplicam e o adaptador pula as etapas de PDF. O mapeamento de tipos vai para um ADR.

## Critérios de aceitação

- Uma carga completa de um município roda duas vezes sem criar duplicatas e a segunda execução termina em segundos.
- Teste de mascaramento: CPFs válidos, inválidos, formatados e sem formatação, com e sem ruído de OCR.
- Em pelo menos 5 PDFs de fixture com duas colunas, a ordem de leitura está correta.
- `qualidade_texto` separa visivelmente edições de OCR ruim de edições nativas (histograma no ADR 0008).
- Relatório da comparação com o texto da fonte, em 20 edições.

## Testes

Unitários: mascaramento, agrupamento de colunas, cálculo de qualidade. Fixtures: PDFs reais pequenos (nativo, escaneado, duas colunas) em `tests/fixtures/pdfs/`. Integração (`@pytest.mark.integration`): cada adaptador contra a fonte real, com poucas requisições.

## Tarefas

- [?] Protocol `FonteDiarios` e seleção do adaptador por município
- [?] `config/municipios.yml` e carregador (Rio de Janeiro, São José dos Campos, Petrópolis, Corumbá e Jaru configurados e conferidos com ingestão real)
- [?] Download com hash e idempotência
- [x] Extração nativa com ordenação por colunas
- [~] Detecção de escaneado e OCR (pronto e com teste de integração; o OCR real ainda não rodou em nenhuma máquina com Tesseract)
- [x] Vocabulário e métrica de qualidade
- [x] Mascaramento de CPF e testes
- [x] Gravação em `edicoes` e `paginas`
- [x] CLI `pipeline ingest` com logs JSON
- [?] Cliente HTTP comum e adaptador `Dionet` (Rio de Janeiro, São José dos Campos, Corumbá e Jaru), com ADR 0010
- [ ] Adaptador do diário de São Paulo (falta decidir como ingerir o D.O. em HTML do SEI ePubli, sem PDF por edição)
- [?] Adaptador do diário de Petrópolis
- [ ] (Opcional) Serra (ES) na DIONET do portal do estado, com suporte a `?subtheme=`
- [ ] Decidir como as contratações do PNCP entram no warehouse e escrever o adaptador (R05.16)
- [ ] Comparação com o `txt` da fonte e ADR 0008 (falta decidir a linha de base para fontes sem `txt`; incluir o caso do suplemento do Rio de 1.050 páginas de placas e autos de infração, com texto nativo correto e `qualidade_texto` 0,56)
- [x] ADR 0006 (mascaramento de dados pessoais; é decisão técnica, não parecer jurídico)
- [ ] (Opcional) adaptador do Diário da República
