# Exemplos do contrato

Respostas de exemplo da API, uma por tipo do contrato (`backend/core/diarios_core/contrato.py`).
Dados fictícios: nenhum número daqui vale como resultado.

- Validados pelo `core` em `backend/core/tests/test_exemplos_contrato.py` (R00.6).
- Servidos pelos mocks do front (MSW) em `frontend/src/mocks/handlers.ts`.

| Arquivo | Tipo | Rota |
|---------|------|------|
| `resposta_busca.json` | `RespostaBusca` | `GET /search` |
| `ato_detalhe.json` | `AtoDetalhe` | `GET /atos/{id}` |
| `municipios.json` | `list[MunicipioCobertura]` | `GET /municipios` |
| `alertas_temas.json` | `list[TemaAlerta]` | `GET /alertas/temas` |
| `resumo_avaliacao.json` | `ResumoAvaliacao` | `GET /eval/summary` |
| `saude.json` | `Saude` | `GET /health` |
| `erro_api.json` | `ErroAPI` | qualquer erro |
