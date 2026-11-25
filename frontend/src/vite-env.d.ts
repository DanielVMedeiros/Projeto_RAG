/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** URL base da API (R01.16). */
  readonly VITE_API_URL?: string;
  /** "true" liga o MSW no navegador em desenvolvimento. */
  readonly VITE_API_MOCK?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
