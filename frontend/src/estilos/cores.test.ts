import { describe, expect, it } from "vitest";

// Todos os CSS Modules do app, como texto (sem APIs do Node no código do front).
const modulos = import.meta.glob<string>("../**/*.module.css", {
  query: "?raw",
  import: "default",
  eager: true,
});

// hex, rgb()/rgba(), hsl()/hsla(), oklch() e afins. Cores só vêm de tokens.css (R01.20).
const COR_LITERAL = /#[0-9a-f]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(/i;

describe("cores", () => {
  it("R01.20 nenhum CSS Module usa cor literal", () => {
    const arquivos = Object.entries(modulos);
    expect(arquivos.length).toBeGreaterThan(0);
    const violacoes = arquivos.flatMap(([arquivo, css]) =>
      css
        .split("\n")
        .flatMap((linha, i) =>
          COR_LITERAL.test(linha) ? [`${arquivo}:${String(i + 1)}: ${linha.trim()}`] : [],
        ),
    );
    expect(violacoes).toEqual([]);
  });

  it("R01.20 a regra pega cor literal", () => {
    expect(COR_LITERAL.test("color: #fff;")).toBe(true);
    expect(COR_LITERAL.test("background: rgb(0 0 0);")).toBe(true);
    expect(COR_LITERAL.test("color: var(--ink);")).toBe(false);
  });
});
