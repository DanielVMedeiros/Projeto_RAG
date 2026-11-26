import type { ReactNode } from "react";
import { createContext, startTransition, use, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import type { EstadoBusca, ModoBusca, TipoAto } from "./estadoUrl";
import { ESTADO_VAZIO, escreverEstado, lerEstado } from "./estadoUrl";

export const DEBOUNCE_MS = 300; // R01.7

export interface AcoesBusca {
  /** Texto digitado: aplicado depois do debounce. */
  definirConsulta: (texto: string) => void;
  /** Aplica o texto já, sem esperar o debounce (Enter). */
  enviarConsulta: (texto: string) => void;
  alternarTipo: (tipo: TipoAto) => void;
  alternarMunicipio: (id: string) => void;
  limparFiltros: () => void;
  definirPeriodo: (de: string | null, ate: string | null) => void;
  definirModo: (modo: ModoBusca) => void;
  definirRerank: (rerank: boolean) => void;
  limpar: () => void;
}

export interface MetaBusca {
  /** Texto digitado que ainda não virou busca, ou `null`. */
  consultaPendente: string | null;
  debounceAtivo: boolean;
}

export interface ContextoBusca {
  estado: EstadoBusca;
  acoes: AcoesBusca;
  meta: MetaBusca;
}

const Contexto = createContext<ContextoBusca | null>(null);

export function useBusca(): ContextoBusca {
  const valor = use(Contexto);
  if (valor === null) throw new Error("useBusca precisa de um BuscaProvider");
  return valor;
}

function alternar<T>(lista: T[], item: T): T[] {
  return lista.includes(item) ? lista.filter((x) => x !== item) : [...lista, item];
}

/** Núcleo comum aos dois providers: as ações sobre um estado e uma função que o grava. */
function useContextoBusca(
  estado: EstadoBusca,
  gravar: (novo: EstadoBusca, emTransicao: boolean) => void,
): ContextoBusca {
  const [pendente, setPendente] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const atual = useRef(estado);
  const gravarRef = useRef(gravar);

  useEffect(() => {
    atual.current = estado;
    gravarRef.current = gravar;
  });

  useEffect(
    () => () => {
      if (timer.current !== null) clearTimeout(timer.current);
    },
    [],
  );

  const acoes = useMemo<AcoesBusca>(() => {
    // Só a consulta digitada vai em transição (R01.7). Filtros e opções gravam na hora,
    // para o controle clicado não voltar ao valor antigo enquanto a transição roda.
    const aplicar = (mudanca: Partial<EstadoBusca>, emTransicao = false) => {
      // Atualiza já a referência: duas ações seguidas não leem estado velho.
      atual.current = { ...atual.current, ...mudanca };
      gravarRef.current(atual.current, emTransicao);
    };
    const cancelarDebounce = () => {
      if (timer.current !== null) clearTimeout(timer.current);
      timer.current = null;
    };
    return {
      definirConsulta: (texto) => {
        cancelarDebounce();
        setPendente(texto);
        timer.current = setTimeout(() => {
          timer.current = null;
          setPendente(null);
          aplicar({ q: texto.trim() }, true);
        }, DEBOUNCE_MS);
      },
      enviarConsulta: (texto) => {
        cancelarDebounce();
        setPendente(null);
        aplicar({ q: texto.trim() });
      },
      alternarTipo: (tipo) => {
        aplicar({ tipos: alternar(atual.current.tipos, tipo) });
      },
      alternarMunicipio: (id) => {
        aplicar({ municipios: alternar(atual.current.municipios, id) });
      },
      limparFiltros: () => {
        aplicar({ municipios: [], tipos: [], de: null, ate: null });
      },
      definirPeriodo: (de, ate) => {
        aplicar({ de, ate });
      },
      definirModo: (modo) => {
        aplicar({ modo });
      },
      definirRerank: (rerank) => {
        aplicar({ rerank });
      },
      limpar: () => {
        cancelarDebounce();
        setPendente(null);
        atual.current = ESTADO_VAZIO;
        gravarRef.current(ESTADO_VAZIO, false);
      },
    };
  }, []);

  const meta = useMemo<MetaBusca>(
    () => ({ consultaPendente: pendente, debounceAtivo: pendente !== null }),
    [pendente],
  );

  return useMemo(() => ({ estado, acoes, meta }), [estado, acoes, meta]);
}

/** Provider da aplicação: o estado mora na URL (R01.1). */
export function UrlBuscaProvider({ children }: { children: ReactNode }) {
  const [params, setParams] = useSearchParams();
  const chave = params.toString();
  // eslint-disable-next-line react-hooks/exhaustive-deps -- `chave` identifica `params`
  const estado = useMemo(() => lerEstado(params), [chave]);
  const valor = useContextoBusca(estado, (novo, emTransicao) => {
    const params = escreverEstado(novo);
    if (emTransicao) {
      // A digitação nunca espera a lista renderizar.
      startTransition(() => {
        setParams(params);
      });
    } else {
      setParams(params);
    }
  });
  return <Contexto value={valor}>{children}</Contexto>;
}

/** Provider para testes: o estado mora em memória. */
export function MemoriaBuscaProvider({
  inicial = ESTADO_VAZIO,
  children,
}: {
  inicial?: EstadoBusca;
  children: ReactNode;
}) {
  const [estado, setEstado] = useState(inicial);
  const valor = useContextoBusca(estado, setEstado);
  return <Contexto value={valor}>{children}</Contexto>;
}
