import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { temasQuery } from "../api/consultas";
import { EstadoErro } from "../componentes/Estados";
import { formatarDataCurta, formatarMunicipio } from "../formatos";
import estilos from "./Paginas.module.css";

function IconeTelegram() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path
        d="M14 2L1.8 7l4.4 1.6M14 2l-2.2 11.5-5.6-4.9M14 2L6.2 8.6m0 0v4.6l2.3-2.6"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/** Temas monitorados, canal de cada um e os últimos atos que casaram (R01.11). */
export function Alertas() {
  const temas = useQuery(temasQuery);

  return (
    <>
      <h1 className={estilos.tituloPagina}>Alertas por tema</h1>
      <p className={estilos.lead}>
        Cada tema tem um canal público no Telegram. Entre no canal para receber os atos novos. Não
        pedimos cadastro e não guardamos nada sobre quem acompanha.
      </p>

      {temas.isPending && <div className={estilos.esqueletoLista} aria-busy="true" aria-label="Carregando temas" />}
      {temas.isError && (
        <EstadoErro
          erro={temas.error}
          aoRepetir={() => {
            void temas.refetch();
          }}
        />
      )}
      {temas.data && (
        <ul className={estilos.gradeTemas}>
          {temas.data.map((tema) => (
            <li key={tema.slug} className={estilos.cartaoTema}>
              <div className={estilos.cabecalhoTema}>
                <h2 className={estilos.tituloTema}>{tema.titulo}</h2>
                <p className={estilos.suave}>{tema.descricao}</p>
              </div>
              {tema.canal_url ? (
                <a href={tema.canal_url} target="_blank" rel="noopener noreferrer" className={estilos.botaoCanal}>
                  <IconeTelegram />
                  Entrar no canal
                  <span className="somente-leitor">(abre o Telegram em nova aba)</span>
                </a>
              ) : (
                <p className={estilos.semCanal}>Canal ainda não criado.</p>
              )}
              <div className={estilos.recentes}>
                <h3 className={estilos.rotuloSecao}>Últimos atos que casaram</h3>
                {tema.recentes.length === 0 ? (
                  <p className={estilos.suave}>Nenhum ato recente.</p>
                ) : (
                  <ul className={estilos.listaRecentes}>
                    {tema.recentes.map((ato) => (
                      <li key={ato.ato_id}>
                        <Link to={`/ato/${encodeURIComponent(ato.ato_id)}`} className={estilos.itemRecente}>
                          <span className={estilos.tituloRecente}>{ato.titulo ?? "Ato sem título"}</span>
                          <span className={`num ${estilos.metaRecente ?? ""}`}>
                            {formatarMunicipio(ato.municipio)} · {formatarDataCurta(ato.data)}
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <section aria-labelledby="titulo-como" className={estilos.como}>
        <h2 id="titulo-como" className={estilos.tituloComo}>
          Como o casamento funciona
        </h2>
        <div>
          <strong className={estilos.passo}>1. Palavra-chave</strong>
          <span className={estilos.suavePequeno}>
            O ato precisa conter ao menos um dos termos do tema, comparados após a normalização.
          </span>
        </div>
        <div>
          <strong className={estilos.passo}>2. Similaridade</strong>
          <span className={estilos.suavePequeno}>
            Quando o tema define um mínimo, o trecho mais próximo do ato precisa alcançá-lo.
          </span>
        </div>
        <div>
          <strong className={estilos.passo}>3. Um envio por ato</strong>
          <span className={estilos.suavePequeno}>
            Cada ato é enviado uma vez por tema. Mais de 10 no mesmo dia viram um resumo.
          </span>
        </div>
      </section>
    </>
  );
}
