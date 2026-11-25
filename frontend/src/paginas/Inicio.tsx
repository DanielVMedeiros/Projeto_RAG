import { queryOptions, useQuery } from "@tanstack/react-query";
import { cliente } from "../api/cliente";

// Placeholder da spec 00: prova que cliente gerado + mock funcionam. As telas reais são da spec 01.
const saudeQuery = queryOptions({
  queryKey: ["health"],
  queryFn: async ({ signal }) => {
    const { data, error } = await cliente.GET("/health", { signal });
    if (error !== undefined) throw new Error("Falha ao consultar /health");
    return data;
  },
});

export function Inicio() {
  const { data, isPending, isError } = useQuery(saudeQuery);

  return (
    <main>
      <h1>diarios-rag</h1>
      <p role="status">
        {isPending
          ? "Consultando a API…"
          : isError
            ? "API indisponível"
            : `API: ${data.status} (índice ${data.indice_versao}, ${String(data.n_atos)} atos)`}
      </p>
    </main>
  );
}
