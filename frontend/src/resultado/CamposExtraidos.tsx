import type { components } from "../api/schema";
import { formatarCnpj, formatarData, formatarDataCurta, formatarMoeda } from "../formatos";
import estilos from "./Resultado.module.css";

type Schemas = components["schemas"];
export type Campos = Schemas["CamposLicitacao"] | Schemas["CamposContrato"];

const MODALIDADE: Record<NonNullable<Schemas["CamposLicitacao"]["modalidade"]>, string> = {
  pregao_eletronico: "Pregão eletrônico",
  pregao_presencial: "Pregão presencial",
  concorrencia: "Concorrência",
  tomada_de_precos: "Tomada de preços",
  convite: "Convite",
  dispensa: "Dispensa",
  inexigibilidade: "Inexigibilidade",
  chamamento_publico: "Chamamento público",
  outra: "Outra",
};

const SITUACAO: Record<NonNullable<Schemas["CamposLicitacao"]["situacao"]>, string> = {
  aviso: "Aviso",
  resultado: "Resultado",
  homologacao: "Homologação",
  revogacao: "Revogação",
  outra: "Outra",
};

type Linha = [rotulo: string, valor: string | null | undefined];

function Lista({ linhas, compacto }: { linhas: Linha[]; compacto: boolean }) {
  const presentes = linhas.filter((l): l is [string, string] => Boolean(l[1]));
  if (presentes.length === 0) return null;
  return (
    <dl className={compacto ? estilos.campos : estilos.camposLista}>
      {presentes.map(([rotulo, valor]) => (
        <div key={rotulo} className={estilos.campo}>
          <dt>{rotulo}</dt>
          <dd>{valor}</dd>
        </div>
      ))}
    </dl>
  );
}

export function CamposLicitacao({
  campos,
  compacto = false,
}: {
  campos: Schemas["CamposLicitacao"];
  compacto?: boolean;
}) {
  const valor =
    campos.valor_estimado_centavos == null
      ? null
      : formatarMoeda(campos.valor_estimado_centavos, campos.moeda);
  const modalidade = campos.modalidade ? MODALIDADE[campos.modalidade] : null;
  // No card, os três campos do protótipo; na tela do ato, todos.
  const linhas: Linha[] = compacto
    ? [
        ["Valor estimado", valor],
        ["Modalidade", modalidade],
        ["Abertura", campos.data_abertura ? formatarDataCurta(campos.data_abertura) : null],
      ]
    : [
        ["Modalidade", modalidade],
        ["Situação", campos.situacao ? SITUACAO[campos.situacao] : null],
        ["Valor estimado", valor],
        ["Abertura", campos.data_abertura ? formatarData(campos.data_abertura) : null],
        ["Processo", campos.numero_processo],
        ["Órgão", campos.orgao],
        ["Objeto", campos.objeto],
      ];
  return <Lista linhas={linhas} compacto={compacto} />;
}

export function CamposContrato({
  campos,
  compacto = false,
}: {
  campos: Schemas["CamposContrato"];
  compacto?: boolean;
}) {
  const formatar = compacto ? formatarDataCurta : formatarData;
  const vigencia =
    campos.vigencia_inicio && campos.vigencia_fim
      ? `${formatar(campos.vigencia_inicio)} a ${formatar(campos.vigencia_fim)}`
      : null;
  const valor = campos.valor_centavos == null ? null : formatarMoeda(campos.valor_centavos, campos.moeda);
  const linhas: Linha[] = compacto
    ? [
        ["Valor", valor],
        ["Contratada", campos.contratado_nome],
        ["Vigência", vigencia],
      ]
    : [
        ["Valor", valor],
        ["Contratada", campos.contratado_nome],
        ["CNPJ", campos.contratado_cnpj ? formatarCnpj(campos.contratado_cnpj) : null],
        ["Vigência", vigencia],
        ["Contrato", campos.numero_contrato],
        ["Aditivo", campos.eh_aditivo ? "Sim" : null],
        ["Objeto", campos.objeto],
      ];
  return <Lista linhas={linhas} compacto={compacto} />;
}

/** Escolhe o componente pelo `tipo` da união; o `tsc` acusa um tipo novo sem tratamento. */
export function CamposExtraidos({ campos, compacto = false }: { campos: Campos; compacto?: boolean }) {
  switch (campos.tipo) {
    case "licitacao":
      return <CamposLicitacao campos={campos} compacto={compacto} />;
    case "contrato":
      return <CamposContrato campos={campos} compacto={compacto} />;
    default: {
      const inesperado: never = campos;
      return inesperado;
    }
  }
}
