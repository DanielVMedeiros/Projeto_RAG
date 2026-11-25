import { http, HttpResponse } from "msw";
import { API_URL } from "../api/cliente";
import type { components } from "../api/schema";
// Os mocks usam SOMENTE os exemplos de contract/exemplos/, validados contra Pydantic no core (R00.6).
import alertasTemasJson from "../../../contract/exemplos/alertas_temas.json";
import atoDetalheJson from "../../../contract/exemplos/ato_detalhe.json";
import erroApiJson from "../../../contract/exemplos/erro_api.json";
import municipiosJson from "../../../contract/exemplos/municipios.json";
import respostaBuscaJson from "../../../contract/exemplos/resposta_busca.json";
import resumoAvaliacaoJson from "../../../contract/exemplos/resumo_avaliacao.json";
import saudeJson from "../../../contract/exemplos/saude.json";

type Schemas = components["schemas"];

/**
 * Converte um JSON importado no tipo do schema gerado.
 *
 * O TypeScript infere `string` para literais de JSON, então `satisfies` não aceita
 * enums e uniões literais. A garantia de forma vem do teste Pydantic do core (R00.6),
 * que valida estes mesmos arquivos; aqui só se fixa o tipo, sem `any`.
 */
function exemplo<K extends keyof Schemas>(_schema: K, dado: unknown): Schemas[K] {
  return dado as Schemas[K];
}

function lista<K extends keyof Schemas>(schema: K, dado: unknown[]): Schemas[K][] {
  return dado.map((item) => exemplo(schema, item));
}

export const exemplos = {
  respostaBusca: exemplo("RespostaBusca", respostaBuscaJson),
  atoDetalhe: exemplo("AtoDetalhe", atoDetalheJson),
  municipios: lista("MunicipioCobertura", municipiosJson),
  alertasTemas: lista("TemaAlerta", alertasTemasJson),
  resumoAvaliacao: exemplo("ResumoAvaliacao", resumoAvaliacaoJson),
  saude: exemplo("Saude", saudeJson),
  erroApi: exemplo("ErroAPI", erroApiJson),
} as const;

const url = (caminho: string): string => `${API_URL}${caminho}`;

export const handlers = [
  http.get(url("/search"), () => HttpResponse.json(exemplos.respostaBusca)),
  http.get(url("/atos/:id"), ({ params }) =>
    params.id === exemplos.atoDetalhe.ato_id
      ? HttpResponse.json(exemplos.atoDetalhe)
      : HttpResponse.json(exemplos.erroApi, { status: 404 }),
  ),
  http.get(url("/municipios"), () => HttpResponse.json(exemplos.municipios)),
  http.get(url("/alertas/temas"), () => HttpResponse.json(exemplos.alertasTemas)),
  http.get(url("/eval/summary"), () => HttpResponse.json(exemplos.resumoAvaliacao)),
  http.get(url("/health"), () => HttpResponse.json(exemplos.saude)),
];
