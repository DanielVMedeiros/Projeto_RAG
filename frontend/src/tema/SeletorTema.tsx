import { useState } from "react";
import estilos from "./SeletorTema.module.css";
import type { Tema } from "./tema";
import { aplicarTema, lerTema, TEMAS } from "./tema";

const ROTULO: Record<Tema, string> = { claro: "Claro", escuro: "Escuro", sistema: "Sistema" };

function Icone({ tema }: { tema: Tema }) {
  if (tema === "claro") {
    return (
      <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <circle cx="8" cy="8" r="3" stroke="currentColor" strokeWidth="1.5" />
        <path
          d="M8 1.5v1.5M8 13v1.5M1.5 8H3M13 8h1.5M3.4 3.4l1 1M11.6 11.6l1 1M3.4 12.6l1-1M11.6 4.4l1-1"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
      </svg>
    );
  }
  if (tema === "escuro") {
    return (
      <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <path d="M13 9.5A5.5 5.5 0 0 1 6.5 3a5.5 5.5 0 1 0 6.5 6.5z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
    );
  }
  return (
    <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <rect x="1.5" y="2.5" width="13" height="9" rx="1.5" stroke="currentColor" strokeWidth="1.5" />
      <path d="M5.5 14h5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

/** Escolha de tema no cabeçalho (R01.14): claro, escuro ou o do sistema. */
export function SeletorTema() {
  const [tema, setTema] = useState<Tema>(lerTema);
  return (
    <div role="group" aria-label="Tema" className={estilos.grupo}>
      {TEMAS.map((t) => (
        <button
          key={t}
          type="button"
          aria-pressed={tema === t}
          title={`Tema ${ROTULO[t].toLowerCase()}`}
          className={tema === t ? estilos.opcaoAtiva : estilos.opcao}
          onClick={() => {
            aplicarTema(t);
            setTema(t);
          }}
        >
          <Icone tema={t} />
          <span className="somente-leitor">{ROTULO[t]}</span>
        </button>
      ))}
    </div>
  );
}
