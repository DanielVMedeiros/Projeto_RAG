import type { TipoAto } from "./busca/estadoUrl";

// Formatadores criados uma vez, no escopo do módulo (R01.6, R01.23).
const moedas = new Map<string, Intl.NumberFormat>();
const dataLonga = new Intl.DateTimeFormat("pt-BR", { dateStyle: "long", timeZone: "UTC" });
const dataAbreviada = new Intl.DateTimeFormat("pt-BR", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const duasCasas = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const quatroCasas = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 4, maximumFractionDigits: 4 });
const decimal = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
const percentual = new Intl.NumberFormat("pt-BR", { style: "percent", maximumFractionDigits: 1 });
const inteiro = new Intl.NumberFormat("pt-BR");

/** Valor monetário a partir de centavos, na moeda indicada pelo campo `moeda`. */
export function formatarMoeda(centavos: number, moeda: string): string {
  let formatador = moedas.get(moeda);
  if (formatador === undefined) {
    formatador = new Intl.NumberFormat("pt-BR", { style: "currency", currency: moeda });
    moedas.set(moeda, formatador);
  }
  return formatador.format(centavos / 100);
}

/** Data ISO (AAAA-MM-DD) por extenso. A data é civil, então é lida em UTC. */
export function formatarData(iso: string): string {
  return dataLonga.format(new Date(`${iso.slice(0, 10)}T00:00:00Z`));
}

/** "12 nov. 2026": dia, mês abreviado e ano, sem os "de". */
export function formatarDataCurta(iso: string): string {
  return dataAbreviada
    .formatToParts(new Date(`${iso.slice(0, 10)}T00:00:00Z`))
    .filter((p) => p.type !== "literal")
    .map((p) => p.value)
    .join(" ");
}

/** Métricas de 0 a 1 com duas casas: "0,81". */
export function formatarMetrica(valor: number): string {
  return duasCasas.format(valor);
}

export function formatarScore(valor: number): string {
  return quatroCasas.format(valor);
}

/** "Natal – RN". */
export function formatarMunicipio(municipio: { nome: string; uf?: string | null }): string {
  return municipio.uf ? `${municipio.nome} – ${municipio.uf}` : municipio.nome;
}

export function formatarMs(ms: number): string {
  return `${decimal.format(ms)} ms`;
}

export function formatarPercentual(fracao: number): string {
  return percentual.format(fracao);
}

export function formatarInteiro(n: number): string {
  return inteiro.format(n);
}

export const ROTULO_TIPO: Record<TipoAto, string> = {
  licitacao: "Licitação",
  contrato: "Contrato",
  portaria: "Portaria",
  decreto: "Decreto",
  outro: "Outro",
};

/** CNPJ com máscara (14 dígitos). Outro formato volta como veio. */
export function formatarCnpj(cnpj: string): string {
  const d = cnpj.replace(/\D/g, "");
  if (d.length !== 14) return cnpj;
  return `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}`;
}
