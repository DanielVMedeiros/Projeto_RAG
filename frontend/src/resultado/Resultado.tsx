import type { ReactNode } from "react";
import { ViewTransition } from "react";
import { Link } from "react-router";
import type { components } from "../api/schema";
import { formatarDataCurta, formatarMunicipio, formatarScore, ROTULO_TIPO } from "../formatos";
import type { Campos } from "./CamposExtraidos";
import { CamposExtraidos } from "./CamposExtraidos";
import estilos from "./Resultado.module.css";

type Schemas = components["schemas"];

/** Nome do elemento compartilhado entre o título na lista e o título do ato (R01.22). */
export function nomeTransicaoTitulo(atoId: string): string {
  return `titulo-ato-${atoId}`;
}

function urlAto(atoId: string): string {
  return `/ato/${encodeURIComponent(atoId)}`;
}

function Raiz({ children }: { children: ReactNode }) {
  return (
    <li className={estilos.raiz}>
      <article className={estilos.cartao}>{children}</article>
    </li>
  );
}

function Meta({
  tipo,
  municipio,
  data,
}: {
  tipo: Schemas["TipoAto"];
  municipio: Schemas["Municipio"];
  data: string;
}) {
  return (
    <div className={estilos.meta}>
      <span className={estilos.tipo}>{ROTULO_TIPO[tipo]}</span>
      <span className={estilos.suave}>{formatarMunicipio(municipio)}</span>
      <span className={estilos.suave} aria-hidden="true">
        ·
      </span>
      <time className={`num ${estilos.suave ?? ""}`} dateTime={data}>
        {formatarDataCurta(data)}
      </time>
    </div>
  );
}

function Titulo({
  atoId,
  titulo,
  aoIntencao,
}: {
  atoId: string;
  titulo: string | null;
  aoIntencao?: () => void;
}) {
  return (
    <h3 className={estilos.titulo}>
      <ViewTransition name={nomeTransicaoTitulo(atoId)}>
        <Link to={urlAto(atoId)} className={estilos.tituloLink} onPointerEnter={aoIntencao} onFocus={aoIntencao}>
          {titulo ?? "Ato sem título"}
        </Link>
      </ViewTransition>
    </h3>
  );
}

/** Snippet montado como elementos React a partir dos trechos (R01.5): nada de HTML cru. */
function Snippet({ trechos }: { trechos: Schemas["TrechoSnippet"][] }) {
  return (
    <p className={estilos.snippet}>
      {trechos.map((t, i) =>
        t.destaque ? (
          <mark key={i} className={estilos.destaque}>
            {t.texto}
          </mark>
        ) : (
          <span key={i}>{t.texto}</span>
        ),
      )}
    </p>
  );
}

function CamposResumo({ campos }: { campos: Campos | null }) {
  return campos === null ? null : <CamposExtraidos campos={campos} compacto />;
}

function Posicao({
  rotulo,
  posicao,
  forma,
}: {
  rotulo: string;
  posicao: number | null;
  forma: "quadrado" | "circulo";
}) {
  return (
    <span className={estilos.posicao}>
      <span aria-hidden="true" className={forma === "quadrado" ? estilos.marcadorBm25 : estilos.marcadorVetorial} />
      {rotulo} {posicao === null ? "— (fora dos candidatos)" : `#${String(posicao)}`}
    </span>
  );
}

/** Posições por retriever (R01.8): cor e forma diferentes, sempre com rótulo (R01.21). */
function Scores({ scores }: { scores: Schemas["ScoresResultado"] }) {
  return (
    <div className={`num ${estilos.scores ?? ""}`}>
      <Posicao rotulo="BM25" posicao={scores.posicao_bm25} forma="quadrado" />
      <Posicao rotulo="Vetorial" posicao={scores.posicao_vetorial} forma="circulo" />
      <span className={estilos.suave}>RRF {formatarScore(scores.rrf)}</span>
      <span className={estilos.suave}>
        Rerank {scores.rerank == null ? "desligado" : formatarScore(scores.rerank)}
      </span>
    </div>
  );
}

function IconeExterno() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
      <path d="M4.5 2H10v5.5M10 2L3 9" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

function Links({ atoId, urlPdf, pagina }: { atoId: string; urlPdf: string; pagina: number }) {
  return (
    <div className={estilos.links}>
      <Link to={urlAto(atoId)} className={estilos.link}>
        Abrir ato completo
      </Link>
      <a href={urlPdf} target="_blank" rel="noopener noreferrer" className={estilos.link}>
        Ver no PDF original, p. {pagina}
        <IconeExterno />
        <span className="somente-leitor">(abre em nova aba)</span>
      </a>
    </div>
  );
}

/** Resultado composto: o modo avançado acrescenta `.Scores` por composição. */
export const Resultado = { Raiz, Meta, Titulo, Snippet, Campos: CamposResumo, Scores, Links };
