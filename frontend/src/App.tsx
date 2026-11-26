import { BrowserRouter, Route, Routes } from "react-router";
import { UrlBuscaProvider } from "./busca/BuscaProvider";
import { Layout } from "./componentes/Layout";
import { Inicio } from "./paginas/Inicio";
import { PaginaAlertas, PaginaAto, PaginaAvaliacao } from "./rotas";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route
            index
            element={
              <UrlBuscaProvider>
                <Inicio />
              </UrlBuscaProvider>
            }
          />
          <Route path="ato/:id" element={<PaginaAto />} />
          <Route path="alertas" element={<PaginaAlertas />} />
          <Route path="avaliacao" element={<PaginaAvaliacao />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
