import { useQuery } from "@tanstack/react-query";
import type { SubmitEvent } from "react";
import { useEffect, useRef } from "react";
import { municipiosQuery } from "../api/consultas";
import { formatarMunicipio, ROTULO_TIPO } from "../formatos";
import { useBusca } from "./BuscaProvider";
import estilos from "./Busca.module.css";
import { TIPOS } from "./estadoUrl";

function IconeBusca() {
  return (
    <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <circle cx="9" cy="9" r="6" stroke="currentColor" strokeWidth="2" />
      <path d="M13.5 13.5L17 17" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

function IconeCheck() {
  return (
    <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
      <path d="M3 7.5l2.5 2.5L11 4.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function IconeAjustes() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M2 4h7M12 4h2M2 12h2M7 12h7" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="10.5" cy="4" r="1.6" stroke="currentColor" strokeWidth="1.6" />
      <circle cx="5.5" cy="12" r="1.6" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}

function IconeFechar() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
      <path d="M3 3l6 6M9 3l-6 6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

/**
 * Formulário de busca. O campo é não controlado (R01.7): cada tecla só agenda o
 * debounce, então a digitação nunca espera a lista de resultados renderizar.
 */
export function FormBusca({
  avancado,
  aoAlternarAvancado,
  aoEnviar,
}: {
  avancado: boolean;
  aoAlternarAvancado: () => void;
  aoEnviar?: () => void;
}) {
  const { estado, acoes, meta } = useBusca();
  const municipios = useQuery(municipiosQuery);
  const campo = useRef<HTMLInputElement>(null);

  // A URL pode mudar por fora (voltar, link compartilhado, limpar): o campo acompanha,
  // exceto enquanto a pessoa digita nele.
  useEffect(() => {
    const el = campo.current;
    if (el && el !== document.activeElement && el.value.trim() !== estado.q) el.value = estado.q;
  }, [estado.q]);

  function enviar(evento: SubmitEvent<HTMLFormElement>) {
    evento.preventDefault();
    acoes.enviarConsulta(campo.current?.value ?? "");
    aoEnviar?.();
  }

  const lista = municipios.data ?? [];
  const nomes = new Map(lista.map((m) => [m.municipio.id, formatarMunicipio(m.municipio)]));
  const disponiveis = lista.filter((m) => !estado.municipios.includes(m.municipio.id));

  return (
    <form role="search" aria-label="Buscar atos" className={estilos.form} onSubmit={enviar}>
      <div className={estilos.grupoBusca}>
        <label htmlFor="q" className={estilos.rotuloBusca}>
          O que você procura?
        </label>
        <div className={estilos.linhaBusca}>
          <div className={estilos.caixaCampo}>
            <IconeBusca />
            <input
              id="q"
              ref={campo}
              name="q"
              type="search"
              defaultValue={estado.q}
              placeholder="Ex.: merenda escolar, pavimentação, dispensa…"
              autoComplete="off"
              spellCheck={false}
              enterKeyHint="search"
              className={estilos.campo}
              onChange={(e) => {
                acoes.definirConsulta(e.currentTarget.value);
              }}
            />
          </div>
          <button type="submit" className={estilos.botaoBuscar}>
            Buscar
          </button>
        </div>
        <p className={estilos.dica} aria-live="polite">
          {meta.debounceAtivo ? "Esperando você terminar de digitar…" : ""}
        </p>
      </div>

      <div className={estilos.linhaFiltros}>
        <fieldset className={estilos.fieldset}>
          <legend className={estilos.rotulo}>Tipo de ato</legend>
          <div className={estilos.chips}>
            {TIPOS.map((tipo) => {
              const ativo = estado.tipos.includes(tipo);
              return (
                <button
                  key={tipo}
                  type="button"
                  aria-pressed={ativo}
                  className={ativo ? estilos.chipAtivo : estilos.chip}
                  onClick={() => {
                    acoes.alternarTipo(tipo);
                  }}
                >
                  {ativo && <IconeCheck />}
                  {ROTULO_TIPO[tipo]}
                </button>
              );
            })}
          </div>
        </fieldset>

        <div className={estilos.campoFiltro}>
          <label htmlFor="mun" className={estilos.rotulo}>
            Município
          </label>
          <select
            id="mun"
            value=""
            className={estilos.controle}
            disabled={municipios.isPending}
            onChange={(e) => {
              if (e.currentTarget.value) acoes.alternarMunicipio(e.currentTarget.value);
            }}
          >
            <option value="">
              {municipios.isError ? "Municípios indisponíveis" : "Adicionar município…"}
            </option>
            {disponiveis.map((m) => (
              <option key={m.municipio.id} value={m.municipio.id}>
                {formatarMunicipio(m.municipio)}
              </option>
            ))}
          </select>
        </div>

        <div className={estilos.datas}>
          <div className={estilos.campoFiltro}>
            <label htmlFor="de" className={estilos.rotulo}>
              De
            </label>
            <input
              id="de"
              type="date"
              value={estado.de ?? ""}
              className={estilos.controle}
              onChange={(e) => {
                acoes.definirPeriodo(e.currentTarget.value || null, estado.ate);
              }}
            />
          </div>
          <div className={estilos.campoFiltro}>
            <label htmlFor="ate" className={estilos.rotulo}>
              Até
            </label>
            <input
              id="ate"
              type="date"
              value={estado.ate ?? ""}
              className={estilos.controle}
              onChange={(e) => {
                acoes.definirPeriodo(estado.de, e.currentTarget.value || null);
              }}
            />
          </div>
        </div>

        <button
          type="button"
          aria-expanded={avancado}
          aria-controls="painel-avancado"
          className={avancado ? estilos.botaoAvancadoAtivo : estilos.botaoAvancado}
          onClick={aoAlternarAvancado}
        >
          <IconeAjustes />
          Modo avançado
        </button>
      </div>

      <div className={estilos.filtrosAtivos}>
        <span className={estilos.textoSuave}>Municípios:</span>
        {estado.municipios.length === 0 ? (
          <span className={estilos.textoSuave}>todos</span>
        ) : (
          estado.municipios.map((id) => {
            const nome = nomes.get(id) ?? id;
            return (
              <span key={id} className={estilos.filtroAtivo}>
                {nome}
                <button
                  type="button"
                  aria-label={`Remover ${nome}`}
                  className={estilos.botaoRemover}
                  onClick={() => {
                    acoes.alternarMunicipio(id);
                  }}
                >
                  <IconeFechar />
                </button>
              </span>
            );
          })
        )}
      </div>
    </form>
  );
}
