# Medidas

Números medidos, com data, comando e o que foi medido. Metas e orçamentos ficam nas specs 01, 02, 03 e 09; aqui só entra o que foi medido.

## Front (spec 01)

| Data | Medida | Valor | Meta | Como |
|------|--------|-------|------|------|
| 2026-11-26 | Bundle inicial (JS, gzip) | 106,6 kB (`index` 90,3 kB + chunk compartilhado 16,3 kB) | ≤ 200 kB (R01.15) | `npx vite build` em `frontend/`; soma dos arquivos que `dist/index.html` carrega |
| 2026-11-26 | CSS inicial (gzip) | 2,7 kB | | idem |
| 2026-11-26 | Rotas sob demanda (JS, gzip) | ato 1,3 kB, alertas 1,0 kB, avaliação 2,2 kB | fora do bundle inicial (R01.17) | idem, um arquivo por rota |

LCP e CLS (R01.24) ainda não foram medidos.
