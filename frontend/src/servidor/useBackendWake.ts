import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { obterSaude, saudeQuery } from "../api/consultas";
import type { components } from "../api/schema";

export const LIMIAR_ESPERA_MS = 3_000; // R01.3
export const PRAZO_MAXIMO_MS = 90_000; // R01.3
const TIMEOUT_TENTATIVA_MS = 10_000;

/** Segundos desde que `ativo` ficou verdadeiro, atualizados a cada segundo; 0 se inativo. */
export function useTempoDecorrido(ativo: boolean): number {
  const [segundos, setSegundos] = useState(0);
  useEffect(() => {
    if (!ativo) return;
    const inicio = Date.now();
    const id = setInterval(() => {
      setSegundos(Math.floor((Date.now() - inicio) / 1000));
    }, 1000);
    return () => {
      clearInterval(id);
      setSegundos(0);
    };
  }, [ativo]);
  return ativo ? segundos : 0;
}

/** Espera entre tentativas: 1, 2, 4, 8 s, com teto de 10 s. */
export function esperaTentativa(tentativa: number): number {
  return Math.min(1000 * 2 ** tentativa, 10_000);
}

export type EstadoServidor = "verificando" | "acordando" | "pronto" | "indisponivel";

/**
 * Acorda o backend ao carregar o app (R01.2). O plano gratuito dorme, então a primeira
 * resposta pode demorar: depois de 3 s o estado vira "acordando", e as tentativas
 * seguem com backoff por até 90 s antes de virar "indisponivel" (R01.3).
 */
export function useBackendWake(): {
  estado: EstadoServidor;
  segundos: number;
  saude: components["schemas"]["Saude"] | undefined;
} {
  // Marcado na primeira tentativa (fora do render, que deve ser puro).
  const inicio = useRef<number | null>(null);
  const consulta = useQuery({
    ...saudeQuery,
    queryFn: ({ signal }) => {
      inicio.current ??= Date.now();
      return obterSaude(AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_TENTATIVA_MS)]));
    },
    retry: () => Date.now() - (inicio.current ?? Date.now()) < PRAZO_MAXIMO_MS,
    retryDelay: esperaTentativa,
  });
  const segundos = useTempoDecorrido(consulta.isPending);

  let estado: EstadoServidor;
  if (consulta.isSuccess) estado = "pronto";
  else if (consulta.isError) estado = "indisponivel";
  else estado = segundos * 1000 >= LIMIAR_ESPERA_MS ? "acordando" : "verificando";
  return { estado, segundos, saude: consulta.data };
}
