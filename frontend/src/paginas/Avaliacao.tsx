import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { components } from "../api/schema";
import { avaliacaoQuery } from "../api/consultas";
import { EstadoErro } from "../componentes/Estados";
import { formatarDataCurta, formatarInteiro, formatarMetrica, formatarMs } from "../formatos";
import estilos from "./Paginas.module.css";

type Config = components["schemas"]["ConfigAvaliada"];
type Resumo = components["schemas"]["ResumoAvaliacao"];

const MODO_MOCK = import.meta.env.VITE_API_MOCK === "true";
const PREFERIDAS = ["recall@10", "mrr@10", "ndcg@10", "recall@5", "recall@1"];
const EIXO = ["0", "0,25", "0,5", "0,75", "1"];

/** Métricas presentes nas configurações, com as principais primeiro. */
function metricasDe(configs: Config[]): string[] {
  const todas = [...new Set(configs.flatMap((c) => Object.keys(c.metricas)))];
  const ordem = (m: string) => {
    const i = PREFERIDAS.indexOf(m.toLowerCase());
    return i === -1 ? PREFERIDAS.length : i;
  };
  return todas.sort((a, b) => ordem(a) - ordem(b) || a.localeCompare(b));
}

function pct(x: number): string {
  return `${String(Math.max(0, Math.min(1, x)) * 100)}%`;
}

function latencias(c: Config): string {
  if (c.latencia_ms_p50 === null || c.latencia_ms_p95 === null) return "";
  return ` · latência p50 ${formatarMs(c.latencia_ms_p50)}, p95 ${formatarMs(c.latencia_ms_p95)}`;
}

/** Barras horizontais de uma cor, com bigodes de IC 95% e escala a partir de zero (R01.12). */
function Grafico({ resumo }: { resumo: Resumo }) {
  const metricas = metricasDe(resumo.configs);
  const [metrica, setMetrica] = useState(metricas[0] ?? "");
  const [foco, setFoco] = useState(0);
  const linhas = resumo.configs.flatMap((c) => {
    const m = c.metricas[metrica];
    return m ? [{ config: c, ...m }] : [];
  });
  const focada = linhas[Math.min(foco, linhas.length - 1)];
  if (linhas.length === 0) return null;

  return (
    <section aria-labelledby="titulo-grafico" className={estilos.cartaoSecao}>
      <div className={estilos.cabecalhoGrafico}>
        <h2 id="titulo-grafico" className={estilos.tituloSecao}>
          {metrica} por configuração
        </h2>
        {metricas.length > 1 && (
          <div role="group" aria-label="Métrica" className={estilos.segmentado}>
            {metricas.slice(0, 4).map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={m === metrica}
                className={m === metrica ? estilos.segmentoAtivo : estilos.segmento}
                onClick={() => {
                  setMetrica(m);
                }}
              >
                {m}
              </button>
            ))}
          </div>
        )}
      </div>

      <div className={estilos.barras}>
        {linhas.map((l, i) => {
          const ativar = () => {
            setFoco(i);
          };
          return (
            <button
              key={l.config.nome}
              type="button"
              className={i === foco ? estilos.linhaBarraAtiva : estilos.linhaBarra}
              aria-label={`${l.config.nome}: ${metrica} ${formatarMetrica(l.valor)}, intervalo de ${formatarMetrica(l.ic95_inf)} a ${formatarMetrica(l.ic95_sup)}`}
              onMouseEnter={ativar}
              onFocus={ativar}
              onClick={ativar}
            >
              <span className={estilos.nomeConfig} translate="no">
                {l.config.nome}
              </span>
              <span className={estilos.trilhoBarra} aria-hidden="true">
                <span className={estilos.barra} style={{ width: pct(l.valor) }} />
                <span
                  className={estilos.bigode}
                  style={{ left: pct(l.ic95_inf), width: pct(l.ic95_sup - l.ic95_inf) }}
                />
                <span className={estilos.bigodePonta} style={{ left: pct(l.ic95_inf) }} />
                <span className={estilos.bigodePonta} style={{ left: pct(l.ic95_sup) }} />
              </span>
              <span className={`num ${estilos.valorBarra ?? ""}`}>{formatarMetrica(l.valor)}</span>
            </button>
          );
        })}
      </div>
      <div className={`num ${estilos.eixo ?? ""}`} aria-hidden="true">
        <span />
        <span className={estilos.marcasEixo}>
          {EIXO.map((v) => (
            <span key={v}>{v}</span>
          ))}
        </span>
        <span />
      </div>
      {focada && (
        <p aria-live="polite" className={`num ${estilos.detalhe ?? ""}`}>
          {focada.config.nome} · {metrica} {formatarMetrica(focada.valor)} (IC 95%:{" "}
          {formatarMetrica(focada.ic95_inf)} a {formatarMetrica(focada.ic95_sup)}){latencias(focada.config)}
        </p>
      )}
    </section>
  );
}

function Tabela({ resumo }: { resumo: Resumo }) {
  const metricas = metricasDe(resumo.configs);
  return (
    <section aria-labelledby="titulo-tabela" className={estilos.cartaoSecao}>
      <h2 id="titulo-tabela" className={estilos.tituloSecao}>
        Tabela de ablação
      </h2>
      <div className={estilos.rolagem} tabIndex={0} role="region" aria-label="Tabela de ablação, rolável na horizontal">
        <table className={`num ${estilos.tabela ?? ""}`}>
          <caption className="somente-leitor">Métricas por configuração, com intervalo de confiança de 95%</caption>
          <thead>
            <tr>
              <th scope="col">Configuração</th>
              {metricas.map((m) => (
                <th key={m} scope="col">
                  {m}
                </th>
              ))}
              <th scope="col">p50</th>
              <th scope="col">p95</th>
            </tr>
          </thead>
          <tbody>
            {resumo.configs.map((c) => (
              <tr key={c.nome}>
                <th scope="row" className={estilos.nomeConfig} translate="no">
                  {c.nome}
                </th>
                {metricas.map((m) => {
                  const v = c.metricas[m];
                  return (
                    <td key={m}>
                      {v ? (
                        <>
                          <strong>{formatarMetrica(v.valor)}</strong>{" "}
                          <span className={estilos.ic}>
                            [{formatarMetrica(v.ic95_inf)}–{formatarMetrica(v.ic95_sup)}]
                          </span>
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                  );
                })}
                <td>{c.latencia_ms_p50 === null ? "—" : formatarMs(c.latencia_ms_p50)}</td>
                <td>{c.latencia_ms_p95 === null ? "—" : formatarMs(c.latencia_ms_p95)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Avaliacao() {
  const resumo = useQuery(avaliacaoQuery);

  return (
    <>
      {MODO_MOCK && (
        <div role="note" className={estilos.nota}>
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none" aria-hidden="true">
            <circle cx="10" cy="10" r="8" stroke="currentColor" strokeWidth="1.8" />
            <path d="M10 6v5M10 14v.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
          <span>
            Demonstração: os números abaixo são os exemplos do contrato, não resultados reais. Na versão
            real, tudo vem de <code translate="no">GET /eval/summary</code>.
          </span>
        </div>
      )}
      <h1 className={estilos.tituloPagina}>Quanto a busca acerta</h1>
      <p className={estilos.lead}>
        Ablação: cada linha muda uma peça do sistema. Intervalos de confiança de 95% por bootstrap
        sobre as perguntas de teste.
      </p>

      {resumo.isPending && <div className={estilos.esqueletoLista} aria-busy="true" aria-label="Carregando avaliação" />}
      {resumo.isError && (
        <EstadoErro
          erro={resumo.error}
          aoRepetir={() => {
            void resumo.refetch();
          }}
        />
      )}
      {resumo.data && (
        <>
          <dl className={`num ${estilos.metadadosAvaliacao ?? ""}`}>
            <div>
              <dt>Golden set</dt>
              <dd>{resumo.data.golden_versao}</dd>
            </div>
            <div>
              <dt>Perguntas de teste</dt>
              <dd>{formatarInteiro(resumo.data.n_perguntas_teste)}</dd>
            </div>
            <div>
              <dt>Commit</dt>
              <dd className={estilos.mono} translate="no">
                {resumo.data.commit}
              </dd>
            </div>
            <div>
              <dt>Gerado em</dt>
              <dd>{formatarDataCurta(resumo.data.gerado_em)}</dd>
            </div>
          </dl>
          <Grafico resumo={resumo.data} />
          <Tabela resumo={resumo.data} />
          <section aria-labelledby="titulo-metodologia" className={estilos.metodo}>
            <div>
              <h2 id="titulo-metodologia" className={estilos.tituloMetodo}>
                Metodologia
              </h2>
              <p className={estilos.suave}>
                O golden set é <strong>parcialmente sintético</strong>: parte das perguntas foi gerada a
                partir dos próprios atos e revisada à mão. As perguntas de teste não foram usadas para
                ajustar nenhum parâmetro. Latências medidas no índice local, sem rede.
              </p>
            </div>
            <div>
              <h2 className={estilos.tituloMetodo}>Limitações</h2>
              <ul className={estilos.limitacoes}>
                <li>Perguntas sintéticas tendem a repetir o vocabulário do ato e favorecem o BM25.</li>
                <li>Intervalos largos com poucas perguntas: diferenças que se sobrepõem não são conclusivas.</li>
                <li>
                  Índice <span className={estilos.mono}>{resumo.data.indice_hash}</span>; outro índice dá
                  outros números.
                </li>
              </ul>
            </div>
          </section>
        </>
      )}
    </>
  );
}
