import createClient from "openapi-fetch";
import type { paths } from "./schema";

/** URL base da API, lida de VITE_API_URL (R01.16). Em desenvolvimento cai na API local. */
export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

/**
 * Cliente tipado pelo OpenAPI gerado. Nenhum tipo de resposta é escrito à mão.
 *
 * O `fetch` é resolvido a cada chamada: o openapi-fetch guardaria a referência de
 * `globalThis.fetch` na criação, antes de o MSW (testes e modo mock) instalar a interceptação.
 */
export const cliente = createClient<paths>({
  baseUrl: API_URL,
  fetch: (requisicao) => globalThis.fetch(requisicao),
});
