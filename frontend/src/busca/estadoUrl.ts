import type { components, operations } from "../api/schema";

export type TipoAto = components["schemas"]["TipoAto"];
export type ModoBusca = components["schemas"]["ModoBusca"];
type ParametrosBusca = operations["buscar"]["parameters"]["query"];

export const TIPOS: readonly TipoAto[] = ["licitacao", "contrato", "portaria", "decreto", "outro"];
export const MODOS: readonly ModoBusca[] = ["hibrido", "bm25", "vetorial"];
export const MODO_PADRAO: ModoBusca = "hibrido";

/** Estado da busca (R01.1). Mora na URL: `q`, `mun`, `tipo`, `de`, `ate`, `modo`, `rerank`. */
export interface EstadoBusca {
  q: string;
  municipios: string[];
  tipos: TipoAto[];
  de: string | null;
  ate: string | null;
  modo: ModoBusca;
  rerank: boolean;
}

export const ESTADO_VAZIO: EstadoBusca = {
  q: "",
  municipios: [],
  tipos: [],
  de: null,
  ate: null,
  modo: MODO_PADRAO,
  rerank: false,
};

const DATA_ISO = /^\d{4}-\d{2}-\d{2}$/;

function ehTipo(valor: string): valor is TipoAto {
  return (TIPOS as readonly string[]).includes(valor);
}

function ehModo(valor: string): valor is ModoBusca {
  return (MODOS as readonly string[]).includes(valor);
}

function unicos<T>(valores: T[]): T[] {
  return [...new Set(valores)];
}

function data(valor: string | null): string | null {
  return valor !== null && DATA_ISO.test(valor) ? valor : null;
}

/** Lê o estado de uma URL. Valores inválidos são ignorados, nunca propagados. */
export function lerEstado(params: URLSearchParams): EstadoBusca {
  const modo = params.get("modo") ?? "";
  return {
    q: (params.get("q") ?? "").trim(),
    municipios: unicos(params.getAll("mun").filter((m) => /^\d{7}$/.test(m))),
    tipos: unicos(params.getAll("tipo").filter(ehTipo)),
    de: data(params.get("de")),
    ate: data(params.get("ate")),
    modo: ehModo(modo) ? modo : MODO_PADRAO,
    rerank: params.get("rerank") === "1",
  };
}

/** Escreve o estado como URL. Valores padrão ficam de fora, para a URL ficar curta. */
export function escreverEstado(estado: EstadoBusca): URLSearchParams {
  const params = new URLSearchParams();
  if (estado.q) params.set("q", estado.q);
  for (const m of estado.municipios) params.append("mun", m);
  for (const t of estado.tipos) params.append("tipo", t);
  if (estado.de) params.set("de", estado.de);
  if (estado.ate) params.set("ate", estado.ate);
  if (estado.modo !== MODO_PADRAO) params.set("modo", estado.modo);
  if (estado.rerank) params.set("rerank", "1");
  return params;
}

/** Traduz o estado para os parâmetros de `GET /search`. */
export function paraParametrosBusca(estado: EstadoBusca, debug: boolean): ParametrosBusca {
  const params: ParametrosBusca = { q: estado.q, modo: estado.modo, rerank: estado.rerank };
  if (estado.municipios.length > 0) params.municipio_id = estado.municipios;
  if (estado.tipos.length > 0) params.tipo = estado.tipos;
  if (estado.de) params.data_inicio = estado.de;
  if (estado.ate) params.data_fim = estado.ate;
  if (debug) params.debug = true;
  return params;
}
