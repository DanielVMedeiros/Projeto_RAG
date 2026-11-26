import { useState } from "react";
import type { components } from "../api/schema";
import { formatarMs } from "../formatos";
import { useBusca } from "./BuscaProvider";
import estilos from "./Busca.module.css";
import type { ModoBusca } from "./estadoUrl";
import { escreverEstado, MODOS } from "./estadoUrl";

const ROTULO_MODO: Record<ModoBusca, string> = {
  hibrido: "Híbrido",
  bm25: "BM25",
  vetorial: "Vetorial",
};

const ROTULO_ESTAGIO: Record<string, string> = {
  normalizacao: "Normalização",
  embedding: "Embedding",
  bm25: "BM25",
  vetorial: "Vetorial",
  fusao: "Fusão RRF",
  rerank: "Rerank",
  hidratacao: "Hidratação",
};

type Debug = components["schemas"]["DebugBusca"];

function Latencias({ debug }: { debug: Debug }) {
  const etapas = Object.entries(debug.latencia_ms);
  const total = etapas.reduce((soma, [, ms]) => soma + ms, 0);
  const maximo = Math.max(...etapas.map(([, ms]) => ms), 0);
  return (
    <div>
      <h3 className={estilos.subtituloPainel}>
        Latência por estágio <span className={`num ${estilos.tinta ?? ""}`}>· {formatarMs(total)} no total</span>
      </h3>
      <ul className={estilos.estagios}>
        {etapas.map(([etapa, ms]) => (
          <li key={etapa} className={estilos.estagio}>
            <span className={estilos.textoSuave}>{ROTULO_ESTAGIO[etapa] ?? etapa}</span>
            <span className={estilos.trilho} aria-hidden="true">
              <span
                className={estilos.barraLatencia}
                style={{ width: `${String(maximo > 0 ? Math.max(1, (ms / maximo) * 100) : 0)}%` }}
              />
            </span>
            <span className={`num ${estilos.mono ?? ""}`}>{formatarMs(ms)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function LinkDaBusca() {
  const { estado } = useBusca();
  const [copiado, setCopiado] = useState(false);
  const link = `${window.location.origin}/?${escreverEstado(estado).toString()}`;
  return (
    <>
      <span className={estilos.textoSuave}>Link desta busca</span>
      <div className={estilos.linhaLink}>
        <code className={estilos.codigoLink} translate="no">
          {link}
        </code>
        <button
          type="button"
          className={estilos.botaoPequeno}
          onClick={() => {
            void navigator.clipboard.writeText(link).then(() => {
              setCopiado(true);
              setTimeout(() => {
                setCopiado(false);
              }, 2000);
            });
          }}
        >
          {copiado ? "Copiado" : "Copiar"}
        </button>
      </div>
    </>
  );
}

/** Modo avançado (R01.8): estratégia, rerank e o debug da API. */
export function PainelAvancado({ debug }: { debug: Debug | null | undefined }) {
  const { estado, acoes } = useBusca();
  return (
    <section id="painel-avancado" aria-labelledby="titulo-avancado" className={estilos.painelAvancado}>
      <h2 id="titulo-avancado" className={estilos.tituloPainel}>
        Como esta busca foi feita
      </h2>

      <div className={estilos.colunaPainel}>
        <fieldset className={estilos.fieldset}>
          <legend className={estilos.rotulo}>Modo de busca</legend>
          <div className={estilos.segmentado}>
            {MODOS.map((modo) => (
              <button
                key={modo}
                type="button"
                aria-pressed={estado.modo === modo}
                className={estado.modo === modo ? estilos.segmentoAtivo : estilos.segmento}
                onClick={() => {
                  acoes.definirModo(modo);
                }}
              >
                {ROTULO_MODO[modo]}
              </button>
            ))}
          </div>
        </fieldset>
        <button
          type="button"
          aria-pressed={estado.rerank}
          className={estilos.chave}
          onClick={() => {
            acoes.definirRerank(!estado.rerank);
          }}
        >
          <span className={estado.rerank ? estilos.chaveTrilhoLigado : estilos.chaveTrilho} aria-hidden="true">
            <span className={estilos.chaveBotao} />
          </span>
          <span>
            <span className={estilos.chaveTitulo}>Rerank com cross-encoder</span>
            <span className={estilos.textoSuave}>Reordena os primeiros candidatos, quando habilitado na API</span>
          </span>
        </button>
        {debug && (
          <div className={estilos.consultaNormalizada}>
            <span className={estilos.textoSuave}>Consulta normalizada</span>
            <code className={estilos.codigo} translate="no">
              {debug.consulta_normalizada}
            </code>
          </div>
        )}
      </div>

      {debug ? (
        <Latencias debug={debug} />
      ) : (
        <p className={estilos.textoSuave}>Faça uma busca para ver a latência por estágio.</p>
      )}

      <div className={estilos.colunaPainel}>
        <h3 className={estilos.subtituloPainel}>Candidatos</h3>
        <div className={estilos.candidatos}>
          <div className={estilos.candidato}>
            <span className={estilos.legendaRetriever}>
              <span className={estilos.marcadorBm25} aria-hidden="true" />
              BM25
            </span>
            <strong className={`num ${estilos.numeroGrande ?? ""}`}>{debug ? debug.n_candidatos_bm25 : "—"}</strong>
          </div>
          <div className={estilos.candidato}>
            <span className={estilos.legendaRetriever}>
              <span className={estilos.marcadorVetorial} aria-hidden="true" />
              Vetorial
            </span>
            <strong className={`num ${estilos.numeroGrande ?? ""}`}>
              {debug ? debug.n_candidatos_vetorial : "—"}
            </strong>
          </div>
        </div>
        <LinkDaBusca />
      </div>
    </section>
  );
}
