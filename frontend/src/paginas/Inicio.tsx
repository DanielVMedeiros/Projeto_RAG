import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { atoQuery, buscaQuery } from "../api/consultas";
import estilos from "../busca/Busca.module.css";
import { useBusca } from "../busca/BuscaProvider";
import { FormBusca } from "../busca/FormBusca";
import { PainelAvancado } from "../busca/PainelAvancado";
import { MODO_PADRAO } from "../busca/estadoUrl";
import { EstadoAcordando, EstadoErro, EstadoVazio } from "../componentes/Estados";
import { formatarMs } from "../formatos";
import { Resultado } from "../resultado/Resultado";
import { carregarAto } from "../rotas";
import { LIMIAR_ESPERA_MS, useTempoDecorrido } from "../servidor/useBackendWake";

const SUGESTOES = ["merenda escolar", "pregão eletrônico", "extrato de contrato"];
const MODO_MOCK = import.meta.env.VITE_API_MOCK === "true";

export function Inicio() {
  const { estado, acoes } = useBusca();
  const queryClient = useQueryClient();
  const [avancado, setAvancado] = useState(estado.modo !== MODO_PADRAO || estado.rerank);
  const busca = useQuery({ ...buscaQuery(estado, avancado), placeholderData: keepPreviousData });
  const segundos = useTempoDecorrido(busca.isFetching);
  const secaoResultados = useRef<HTMLElement>(null);
  const focarAoChegar = useRef(false);

  // Depois de uma busca enviada, o foco vai para os resultados (R01.13). Durante a
  // digitação com debounce ele fica no campo.
  useEffect(() => {
    if (focarAoChegar.current && busca.isSuccess && !busca.isPlaceholderData) {
      focarAoChegar.current = false;
      secaoResultados.current?.focus();
    }
  }, [busca.isSuccess, busca.isPlaceholderData, busca.data]);

  const preCarregar = (atoId: string) => {
    queryClient.query(atoQuery(atoId)).catch(() => undefined);
    void carregarAto();
  };

  const comFiltros =
    estado.tipos.length > 0 || estado.municipios.length > 0 || estado.de !== null || estado.ate !== null;
  const resultados = busca.data?.resultados ?? [];
  const acordando = busca.isFetching && segundos * 1000 >= LIMIAR_ESPERA_MS && busca.data === undefined;
  const latenciaTotal = busca.data?.debug
    ? Object.values(busca.data.debug.latencia_ms).reduce((a, b) => a + b, 0)
    : null;

  let titulo: string;
  let subtitulo = "";
  if (acordando || busca.isPending) {
    titulo = "Buscando…";
    subtitulo = acordando ? "aguardando a API responder" : "";
  } else if (busca.isError) {
    titulo = "Busca interrompida";
  } else {
    titulo =
      resultados.length === 0
        ? "Nenhum resultado"
        : `${String(resultados.length)} ato${resultados.length === 1 ? "" : "s"} encontrado${resultados.length === 1 ? "" : "s"}`;
    subtitulo = `para “${busca.data.consulta}”${latenciaTotal === null ? "" : ` · ${formatarMs(latenciaTotal)}`}`;
  }

  return (
    <>
      <p className={estilos.sobretitulo}>{MODO_MOCK ? "Demonstração · dados de exemplo" : "Diários oficiais municipais"}</p>
      <h1 className={estilos.tituloPagina}>Licitações e contratos dos diários oficiais, num só lugar</h1>
      <p className={estilos.lead}>
        Busca híbrida sobre os atos publicados pelos municípios monitorados. Cada resultado leva à
        página exata do PDF original.
      </p>

      <FormBusca
        avancado={avancado}
        aoAlternarAvancado={() => {
          setAvancado((a) => !a);
        }}
        aoEnviar={() => {
          focarAoChegar.current = true;
        }}
      />

      {avancado && <PainelAvancado debug={busca.data?.debug} />}

      <section
        id="resultados"
        ref={secaoResultados}
        tabIndex={-1}
        aria-labelledby="titulo-resultados"
        className={estilos.resultados}
      >
        {estado.q === "" ? (
          <div className={estilos.boasVindas}>
            <h2 id="titulo-resultados" className={estilos.tituloResultados}>
              Comece por uma busca
            </h2>
            <p className={estilos.textoSuave}>Procure licitações, contratos, portarias e decretos. Experimente:</p>
            <div className={estilos.sugestoes}>
              {SUGESTOES.map((s) => (
                <button
                  key={s}
                  type="button"
                  className={estilos.chip}
                  onClick={() => {
                    focarAoChegar.current = true;
                    acoes.enviarConsulta(s);
                  }}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            <div className={estilos.cabecalhoResultados}>
              <h2 id="titulo-resultados" className={estilos.tituloResultados}>
                {titulo}
              </h2>
              <p aria-live="polite" className={`num ${estilos.textoSuave ?? ""}`}>
                {subtitulo}
              </p>
            </div>

            {acordando && <EstadoAcordando segundos={segundos} />}
            {busca.isError && (
              <EstadoErro
                erro={busca.error}
                aoRepetir={() => {
                  void busca.refetch();
                }}
              />
            )}
            {busca.isSuccess && resultados.length === 0 && (
              <EstadoVazio consulta={busca.data.consulta} comFiltros={comFiltros} aoLimpar={acoes.limparFiltros} />
            )}
            {resultados.length > 0 && (
              <ol
                className={busca.isPlaceholderData ? estilos.listaOcupada : estilos.lista}
                aria-busy={busca.isPlaceholderData}
              >
                {resultados.map((r) => (
                  <Resultado.Raiz key={`${r.ato_id}-${String(r.chunk_id)}`}>
                    <Resultado.Meta tipo={r.tipo} municipio={r.municipio} data={r.data} />
                    <Resultado.Titulo
                      atoId={r.ato_id}
                      titulo={r.titulo}
                      aoIntencao={() => {
                        preCarregar(r.ato_id);
                      }}
                    />
                    <Resultado.Snippet trechos={r.snippet} />
                    <Resultado.Campos campos={r.campos} />
                    {avancado && <Resultado.Scores scores={r.scores} />}
                    <Resultado.Links atoId={r.ato_id} urlPdf={r.url_pdf} pagina={r.pagina_inicio} />
                  </Resultado.Raiz>
                ))}
              </ol>
            )}
          </>
        )}
      </section>
    </>
  );
}
