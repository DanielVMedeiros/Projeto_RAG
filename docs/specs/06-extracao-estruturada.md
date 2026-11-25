# 06. Extração estruturada

Status: 🟨 parcial (0/10 feitas, 1 parcial)
Depende de: 00, 04
Bloqueia: 08 (campos nos alertas), 03 (campos na hidratação)

## Objetivo

Extrair campos estruturados de atos de licitação e de contrato (modalidade, objeto, valor, contratado, vigência) com um LLM, validar tudo com Pydantic e medir a acurácia por campo contra uma amostra anotada à mão.

## Escopo

Dentro: schemas, prompt versionado, extratores (API gratuita e modelo local), validação, cache, limite de taxa, avaliação de extração.
Fora: segmentação (spec 04) e qualquer tipo de ato além de `licitacao` e `contrato`.

## Schemas (`backend/core/diarios_core/schemas/atos.py`)

```python
from datetime import date
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field

class CamposLicitacao(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo: Literal["licitacao"] = "licitacao"
    moeda: Literal["BRL", "EUR"] = "BRL"
    modalidade: Literal[
        "pregao_eletronico", "pregao_presencial", "concorrencia", "tomada_de_precos",
        "convite", "dispensa", "inexigibilidade", "chamamento_publico", "outra",
    ] | None = None
    situacao: Literal["aviso", "resultado", "homologacao", "revogacao", "outra"] | None = None
    numero_processo: str | None = None
    objeto: str | None = None
    orgao: str | None = None
    valor_estimado_centavos: int | None = None
    data_abertura: date | None = None

class CamposContrato(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo: Literal["contrato"] = "contrato"
    moeda: Literal["BRL", "EUR"] = "BRL"
    eh_aditivo: bool = False
    numero_contrato: str | None = None
    contratado_nome: str | None = None
    contratado_cnpj: str | None = None      # 14 dígitos, sem pontuação, dígitos verificadores válidos
    objeto: str | None = None
    valor_centavos: int | None = None
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None

CamposExtraidos = Annotated[CamposLicitacao | CamposContrato, Field(discriminator="tipo")]
```

## Decisões de design

- **Tudo opcional, exceto `tipo` e `moeda`.** Um campo ausente no ato deve ser `null`. Isso é o que permite medir alucinação: previsto não nulo quando o gabarito é nulo.
- **Dinheiro em centavos inteiros.** O modelo devolve o número já em centavos, e o validador rejeita valores absurdos.
- **Duas implementações de extrator.** A API gratuita dá qualidade e velocidade com limite de taxa. O modelo local via Ollama dá custo zero sem limite, mas costuma errar mais em campos difíceis. Comparar as duas no mesmo gabarito é conteúdo de portfólio.
- **Nome do modelo por configuração.** Modelos e planos gratuitos mudam. Nenhum nome de modelo fixo no código.
- **Validação como parte do contrato.** Dígito verificador de CNPJ, datas plausíveis e vigência coerente funcionam como segunda opinião sobre a saída do LLM. Quando a validação falha, o erro volta para o modelo numa nova tentativa.

## Requisitos

- R06.1 Os schemas devem seguir o bloco acima, com `extra="forbid"` e a união discriminada por `tipo`.
- R06.2 Os validadores devem exigir: CNPJ com 14 dígitos e dígitos verificadores corretos (normalizado sem pontuação); valores em centavos, inteiros, de 0 até menos de 10^13; datas dentro de 5 anos para mais ou para menos da data da edição; `vigencia_fim >= vigencia_inicio`.
- R06.3 O prompt deve ser versionado em `backend/pipeline/extracao/prompts/vN.md`, instruir explicitamente que campos ausentes sejam `null` e que nada seja inventado, e trazer 2 exemplos por tipo tirados de fixtures.
- R06.4 `ExtratorLLM` deve ser um Protocol com as implementações `Gemini` e `Ollama`, usando saída estruturada com o JSON Schema gerado do Pydantic. Provedor e modelo devem vir de `EXTRACTION_PROVIDER` e `EXTRACTION_MODEL`.
- R06.5 Quando a validação falhar, o sistema deve repetir até 2 vezes, incluindo a mensagem de erro de validação no prompt. Esgotadas as tentativas, `extracao_status='invalida'` e `campos_json` nulo.
- R06.6 O sistema deve manter cache em `extracoes_cache`, chaveado por (sha256 do texto, provedor, modelo, versão do prompt). Acerto de cache não deve chamar o provedor.
- R06.7 O sistema deve limitar a taxa com token bucket (`EXTRACTION_RPM`), respeitar `Retry-After` em 429 e parar com sucesso ao atingir `EXTRACTION_MAX_CALLS_PER_RUN`, deixando o restante como `pendente`.
- R06.8 Somente atos `licitacao` e `contrato` devem ser enviados. Os demais ficam `nao_aplicavel`.
- R06.9 O texto enviado deve ser o do ato inteiro (já mascarado), truncado em `EXTRACTION_MAX_TOKENS` mantendo início e fim.
- R06.10 A extração só deve escrever `campos_json`, `extracao_status` e `versao_extracao` do ato processado.
- R06.11 A avaliação deve usar `data/eval/extracao_gold.jsonl` (60 a 100 atos anotados à mão, estratificados por município e tipo) e reportar por campo: acurácia exata normalizada (identificadores, valores, datas, enums), F1 de tokens (para `objeto`), taxa de alucinação, taxa de abstenção correta e taxa de validação na primeira tentativa. Também deve reportar chamadas por ato.
- R06.12 O relatório deve comparar a API gratuita e o modelo local no mesmo gabarito e com o mesmo prompt.

## Critérios de aceitação

- Relatório de acurácia por campo publicado em `data/eval/resultados/extracao.json` e resumido no README.
- Nenhum campo com taxa de alucinação acima de 10% sem uma nota explicando e uma regra de mitigação (meta).
- Reexecutar a extração sobre os mesmos atos com o cache cheio faz zero chamadas.
- Teste em que o provedor devolve JSON inválido duas vezes e uma terceira vez válido: o resultado final é aceito. Se falha três vezes: `invalida`.

## Testes

Unitários: validadores (CNPJ válido e inválido, datas fora da janela, centavos negativos). Extrator falso (`ExtratorFake`) para os testes de retry, cache e limite de taxa. Integração (`@pytest.mark.integration`): uma chamada real por provedor num ato de fixture.

## Tarefas

- [~] Schemas e validadores com testes (spec 00: schemas em `backend/core/diarios_core/schemas/atos.py`; faltam os validadores do R06.2)
- [ ] Protocol `ExtratorLLM` e `ExtratorFake`
- [ ] Extrator Gemini com saída estruturada e limite de taxa
- [ ] Extrator Ollama com saída estruturada
- [ ] Prompt v1 e exemplos
- [ ] Retry com mensagem de erro de validação
- [ ] Cache e teto de chamadas por execução
- [ ] CLI `pipeline extract`
- [ ] Anotar o gabarito de extração
- [ ] Script de avaliação por campo e comparação entre provedores
