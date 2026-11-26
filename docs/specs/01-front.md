# 01. Front

Status: 🟨 parcial (15/22 feitas, 14 aguardando aprovação, 6 parciais)
Depende de: 00 (contrato e mocks), 02 (API real)
Bloqueia: 09 (deploy do front)

## Objetivo

Interface de busca sobre os atos, que também mostra como a busca funciona (posições por retriever, latência por estágio) e os resultados da avaliação. O front deve ser útil para quem procura um ato e convincente para quem avalia o projeto.

## Escopo

Dentro: quatro telas, estado na URL, tratamento de cold start, acessibilidade, testes.
Fora: contas de usuário, cadastro de alertas por pessoa, internacionalização além de pt-BR.

## Telas

| Rota | Conteúdo |
|------|----------|
| `/` | Busca, filtros e resultados. Estado todo na URL. |
| `/ato/:id` | Texto completo do ato, campos extraídos lado a lado, metadados da edição, link para o PDF. |
| `/alertas` | Temas monitorados, link para cada canal do Telegram e os últimos atos que casaram. |
| `/avaliacao` | Tabela de ablação e gráfico de barras, com a metodologia e as limitações. |

## Decisões de design

- **React, Vite, TypeScript estrito, TanStack Query, react-router.** CSS Modules com variáveis CSS. Sem biblioteca de componentes pesada, para manter o bundle pequeno.
- **Cliente gerado.** `openapi-typescript` gera `schema.d.ts` e `openapi-fetch` faz as chamadas. Nenhum tipo de resposta escrito à mão.
- **Busca como função da URL.** Parâmetros: `q`, `mun` (repetível), `tipo` (repetível), `de`, `ate`, `modo`, `rerank`. Uma URL reproduz a mesma busca, o que também vira link compartilhável.
- **Cold start como parte do design.** O backend gratuito dorme. O front dispara `GET /health` ao carregar para acordá-lo enquanto a pessoa digita, e mostra um estado de espera honesto se a resposta demorar.
- **Modo avançado recolhido.** Mostra modo de busca, rerank e o debug da API. É a demonstração visual da busca híbrida: para cada resultado, a posição no BM25 e no vetorial.
- **React 19.3 ou mais novo.** É a primeira versão estável com `<ViewTransition>` e `addTransitionType`, o que dispensa biblioteca de animação.

## Direção visual

Protótipo de referência das quatro telas e dos tokens: <https://claude.ai/artifact/EPEm9uuGRiv5rNPv49xcY3>. Ele usa dados de exemplo. Nenhum número dele vale como resultado.

- **Fidelidade.** O front segue o layout do protótipo: cabeçalho com status da API, busca em coluna única com o formulário num cartão (campo, chips de tipo, município com chips removíveis, datas, botão do modo avançado), painel "Como esta busca foi feita", cartões de resultado e os estados de espera, vazio e 429. A tela de ato não está no protótipo e usa a mesma linguagem visual.
- **Tom.** Ferramenta cívica e técnica: fundo neutro frio, um único acento azul, sem gradientes nem ilustrações. A informação técnica (scores, latências, ids) aparece em fonte monoespaçada para separá-la do conteúdo do ato.
- **Tipografia.** Space Grotesk nos títulos, Inter na interface e no texto, JetBrains Mono nos dados. Só os pesos usados (Inter 400/500/600, Space Grotesk 600/700, Mono 400/500), subconjunto latin, `font-display: swap`.
- **Tokens.** Variáveis CSS em `frontend/src/estilos/tokens.css`, com um bloco para o tema claro e outro para o escuro (`prefers-color-scheme`). Componentes usam só tokens, nunca hex.

| Token | Claro | Escuro | Uso |
|-------|-------|--------|-----|
| `--bg` | `#F6F7F9` | `#0B1018` | fundo da página |
| `--surface` / `--surface-2` | `#FFFFFF` / `#EEF1F5` | `#121925` / `#1A2332` | cartões / controles e trilhos |
| `--border` | `#DCE1E8` | `#2A3546` | bordas |
| `--ink` / `--muted` | `#0E1624` / `#465263` | `#E8EDF4` / `#A9B4C4` | texto principal / secundário (AA nos dois fundos) |
| `--accent` / `--accent-soft` | `#2348C9` / `#E7EDFC` | `#8EAEFF` / `#1C2A4A` | links, botão primário / estado ativo |
| `--mark` | `#FFE38A` | `#6B5410` | destaque do snippet |
| `--bm25` / `--vetorial` | `#C2560F` / `#2F5FD8` | `#D06A22` / `#6B8FF0` | identidade dos retrievers |
| `--accent-ink` | `#FFFFFF` | `#0B1018` | texto sobre o acento (botão primário) |
| `--mark-ink` | `#1A1400` | `#FFF3C4` | texto do destaque do snippet |
| `--barra` / `--trilho` | `#2F5FD8` / `#E4E8EE` | `#6B8FF0` / `#1F2937` | barras de latência e de métrica / fundo delas |
| `--aviso` / `--aviso-borda` | `#FFF4E5` / `#F0C48A` | `#2A1E0E` / `#6B4A1E` | erro 429 e notas |
| `--ok` / `--pendente` | `#0F766E` / `#D97706` | `#2DD4BF` / `#F59E0B` | status da API no cabeçalho |
| `--foco` | `#5B84FF` | `#5B84FF` | anel de foco (`:focus-visible`) |

O escuro vale com `data-tema="escuro"` no `<html>` ou, sem escolha, por `prefers-color-scheme: dark`. O protótipo abre no tema claro.

- **Cores dos retrievers.** O par laranja e azul passou no validador de paleta (faixa de luminância, separação para daltonismo acima de ΔE 25, contraste de 3:1) nos dois temas. Além da cor, os marcadores diferem na forma (quadrado para BM25, círculo para vetorial) e sempre têm rótulo em texto.
- **Gráfico da avaliação.** Barras horizontais de uma só cor com bigodes de IC 95%, rótulo de valor direto e escala a partir de zero. Por ser uma série só, não tem legenda. A tabela de ablação serve de versão em texto. Feito em CSS ou SVG à mão, sem biblioteca de gráficos.

## Arquitetura de componentes

- **Estado da busca em um provider.** `BuscaProvider` é o único lugar que sabe que o estado mora na URL. Ele expõe a interface `{ estado, acoes, meta }` (`estado`: parâmetros; `acoes`: `definirConsulta`, `alternarTipo`, `definirPeriodo`, `limpar`; `meta`: `consultaPendente`, `debounceAtivo`). Os componentes de filtro consomem a interface e não chamam `useSearchParams` diretamente. Isso permite testar filtros com um provider em memória.
- **Resultado como componente composto.** `Resultado.Raiz`, `.Meta`, `.Titulo`, `.Snippet`, `.Campos`, `.Scores` e `.Links`. O modo avançado inclui `.Scores` por composição, sem props booleanas como `mostrarScores`.
- **Variantes explícitas para campos extraídos.** `CamposExtraidos` é uma união discriminada por `tipo` (spec 06). Cada tipo tem seu componente (`CamposLicitacao`, `CamposContrato`), escolhido por um `switch` exaustivo verificado pelo `tsc`. Não há um componente genérico cheio de condicionais.
- **Sem arquivos barril.** Importações diretas do módulo (`./resultado/Snippet`), para o tree-shaking funcionar e os testes carregarem menos.
- **Sem `forwardRef`.** No React 19, `ref` é uma prop comum e `use(Contexto)` substitui `useContext`.

## Performance

- **Divisão por rota.** Só `/` entra no bundle inicial. `/ato/:id`, `/alertas` e `/avaliacao` são carregadas com `React.lazy` e `Suspense`, cada uma com fallback de esqueleto do mesmo tamanho para não deslocar o layout.
- **Pré-carregamento por intenção.** No `pointerenter` e no `focus` do título de um resultado, o front dispara `queryClient.prefetchQuery` do ato e o `import()` da rota `/ato/:id`. Assim o clique costuma abrir com os dados já em cache.
- **Cache alinhado à API.** O `staleTime` de cada query segue o `Cache-Control` da spec 02: 60 s para `/search` e `/atos/{id}`, 5 min para `/municipios`, `/alertas/temas` e `/eval/summary`. Na busca, `placeholderData: keepPreviousData` mantém a lista anterior visível (com opacidade reduzida e `aria-busy`) enquanto a nova chega.
- **Formatadores criados uma vez.** As instâncias de `Intl.NumberFormat` e `Intl.DateTimeFormat` ficam no escopo do módulo, guardadas num `Map` por moeda. Nada de criar formatador dentro do render.
- **Entrada barata por tecla.** O campo de busca é não controlado. O debounce de 300 ms (R01.7) atualiza a URL dentro de `startTransition`, para que a digitação nunca espere a renderização dos resultados.
- **Lista leve.** Cada item da lista usa `content-visibility: auto` com `contain-intrinsic-size`. Com no máximo 20 resultados, não há virtualização.
- **Transições nativas.** O título do resultado e o título do ato compartilham um `<ViewTransition name>` (lista para detalhe, com `nav-forward` e `nav-back`). A revelação de dados do `Suspense` usa fade. Com `prefers-reduced-motion`, nada se move. Navegadores sem suporte simplesmente não animam.
- **Fontes.** `preconnect` para o domínio das fontes e `preload` só da Inter 400. As demais carregam depois.

## Requisitos

- R01.1 O estado da busca deve viver na URL. Quando uma URL com parâmetros for aberta, o sistema deve executar a mesma busca e preencher os controles.
- R01.2 Quando o app carregar, o sistema deve chamar `GET /health` em segundo plano.
- R01.3 Se qualquer chamada passar de 3 s sem resposta, então o sistema deve exibir o estado "servidor acordando" com explicação e tempo decorrido, e repetir com backoff por até 90 s antes de mostrar erro.
- R01.4 Cada resultado deve mostrar tipo, município e UF, data, título, snippet com destaque, campos extraídos pertinentes ao tipo e o link "ver no PDF original" (`url_pdf`, nova aba, `rel="noopener noreferrer"`).
- R01.5 O snippet deve ser renderizado a partir de `TrechoSnippet[]` como elementos React. O front não deve usar `dangerouslySetInnerHTML`.
- R01.6 Valores devem ser formatados com `Intl.NumberFormat` usando o campo `moeda`, e datas com `Intl.DateTimeFormat` em pt-BR.
- R01.7 A digitação deve ter debounce de 300 ms, e a requisição anterior deve ser cancelada com `AbortSignal` quando uma nova começar.
- R01.8 O modo avançado deve expor `modo`, `rerank` e `debug`, e mostrar a latência por estágio e as posições BM25 e vetorial de cada resultado.
- R01.9 Estados vazio e de erro devem ter texto útil: sem resultados sugere remover filtros e reformular; erro 429 pede para aguardar `Retry-After`; erro de rede oferece tentar de novo.
- R01.10 A tela de ato deve mostrar o texto completo, os campos extraídos ao lado do texto, os metadados da edição e o link do PDF na página correta.
- R01.11 A tela de alertas deve listar os temas de `GET /alertas/temas`, com o link do canal e os atos recentes.
- R01.12 A tela de avaliação deve mostrar a tabela de `GET /eval/summary` com intervalos de confiança, um gráfico de barras de recall@10 por configuração e uma nota de metodologia que declare que o golden set é parcialmente sintético.
- R01.13 O front deve ser operável só por teclado, ter rótulos em todos os controles, mover o foco para a região de resultados após cada busca, ter contraste AA e respeitar `prefers-reduced-motion`. Os testes devem rodar axe.
- R01.14 O front deve respeitar `prefers-color-scheme` (claro e escuro) e permitir fixar o tema claro ou escuro num seletor do cabeçalho, com a escolha guardada no navegador e aplicada antes da primeira pintura. Sem escolha, vale o tema do sistema.
- R01.15 O bundle inicial deve ter no máximo 200 kB gzip (meta).
- R01.16 O front deve ler a URL da API de `VITE_API_URL`.
- R01.17 As rotas `/ato/:id`, `/alertas` e `/avaliacao` devem ser carregadas sob demanda (`React.lazy`) e ficar fora do bundle inicial. O relatório do build deve mostrar isso.
- R01.18 Quando o ponteiro entrar ou o foco chegar no título de um resultado, o sistema deve pré-carregar os dados do ato e o código da rota `/ato/:id`.
- R01.19 O `staleTime` de cada query deve seguir o `Cache-Control` do endpoint correspondente (R02.9). Enquanto uma nova busca carrega, a lista anterior deve continuar visível e marcada com `aria-busy="true"`.
- R01.20 As cores devem vir só dos tokens de `frontend/src/estilos/tokens.css`. Uma regra de lint (stylelint ou teste próprio) deve falhar se aparecer cor literal em CSS Module.
- R01.21 Os marcadores de BM25 e vetorial devem diferir em cor e forma e sempre ter rótulo em texto. A identidade do retriever nunca depende só da cor.
- R01.22 A navegação de um resultado para o ato e a volta devem usar `<ViewTransition>` com elemento compartilhado no título. Com `prefers-reduced-motion: reduce`, não deve haver animação.
- R01.23 Os formatadores `Intl` devem ser instanciados no escopo do módulo e reaproveitados (teste: o construtor é chamado uma vez por moeda).
- R01.24 O LCP da tela `/` deve ficar em no máximo 2,5 s e o CLS em no máximo 0,1, medidos com Lighthouse em perfil móvel contra o mock (meta).

## Critérios de aceitação

- Contra o mock (MSW com os exemplos de `contract/exemplos/`), as quatro telas funcionam e os testes passam sem backend.
- Contra a API real (spec 02), a busca, o filtro e a abertura de um ato funcionam de ponta a ponta.
- Com o backend parado, o estado de espera aparece em até 3 s e o erro final em até 90 s.
- axe sem violações sérias nas quatro telas.
- `tsc` sem erros e sem `any` explícito.

## Demonstração local

`make web-mock` (ou `npm run dev:mock` em `frontend/`) sobe o front em <http://localhost:5173> com a API simulada pelo MSW, sem backend. Os dados são só os de `contract/exemplos/`: a busca filtra os resultados de exemplo por termo, tipo, município e período, e a tela de ato funciona para os três resultados. Duas consultas especiais mostram os estados: `lento` demora 5 s (servidor acordando) e `erro429` responde limite de taxa.

## Testes

Vitest para formatadores e leitura e escrita do estado da URL. Testing Library para os componentes de resultado, filtros e estados de erro. MSW para integração. Playwright com um smoke test: buscar, abrir um resultado, abrir o ato, voltar mantendo a busca.

## Tarefas

- [?] Esqueleto, rotas e cliente gerado do OpenAPI
- [x] Mocks MSW alimentados por `contract/exemplos/` (spec 00)
- [?] Estado da busca na URL (`lerEstado` e `escreverEstado` em `busca/estadoUrl.ts`, usados pelo `UrlBuscaProvider`) com testes
- [~] Barra de busca, filtros e debounce com cancelamento (pronto; o cancelamento vem do `signal` do TanStack Query passado ao `openapi-fetch`, mas falta o teste que o prove)
- [?] Componente de resultado com snippet, chips e campos extraídos
- [~] Hook `useBackendWake` e o estado "servidor acordando" (pronto e testado o `GET /health` ao carregar; falta teste do aviso aos 3 s e do erro aos 90 s)
- [?] Tela de ato
- [?] Modo avançado com debug e posições por retriever
- [?] Tela de alertas
- [?] Tela de avaliação (tabela e gráfico)
- [?] Estados vazio e de erro
- [~] Acessibilidade e testes com axe (rótulos, link para pular ao conteúdo, foco nos resultados após buscar e marcadores com texto prontos; falta o axe)
- [?] Tema claro e escuro
- [?] Smoke test no Playwright
- [?] Medir o bundle e registrar o número (107 kB gzip, em `docs/medidas.md`)
- [?] Tokens em `tokens.css` (claro e escuro) e regra de lint contra cor literal (teste `estilos/cores.test.ts`)
- [?] `BuscaProvider` com interface `{ estado, acoes, meta }` e provider em memória para testes
- [?] `Resultado` composto e `CamposLicitacao` / `CamposContrato` com `switch` exaustivo
- [~] Rotas sob demanda e pré-carregamento por intenção (prontos, e o build mostra as rotas fora do bundle inicial; falta teste do pré-carregamento, R01.18)
- [~] `staleTime` por endpoint e `keepPreviousData` na busca (prontos; falta teste do R01.19)
- [~] View transitions lista para ato, com variante sem movimento (prontas; falta teste do R01.22)
- [ ] Medir LCP e CLS com Lighthouse e registrar em `docs/medidas.md`
