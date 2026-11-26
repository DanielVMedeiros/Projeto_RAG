import { useEffect, useState } from "react";
import { ErroApi } from "../api/consultas";
import { PRAZO_MAXIMO_MS } from "../servidor/useBackendWake";
import estilos from "./Estados.module.css";

const PRAZO_S = PRAZO_MAXIMO_MS / 1000;

/** Servidor acordando (R01.3): tempo decorrido e progresso até o prazo de 90 s. */
export function EstadoAcordando({ segundos }: { segundos: number }) {
  const progresso = Math.min(100, Math.round((segundos / PRAZO_S) * 100));
  return (
    <div role="status" className={estilos.acordando}>
      <svg className={estilos.girando} width="32" height="32" viewBox="0 0 32 32" fill="none" aria-hidden="true">
        <circle cx="16" cy="16" r="12" className={estilos.girandoTrilho} strokeWidth="4" />
        <path d="M16 4a12 12 0 0 1 12 12" className={estilos.girandoArco} strokeWidth="4" strokeLinecap="round" />
      </svg>
      <div className={estilos.acordandoTexto}>
        <h3 className={estilos.titulo}>
          Acordando o servidor… <span className={`num ${estilos.suave ?? ""}`}>{segundos} s</span>
        </h3>
        <p className={estilos.paragrafo}>
          A API roda num plano gratuito que dorme depois de um tempo sem uso. A primeira busca pode
          levar até 90 s. Vamos tentar de novo sozinhos; você não precisa recarregar.
        </p>
        <div
          className={estilos.progresso}
          role="progressbar"
          aria-label="Tempo de espera"
          aria-valuemin={0}
          aria-valuemax={PRAZO_S}
          aria-valuenow={Math.min(segundos, PRAZO_S)}
        >
          <div className={estilos.progressoBarra} style={{ width: `${String(progresso)}%` }} />
        </div>
      </div>
    </div>
  );
}

export function EstadoVazio({
  consulta,
  comFiltros,
  aoLimpar,
}: {
  consulta: string;
  comFiltros: boolean;
  aoLimpar: () => void;
}) {
  return (
    <div className={estilos.vazio}>
      <h3 className={estilos.titulo}>Nenhum ato encontrado para “{consulta}”</h3>
      <ul className={estilos.sugestoes}>
        {comFiltros && <li>Remova um dos filtros de tipo ou município, ou amplie o período.</li>}
        <li>Tente termos do próprio diário, como “gêneros alimentícios” ou “extrato de contrato”.</li>
        <li>Use menos palavras ou sinônimos.</li>
      </ul>
      {comFiltros && (
        <button type="button" className={estilos.botao} onClick={aoLimpar}>
          Limpar filtros
        </button>
      )}
    </div>
  );
}

/** Mensagem útil para cada tipo de falha (R01.9). */
export function mensagemErro(erro: unknown): { titulo: string; detalhe: string; repetir: boolean } {
  if (erro instanceof ErroApi) {
    if (erro.status === 429) {
      return { titulo: "Muitas buscas em pouco tempo", detalhe: "", repetir: true };
    }
    if (erro.status === 404) {
      return { titulo: "Não encontrado", detalhe: erro.message, repetir: false };
    }
    if (erro.status === 422) {
      return { titulo: "Consulta inválida", detalhe: erro.message, repetir: false };
    }
    return { titulo: "A API respondeu com erro", detalhe: erro.message, repetir: true };
  }
  return {
    titulo: "Sem conexão com a API",
    detalhe: "Verifique sua conexão. O servidor também pode estar acordando.",
    repetir: true,
  };
}

function IconeAlerta() {
  return (
    <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <path d="M10 3l8 14H2L10 3z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
      <path d="M10 8v4M10 14.5v.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

/** Contagem regressiva do `Retry-After` (R01.9). */
function useContagem(inicial: number): number {
  const [restante, setRestante] = useState(inicial);
  useEffect(() => {
    if (inicial <= 0) return;
    const fim = Date.now() + inicial * 1000;
    const id = setInterval(() => {
      const s = Math.max(0, Math.ceil((fim - Date.now()) / 1000));
      setRestante(s);
      if (s === 0) clearInterval(id);
    }, 250);
    return () => {
      clearInterval(id);
    };
  }, [inicial]);
  return restante;
}

export function EstadoErro({ erro, aoRepetir }: { erro: unknown; aoRepetir?: () => void }) {
  const { titulo, detalhe, repetir } = mensagemErro(erro);
  const espera = erro instanceof ErroApi && erro.status === 429 ? (erro.retryAfterS ?? 0) : 0;
  const restante = useContagem(espera);
  const texto =
    espera > 0
      ? restante > 0
        ? `A próxima busca fica liberada em ${String(restante)} s. Aguarde e tente de novo.`
        : "Já pode tentar de novo."
      : detalhe;
  return (
    <div role="alert" className={estilos.erro}>
      <h3 className={estilos.tituloErro}>
        <IconeAlerta />
        {titulo}
      </h3>
      <p className={`num ${estilos.paragrafo ?? ""}`}>{texto}</p>
      {repetir && aoRepetir && (
        <button type="button" className={estilos.botao} disabled={restante > 0} onClick={aoRepetir}>
          {restante > 0 ? `Tentar de novo em ${String(restante)} s` : "Tentar de novo"}
        </button>
      )}
    </div>
  );
}
