import { afterEach, describe, expect, it, vi } from "vitest";

describe("formatadores", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.resetModules();
  });

  it("R01.6 formata centavos pela moeda e datas em pt-BR", async () => {
    const { formatarData, formatarMoeda } = await import("./formatos");
    expect(formatarMoeda(125000000, "BRL")).toMatch(/R\$\s1\.250\.000,00/);
    expect(formatarMoeda(990, "EUR")).toMatch(/€\s9,90/);
    expect(formatarData("2026-03-10")).toBe("10 de março de 2026");
  });

  it("R01.23 cria um formatador de moeda por moeda, uma vez só", async () => {
    const espiao = vi.spyOn(Intl, "NumberFormat");
    const { formatarMoeda } = await import("./formatos");
    const criadosNoModulo = espiao.mock.calls.length;
    formatarMoeda(100, "BRL");
    formatarMoeda(200, "BRL");
    formatarMoeda(300, "EUR");
    formatarMoeda(400, "EUR");
    expect(espiao.mock.calls.length - criadosNoModulo).toBe(2);
  });
});
