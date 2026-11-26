import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { SeletorTema } from "./SeletorTema";
import { CHAVE_TEMA, lerTema } from "./tema";

describe("SeletorTema", () => {
  afterEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute("data-tema");
  });

  it("R01.14 sem escolha, segue o sistema", () => {
    render(<SeletorTema />);
    expect(screen.getByRole("button", { name: "Sistema" })).toHaveAttribute("aria-pressed", "true");
    expect(document.documentElement).not.toHaveAttribute("data-tema");
  });

  it("R01.14 escolher claro ou escuro fixa o tema e guarda a escolha", () => {
    render(<SeletorTema />);
    fireEvent.click(screen.getByRole("button", { name: "Claro" }));
    expect(document.documentElement).toHaveAttribute("data-tema", "claro");
    expect(localStorage.getItem(CHAVE_TEMA)).toBe("claro");

    fireEvent.click(screen.getByRole("button", { name: "Escuro" }));
    expect(document.documentElement).toHaveAttribute("data-tema", "escuro");
    expect(lerTema()).toBe("escuro");

    fireEvent.click(screen.getByRole("button", { name: "Sistema" }));
    expect(document.documentElement).not.toHaveAttribute("data-tema");
    expect(localStorage.getItem(CHAVE_TEMA)).toBeNull();
  });

  it("R01.14 lê a escolha salva ao montar", () => {
    localStorage.setItem(CHAVE_TEMA, "escuro");
    render(<SeletorTema />);
    expect(screen.getByRole("button", { name: "Escuro" })).toHaveAttribute("aria-pressed", "true");
  });
});
