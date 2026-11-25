import { setupWorker } from "msw/browser";
import { handlers } from "./handlers";

/** Worker MSW para o navegador, ligado em dev quando VITE_API_MOCK=true. */
export const worker = setupWorker(...handlers);
