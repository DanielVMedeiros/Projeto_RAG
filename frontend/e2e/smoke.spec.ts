import { expect, test } from "@playwright/test";

// Smoke test da spec 01 contra o mock MSW: buscar, abrir um resultado e voltar mantendo a busca.
test("buscar, abrir o ato e voltar mantendo a busca", async ({ page }) => {
  const erros: string[] = [];
  page.on("pageerror", (e) => erros.push(e.message));

  await page.goto("/");
  await page.getByRole("searchbox").fill("merenda");
  await page.getByRole("button", { name: "Buscar" }).click();
  await expect(page.getByRole("heading", { name: "3 atos encontrados" })).toBeVisible();
  await expect(page).toHaveURL(/\?q=merenda$/);

  const licitacao = page.getByRole("button", { name: "Licitação" });
  await licitacao.click();
  await expect(licitacao).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("heading", { name: "1 ato encontrado" })).toBeVisible();

  await page.getByRole("link", { name: /PREGÃO ELETRÔNICO/ }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("PREGÃO ELETRÔNICO");
  await expect(page.getByRole("link", { name: /PDF original/ })).toHaveAttribute("href", /#page=4$/);

  await page.getByRole("link", { name: /Voltar aos resultados/ }).click();
  await expect(page).toHaveURL(/\?q=merenda&tipo=licitacao$/);
  await expect(page.getByRole("searchbox")).toHaveValue("merenda");
  await expect(page.getByRole("heading", { name: "1 ato encontrado" })).toBeVisible();

  expect(erros).toEqual([]);
});
