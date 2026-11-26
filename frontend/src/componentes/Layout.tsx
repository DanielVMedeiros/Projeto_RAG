import { Suspense } from "react";
import { NavLink, Outlet } from "react-router";
import { formatarDataCurta } from "../formatos";
import { useBackendWake } from "../servidor/useBackendWake";
import { SeletorTema } from "../tema/SeletorTema";
import estilos from "./Layout.module.css";

function Logo() {
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true">
      <rect x="3" y="2" width="17" height="22" rx="3" className={estilos.logoAcento} strokeWidth="2" />
      <path d="M7 8h9M7 12h6" className={estilos.logoAcento} strokeWidth="2" strokeLinecap="round" />
      <circle cx="18" cy="18" r="5" className={estilos.logoLupa} strokeWidth="2" />
      <path d="M21.5 21.5L25 25" className={estilos.logoTinta} strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

/** Status da API no cabeçalho (R01.2, R01.3): pronta, acordando ou indisponível. */
function StatusApi() {
  const { estado, segundos, saude } = useBackendWake();
  const [classe, texto] =
    estado === "pronto"
      ? [estilos.pontoOk, `API pronta · índice de ${saude ? formatarDataCurta(saude.indice_gerado_em) : "—"}`]
      : estado === "indisponivel"
        ? [estilos.pontoErro, "API indisponível"]
        : estado === "acordando"
          ? [estilos.pontoPendente, `Servidor acordando… ${String(segundos)} s`]
          : [estilos.pontoPendente, "Conectando à API…"];
  return (
    <div className={estilos.status} aria-live="polite">
      <span className={classe} aria-hidden="true" />
      <span>{texto}</span>
    </div>
  );
}

function Rodape() {
  const { saude } = useBackendWake();
  const modelo = saude?.modelos.embedding;
  return (
    <footer className={estilos.rodape}>
      <div className={estilos.rodapeConteudo}>
        <span>Não substitui a consulta ao diário oficial.</span>
        {saude && (
          <span translate="no" className="num">
            índice {saude.indice_versao}
            {modelo ? ` · ${modelo}` : ""}
          </span>
        )}
      </div>
    </footer>
  );
}

function classeLink({ isActive }: { isActive: boolean }): string {
  return (isActive ? estilos.linkAtivo : estilos.link) ?? "";
}

export function Layout() {
  return (
    <div className={estilos.pagina}>
      <a className={estilos.pular} href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className={estilos.cabecalho}>
        <div className={estilos.cabecalhoConteudo}>
          <NavLink to="/" className={estilos.marca ?? ""} aria-label="Diários RAG, início">
            <Logo />
            <span className={estilos.marcaNome} translate="no">
              Diários
            </span>
            <span className={estilos.marcaSelo} translate="no">
              RAG
            </span>
          </NavLink>
          <nav aria-label="Principal">
            <ul className={estilos.nav}>
              <li>
                <NavLink to="/" end className={classeLink}>
                  Busca
                </NavLink>
              </li>
              <li>
                <NavLink to="/alertas" className={classeLink}>
                  Alertas
                </NavLink>
              </li>
              <li>
                <NavLink to="/avaliacao" className={classeLink}>
                  Avaliação
                </NavLink>
              </li>
            </ul>
          </nav>
          <div className={estilos.ladoDireito}>
            <StatusApi />
            <SeletorTema />
          </div>
        </div>
      </header>
      <main id="conteudo" tabIndex={-1} className={estilos.conteudo}>
        <Suspense fallback={<div className={estilos.esqueleto} aria-busy="true" />}>
          <Outlet />
        </Suspense>
      </main>
      <Rodape />
    </div>
  );
}
