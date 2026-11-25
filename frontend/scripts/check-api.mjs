// R00.5: regenera o schema TypeScript a partir de contract/openapi.json num arquivo
// temporário e falha (código 1) se ele divergir de src/api/schema.d.ts versionado.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const raizWeb = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const openapi = resolve(raizWeb, "../contract/openapi.json");
const versionado = resolve(raizWeb, "src/api/schema.d.ts");
const cli = resolve(raizWeb, "node_modules/openapi-typescript/bin/cli.js");

if (!existsSync(openapi)) {
  console.error(`check:api: ${openapi} não existe. Rode 'make openapi'.`);
  process.exit(1);
}
if (!existsSync(versionado)) {
  console.error(`check:api: ${versionado} não existe. Rode 'npm run gen:api'.`);
  process.exit(1);
}

const dirTmp = mkdtempSync(join(tmpdir(), "check-api-"));
const gerado = join(dirTmp, "schema.d.ts");
try {
  execFileSync(process.execPath, [cli, openapi, "-o", gerado], { stdio: ["ignore", "ignore", "inherit"] });
  const normalizar = (texto) => texto.replace(/\r\n/g, "\n");
  if (normalizar(readFileSync(gerado, "utf8")) !== normalizar(readFileSync(versionado, "utf8"))) {
    console.error("check:api: src/api/schema.d.ts está desatualizado. Rode 'npm run gen:api' e versione o resultado.");
    process.exitCode = 1;
  } else {
    console.log("check:api: src/api/schema.d.ts em dia com contract/openapi.json.");
  }
} finally {
  rmSync(dirTmp, { recursive: true, force: true });
}
