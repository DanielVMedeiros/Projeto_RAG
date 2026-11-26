import { useQuery } from "@tanstack/react-query";
import { ViewTransition } from "react";
import { Link, useParams } from "react-router";
import { atoQuery } from "../api/consultas";
import { EstadoErro } from "../componentes/Estados";
import { formatarData, formatarMunicipio, formatarPercentual, ROTULO_TIPO } from "../formatos";
import { CamposExtraidos } from "../resultado/CamposExtraidos";
import { nomeTransicaoTitulo } from "../resultado/Resultado";
import estilos from "./Paginas.module.css";

const METODO = { nativo: "texto nativo do PDF", ocr: "OCR", misto: "texto nativo e OCR" } as const;

/** Link do PDF já na página do ato (R01.10). */
function urlNaPagina(urlPdf: string, pagina: number): string {
  return `${urlPdf.split("#")[0] ?? urlPdf}#page=${String(pagina)}`;
}

function Voltar() {
  return (
    <p className={estilos.voltar}>
      <Link
        to="/"
        onClick={(e) => {
          // Volta mantendo a busca quando a pessoa veio dela; senão vai para o início.
          if (window.history.length > 1) {
            e.preventDefault();
            window.history.back();
          }
        }}
      >
        ← Voltar aos resultados
      </Link>
    </p>
  );
}

export function Ato() {
  const { id = "" } = useParams();
  const ato = useQuery(atoQuery(id));

  if (ato.isPending) {
    return <div className={estilos.esqueletoAto} aria-busy="true" aria-label="Carregando o ato" />;
  }
  if (ato.isError) {
    return (
      <>
        <Voltar />
        <EstadoErro
          erro={ato.error}
          aoRepetir={() => {
            void ato.refetch();
          }}
        />
      </>
    );
  }

  const a = ato.data;
  const paginas =
    a.pagina_inicio === a.pagina_fim
      ? `p. ${String(a.pagina_inicio)}`
      : `pp. ${String(a.pagina_inicio)} a ${String(a.pagina_fim)}`;

  return (
    <article>
      <Voltar />
      <div className={estilos.metaAto}>
        <span className={estilos.tipo}>{ROTULO_TIPO[a.tipo]}</span>
        <span className={estilos.suave}>{formatarMunicipio(a.municipio)}</span>
        <span className={estilos.suave} aria-hidden="true">
          ·
        </span>
        <time className={`num ${estilos.suave ?? ""}`} dateTime={a.edicao.data}>
          {formatarData(a.edicao.data)}
        </time>
      </div>
      <ViewTransition name={nomeTransicaoTitulo(a.ato_id)}>
        <h1 className={estilos.tituloAto}>{a.titulo ?? "Ato sem título"}</h1>
      </ViewTransition>

      <div className={estilos.colunasAto}>
        <section aria-labelledby="titulo-texto" className={estilos.texto}>
          <h2 id="titulo-texto" className="somente-leitor">
            Texto do ato
          </h2>
          {a.texto.split(/\n{2,}/).map((paragrafo, i) => (
            <p key={i}>{paragrafo}</p>
          ))}
        </section>

        <aside className={estilos.lateral}>
          <section aria-labelledby="titulo-campos" className={estilos.cartaoSecao}>
            <h2 id="titulo-campos" className={estilos.tituloSecao}>
              Campos extraídos
            </h2>
            {a.campos ? (
              <CamposExtraidos campos={a.campos} />
            ) : (
              <p className={estilos.suave}>Este tipo de ato não tem campos estruturados.</p>
            )}
          </section>

          <section aria-labelledby="titulo-edicao" className={estilos.cartaoSecao}>
            <h2 id="titulo-edicao" className={estilos.tituloSecao}>
              Edição
            </h2>
            <dl className={`num ${estilos.metadados ?? ""}`}>
              <dt>Edição</dt>
              <dd>
                {a.edicao.numero_edicao ? `nº ${a.edicao.numero_edicao}` : "sem número"}
                {a.edicao.extra ? " (extra)" : ""}
              </dd>
              <dt>Páginas</dt>
              <dd>{paginas}</dd>
              <dt>Extração</dt>
              <dd>{METODO[a.edicao.metodo_extracao]}</dd>
              {a.edicao.qualidade_texto !== null && (
                <>
                  <dt>Qualidade do texto</dt>
                  <dd>{formatarPercentual(a.edicao.qualidade_texto)}</dd>
                </>
              )}
              <dt>Identificador</dt>
              <dd className={estilos.mono}>{a.ato_id}</dd>
            </dl>
            <a
              className={estilos.botaoPdf}
              href={urlNaPagina(a.edicao.url_pdf, a.pagina_inicio)}
              target="_blank"
              rel="noopener noreferrer"
            >
              Ver no PDF original, {paginas}
              <span className="somente-leitor">(abre em nova aba)</span>
            </a>
          </section>
        </aside>
      </div>
    </article>
  );
}
