/**
 * Tema escolhido pela pessoa (R01.14). "sistema" segue `prefers-color-scheme`; "claro" e
 * "escuro" fixam o tema com `data-tema` no <html>. A escolha fica no localStorage, e o
 * script inline do index.html a aplica antes da primeira pintura.
 */
export type Tema = "sistema" | "claro" | "escuro";

export const TEMAS: readonly Tema[] = ["claro", "escuro", "sistema"];
export const CHAVE_TEMA = "diarios-rag:tema";

export function lerTema(): Tema {
  try {
    const salvo = localStorage.getItem(CHAVE_TEMA);
    return salvo === "claro" || salvo === "escuro" ? salvo : "sistema";
  } catch {
    return "sistema";
  }
}

export function aplicarTema(tema: Tema): void {
  const raiz = document.documentElement;
  if (tema === "sistema") raiz.removeAttribute("data-tema");
  else raiz.setAttribute("data-tema", tema);
  try {
    if (tema === "sistema") localStorage.removeItem(CHAVE_TEMA);
    else localStorage.setItem(CHAVE_TEMA, tema);
  } catch {
    // Sem localStorage (modo privado restrito): vale só nesta visita.
  }
}
