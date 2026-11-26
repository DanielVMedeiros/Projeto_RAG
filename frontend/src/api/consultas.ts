import { queryOptions } from "@tanstack/react-query";
import type { EstadoBusca } from "../busca/estadoUrl";
import { paraParametrosBusca } from "../busca/estadoUrl";
import { cliente } from "./cliente";

/** Falha de chamada à API, com o que a tela precisa para explicar o erro (R01.9). */
export class ErroApi extends Error {
  readonly status: number;
  readonly retryAfterS: number | null;

  constructor(status: number, mensagem: string, retryAfter: string | null) {
    super(mensagem);
    this.name = "ErroApi";
    this.status = status;
    const segundos = retryAfter === null ? Number.NaN : Number(retryAfter);
    this.retryAfterS = Number.isFinite(segundos) ? segundos : null;
  }
}

interface RespostaCliente<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

function mensagemDe(erro: unknown): string {
  if (typeof erro === "object" && erro !== null && "mensagem" in erro) {
    const { mensagem } = erro;
    if (typeof mensagem === "string") return mensagem;
  }
  return "Resposta inesperada da API.";
}

/** Devolve os dados ou lança `ErroApi`. Erro de rede chega como `TypeError` do fetch. */
function dados<T>({ data, error, response }: RespostaCliente<T>): T {
  if (error !== undefined || data === undefined) {
    throw new ErroApi(response.status, mensagemDe(error), response.headers.get("Retry-After"));
  }
  return data;
}

// staleTime segue o Cache-Control de cada endpoint na spec 02 (R01.19).
const UM_MINUTO = 60_000;
const CINCO_MINUTOS = 5 * UM_MINUTO;

export function buscaQuery(estado: EstadoBusca, debug: boolean) {
  const query = paraParametrosBusca(estado, debug);
  return queryOptions({
    queryKey: ["search", query],
    queryFn: async ({ signal }) => dados(await cliente.GET("/search", { params: { query }, signal })),
    staleTime: UM_MINUTO,
    enabled: estado.q.length > 0,
  });
}

export function atoQuery(atoId: string) {
  return queryOptions({
    queryKey: ["ato", atoId],
    queryFn: async ({ signal }) =>
      dados(await cliente.GET("/atos/{ato_id}", { params: { path: { ato_id: atoId } }, signal })),
    staleTime: UM_MINUTO,
  });
}

export const municipiosQuery = queryOptions({
  queryKey: ["municipios"],
  queryFn: async ({ signal }) => dados(await cliente.GET("/municipios", { signal })),
  staleTime: CINCO_MINUTOS,
});

export const temasQuery = queryOptions({
  queryKey: ["alertas", "temas"],
  queryFn: async ({ signal }) => dados(await cliente.GET("/alertas/temas", { signal })),
  staleTime: CINCO_MINUTOS,
});

export const avaliacaoQuery = queryOptions({
  queryKey: ["eval", "summary"],
  queryFn: async ({ signal }) => dados(await cliente.GET("/eval/summary", { signal })),
  staleTime: CINCO_MINUTOS,
});

export async function obterSaude(signal: AbortSignal) {
  return dados(await cliente.GET("/health", { signal }));
}

export const saudeQuery = queryOptions({
  queryKey: ["health"],
  queryFn: ({ signal }) => obterSaude(signal),
  staleTime: UM_MINUTO,
});
