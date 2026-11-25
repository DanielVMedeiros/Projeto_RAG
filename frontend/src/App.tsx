import { BrowserRouter, Route, Routes } from "react-router";
import { Inicio } from "./paginas/Inicio";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Inicio />} />
      </Routes>
    </BrowserRouter>
  );
}
