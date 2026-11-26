import { lazy } from "react";

// Só `/` entra no bundle inicial; as outras rotas vêm sob demanda (R01.17).
export const carregarAto = () => import("./paginas/Ato");
export const carregarAlertas = () => import("./paginas/Alertas");
export const carregarAvaliacao = () => import("./paginas/Avaliacao");

export const PaginaAto = lazy(async () => ({ default: (await carregarAto()).Ato }));
export const PaginaAlertas = lazy(async () => ({ default: (await carregarAlertas()).Alertas }));
export const PaginaAvaliacao = lazy(async () => ({
  default: (await carregarAvaliacao()).Avaliacao,
}));
