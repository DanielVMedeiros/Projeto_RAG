"""Gera o status das specs a partir dos marcadores das tarefas.

Fonte de verdade: a seção `## Tarefas` de cada `docs/specs/NN-*.md`. Cada tarefa usa um marcador:

    - [ ]  não iniciada
    - [>]  em andamento
    - [~]  parcial (começada, incompleta)
    - [?]  aguardando aprovação (feita, falta revisão ou commit)
    - [x]  pronta (aprovada e commitada)

A partir delas o script reescreve, sem tocar em mais nada:

- a linha `Status:` de cada spec;
- a tabela entre `<!-- status:inicio -->` e `<!-- status:fim -->` em `docs/specs/README.md`;
- `docs/status.md`, com o detalhe de cada spec e dos marcos.

Uso:
    python scripts/status_specs.py           # regenera
    python scripts/status_specs.py --check   # falha (código 1) se algo estiver desatualizado
    python scripts/status_specs.py --hook    # modo hook do Claude Code: lê o evento no stdin

Só usa a biblioteca padrão, para rodar no hook sem depender do ambiente do uv.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA_SPECS = RAIZ / "docs" / "specs"
STATUS_MD = RAIZ / "docs" / "status.md"
INICIO_TABELA = "<!-- status:inicio -->"
FIM_TABELA = "<!-- status:fim -->"


class Estado(Enum):
    # valor: (marcador, ícone, rótulo, ordem de exibição)
    NAO_INICIADA = (" ", "⬜", "não iniciada", 0)
    EM_ANDAMENTO = (">", "🔄", "em andamento", 1)
    PARCIAL = ("~", "🟨", "parcial", 2)
    AGUARDANDO = ("?", "👀", "aguardando aprovação", 3)
    PRONTA = ("x", "✅", "pronta", 4)

    @property
    def marcador(self) -> str:
        return self.value[0]

    @property
    def icone(self) -> str:
        return self.value[1]

    @property
    def rotulo(self) -> str:
        return self.value[2]

    @classmethod
    def do_marcador(cls, marcador: str) -> Estado:
        for estado in cls:
            if estado.marcador == marcador.lower():
                return estado
        raise ValueError(f"marcador desconhecido: [{marcador}]")


_TAREFA = re.compile(r"^- \[(.)\] (.+)$")
_TITULO = re.compile(r"^# (\d{2})\. (.+)$")
_DEPENDE = re.compile(r"^Depende de: (.+)$", re.MULTILINE)
_STATUS = re.compile(r"^Status: .*$", re.MULTILINE)

MARCOS: list[tuple[str, str, list[str]]] = [
    ("M1", "Fatia vertical", ["00", "05", "04", "03", "02", "01"]),
    ("M2", "Linha de base", ["07"]),
    ("M3", "Qualidade", ["04", "06", "03", "07"]),
    ("M4", "Produto", ["08", "09"]),
]
ORDEM_CONSTRUCAO = ["00", "05", "04", "03", "02", "01", "07", "06", "08", "09"]


@dataclass
class Tarefa:
    estado: Estado
    texto: str


@dataclass
class Spec:
    numero: str
    titulo: str
    arquivo: Path
    depende: str
    tarefas: list[Tarefa] = field(default_factory=list)

    def contagem(self, estado: Estado) -> int:
        return sum(1 for t in self.tarefas if t.estado is estado)

    @property
    def estado(self) -> Estado:
        """Estado da spec, derivado das tarefas.

        pronta: todas prontas. em andamento: alguma em andamento. aguardando aprovação:
        todas feitas, ao menos uma sem aprovação. parcial: algo feito ou começado.
        """
        total = len(self.tarefas)
        prontas = self.contagem(Estado.PRONTA)
        aguardando = self.contagem(Estado.AGUARDANDO)
        if total and prontas == total:
            return Estado.PRONTA
        if self.contagem(Estado.EM_ANDAMENTO):
            return Estado.EM_ANDAMENTO
        if total and prontas + aguardando == total:
            return Estado.AGUARDANDO
        if prontas + aguardando + self.contagem(Estado.PARCIAL):
            return Estado.PARCIAL
        return Estado.NAO_INICIADA

    @property
    def feitas(self) -> int:
        """Tarefas com trabalho concluído (prontas ou aguardando aprovação)."""
        return self.contagem(Estado.PRONTA) + self.contagem(Estado.AGUARDANDO)

    def resumo(self) -> str:
        partes = [f"{self.feitas}/{len(self.tarefas)} feitas"]
        for estado in (Estado.AGUARDANDO, Estado.EM_ANDAMENTO, Estado.PARCIAL):
            if n := self.contagem(estado):
                rotulo = "parciais" if estado is Estado.PARCIAL and n > 1 else estado.rotulo
                partes.append(f"{n} {rotulo}")
        return ", ".join(partes)


def ler_spec(arquivo: Path) -> Spec:
    texto = arquivo.read_text(encoding="utf-8")
    linhas = texto.splitlines()
    casamento = _TITULO.match(linhas[0]) if linhas else None
    if casamento is None:
        raise ValueError(f"{arquivo.name}: primeira linha deve ser '# NN. Título'")
    depende = _DEPENDE.search(texto)
    spec = Spec(
        numero=casamento.group(1),
        titulo=casamento.group(2).strip(),
        arquivo=arquivo,
        depende=depende.group(1).strip() if depende else "nada",
    )
    na_secao = False
    for numero_linha, linha in enumerate(linhas, start=1):
        if linha.startswith("## "):
            na_secao = linha.strip() == "## Tarefas"
            continue
        if na_secao and (tarefa := _TAREFA.match(linha)):
            try:
                estado = Estado.do_marcador(tarefa.group(1))
            except ValueError as erro:
                raise ValueError(f"{arquivo.name}:{numero_linha}: {erro}") from None
            spec.tarefas.append(Tarefa(estado, tarefa.group(2).strip()))
    return spec


def ler_specs(pasta: Path = PASTA_SPECS) -> list[Spec]:
    return [ler_spec(p) for p in sorted(pasta.glob("[0-9][0-9]-*.md"))]


def linha_status(spec: Spec) -> str:
    return f"Status: {spec.estado.icone} {spec.estado.rotulo} ({spec.resumo()})"


def barra(feitas: int, total: int, largura: int = 10) -> str:
    cheios = round(largura * feitas / total) if total else 0
    return "█" * cheios + "░" * (largura - cheios)


def tabela_readme(specs: list[Spec]) -> str:
    por_numero = {s.numero: s for s in specs}
    linhas = [
        INICIO_TABELA,
        "",
        "| Spec | Parte | Depende de | Status | Tarefas |",
        "|------|-------|------------|--------|---------|",
    ]
    for numero in ORDEM_CONSTRUCAO:
        if (s := por_numero.get(numero)) is None:
            continue
        linhas.append(
            f"| {s.numero} | {s.titulo} | {s.depende} | {s.estado.icone} {s.estado.rotulo} "
            f"| {s.resumo()} |"
        )
    linhas += [
        "",
        "Tabela gerada por `scripts/status_specs.py` a partir dos marcadores das tarefas. "
        "Não edite à mão: mude o marcador da tarefa na spec. "
        "Detalhe em [`docs/status.md`](../status.md).",
        "",
        FIM_TABELA,
    ]
    return "\n".join(linhas)


def status_md(specs: list[Spec]) -> str:
    por_numero = {s.numero: s for s in specs}
    total = sum(len(s.tarefas) for s in specs)
    feitas = sum(s.feitas for s in specs)
    prontas = sum(s.contagem(Estado.PRONTA) for s in specs)
    saida = [
        "# Status do projeto",
        "",
        "Gerado por `scripts/status_specs.py` a partir das tarefas de `docs/specs/`. "
        "Não edite à mão: ele é refeito a cada mudança.",
        "",
        "Legenda: " + " · ".join(f"{e.icone} `[{e.marcador}]` {e.rotulo}" for e in Estado),
        "",
        f"**Geral:** `{barra(feitas, total, 20)}` {feitas}/{total} tarefas feitas, "
        f"{prontas} aprovadas.",
        "",
        "## Specs, na ordem de construção",
        "",
        "| Spec | Parte | Status | Progresso | Detalhe |",
        "|------|-------|--------|-----------|---------|",
    ]
    for numero in ORDEM_CONSTRUCAO:
        if (s := por_numero.get(numero)) is None:
            continue
        link = f"[{s.numero}](specs/{s.arquivo.name})"
        saida.append(
            f"| {link} | {s.titulo} | {s.estado.icone} {s.estado.rotulo} "
            f"| `{barra(s.feitas, len(s.tarefas))}` | {s.resumo()} |"
        )
    saida += ["", "## Marcos", ""]
    for codigo, nome, numeros in MARCOS:
        do_marco = [por_numero[n] for n in numeros if n in por_numero]
        icones = " ".join(f"{s.numero} {s.estado.icone}" for s in do_marco)
        saida.append(f"- **{codigo}. {nome}:** {icones}")
    saida += ["", "## Em aberto agora", ""]
    destaques = [
        (s, t)
        for numero in ORDEM_CONSTRUCAO
        if (s := por_numero.get(numero))
        for t in s.tarefas
        if t.estado in (Estado.EM_ANDAMENTO, Estado.AGUARDANDO, Estado.PARCIAL)
    ]
    if destaques:
        for estado in (Estado.EM_ANDAMENTO, Estado.AGUARDANDO, Estado.PARCIAL):
            grupo = [(s, t) for s, t in destaques if t.estado is estado]
            if grupo:
                saida += [f"### {estado.icone} {estado.rotulo.capitalize()} ({len(grupo)})", ""]
                saida += [f"- **{s.numero}** {t.texto}" for s, t in grupo]
                saida.append("")
    else:
        saida += ["Nada em andamento.", ""]
    saida += ["## Tarefas por spec", ""]
    for numero in ORDEM_CONSTRUCAO:
        if (s := por_numero.get(numero)) is None:
            continue
        saida += [
            "<details>",
            f"<summary>{s.estado.icone} <b>{s.numero}. {s.titulo}</b>: {s.resumo()}</summary>",
            "",
        ]
        saida += [f"- {t.estado.icone} {t.texto}" for t in s.tarefas]
        saida += ["", "</details>", ""]
    return "\n".join(saida).rstrip() + "\n"


def _reescrever_status_spec(spec: Spec) -> tuple[Path, str]:
    texto = spec.arquivo.read_text(encoding="utf-8")
    nova = linha_status(spec)
    if _STATUS.search(texto):
        texto = _STATUS.sub(lambda _: nova, texto, count=1)
    else:
        primeira, _, resto = texto.partition("\n")
        texto = f"{primeira}\n\n{nova}\n{resto}"
    return spec.arquivo, texto


def _reescrever_readme(specs: list[Spec]) -> tuple[Path, str]:
    readme = PASTA_SPECS / "README.md"
    texto = readme.read_text(encoding="utf-8")
    inicio, fim = texto.find(INICIO_TABELA), texto.find(FIM_TABELA)
    if inicio == -1 or fim == -1 or fim < inicio:
        raise ValueError(f"{readme}: marcadores {INICIO_TABELA} / {FIM_TABELA} ausentes")
    texto = texto[:inicio] + tabela_readme(specs) + texto[fim + len(FIM_TABELA) :]
    return readme, texto


def planejar(specs: list[Spec]) -> dict[Path, str]:
    """Conteúdo esperado de cada arquivo gerado. Função pura sobre o estado das specs."""
    alvos = dict(_reescrever_status_spec(s) for s in specs)
    alvos.update([_reescrever_readme(specs)])
    alvos[STATUS_MD] = status_md(specs)
    return alvos


def _ler(caminho: Path) -> str | None:
    return caminho.read_text(encoding="utf-8") if caminho.exists() else None


def gravar(alvos: dict[Path, str]) -> list[Path]:
    """Grava só o que mudou, com LF. Devolve os arquivos alterados."""
    alterados = []
    for caminho, conteudo in alvos.items():
        if _ler(caminho) != conteudo:
            caminho.write_bytes(conteudo.encode("utf-8"))
            alterados.append(caminho)
    return alterados


_CHAVES = {
    Estado.NAO_INICIADA: "nao_iniciada",
    Estado.EM_ANDAMENTO: "em_andamento",
    Estado.PARCIAL: "parcial",
    Estado.AGUARDANDO: "aguardando",
    Estado.PRONTA: "pronta",
}


def linhas_exportacao(specs: list[Spec]) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Linhas de specs e de tarefas para o painel visual (uma linha por spec e por tarefa)."""
    por_numero = {s.numero: s for s in specs}
    linhas_specs: list[dict[str, object]] = []
    linhas_tarefas: list[dict[str, object]] = []
    for ordem, numero in enumerate(ORDEM_CONSTRUCAO, start=1):
        if (s := por_numero.get(numero)) is None:
            continue
        linhas_specs.append(
            {
                "ordem": ordem,
                "spec": s.numero,
                "titulo": s.titulo,
                "depende": s.depende,
                "estado": _CHAVES[s.estado],
                "total": len(s.tarefas),
                "feitas": s.feitas,
                "prontas": s.contagem(Estado.PRONTA),
                "aguardando": s.contagem(Estado.AGUARDANDO),
                "em_andamento": s.contagem(Estado.EM_ANDAMENTO),
                "parciais": s.contagem(Estado.PARCIAL),
                "nao_iniciadas": s.contagem(Estado.NAO_INICIADA),
                "marcos": " ".join(c for c, _, nums in MARCOS if s.numero in nums),
            }
        )
        for n, t in enumerate(s.tarefas, start=1):
            linhas_tarefas.append(
                {
                    "ordem_spec": ordem,
                    "spec": s.numero,
                    "spec_titulo": s.titulo,
                    "n": n,
                    "estado": _CHAVES[t.estado],
                    "tarefa": t.texto,
                }
            )
    return linhas_specs, linhas_tarefas


def exportar(pasta: Path, specs: list[Spec]) -> list[Path]:
    """Grava `specs.json` e `tarefas.json` (listas de objetos) em `pasta`."""
    pasta.mkdir(parents=True, exist_ok=True)
    saida = []
    for nome, linhas in zip(("specs.json", "tarefas.json"), linhas_exportacao(specs), strict=True):
        caminho = pasta / nome
        corpo = ",\n".join(json.dumps(linha, ensure_ascii=False) for linha in linhas)
        texto = f"[\n{corpo}\n]\n"
        caminho.write_bytes(texto.encode("utf-8"))
        saida.append(caminho)
    return saida


FERRAMENTAS_DE_SHELL = frozenset({"Bash", "PowerShell"})

AVISO_PAINEL = (
    "Os marcadores das specs mudaram. Reenvie o painel de status no claude.ai: "
    "`python scripts/status_specs.py --exportar <pasta>`, suba specs.json e tarefas.json "
    "como assets e aponte datasets/specs e datasets/tarefas para os novos /_blob "
    "(memória painel-status-specs)."
)


def _mexeu_em_specs(evento: dict[str, object]) -> bool:
    """Edição de arquivo em `docs/specs/`, ou comando de shell (que pode ter mexido lá)."""
    if evento.get("tool_name") in FERRAMENTAS_DE_SHELL:
        return True
    entrada = evento.get("tool_input")
    if not isinstance(entrada, dict):
        return False
    caminho = entrada.get("file_path") or entrada.get("notebook_path") or ""
    if not caminho:
        return False
    try:
        relativo = Path(caminho).resolve().relative_to(RAIZ)
    except ValueError:
        return False
    return relativo.parts[:2] == ("docs", "specs")


def _modo_hook() -> int:
    """Hook PostToolUse: regenera quando a ferramenta pode ter mexido em `docs/specs/`.

    Regenerar é barato e `gravar` só escreve o que mudou, então um comando de shell
    que não tocou nas specs não altera nada nem gera aviso.
    """
    try:
        evento = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(evento, dict) or not _mexeu_em_specs(evento):
        return 0
    try:
        alterados = gravar(planejar(ler_specs()))
    except ValueError as erro:
        # Marcador inválido: avisa o modelo para corrigir, sem bloquear.
        print(json.dumps({"systemMessage": f"status das specs não atualizado: {erro}"}))
        return 0
    if alterados:
        nomes = ", ".join(str(p.relative_to(RAIZ)).replace("\\", "/") for p in alterados)
        print(
            json.dumps(
                {
                    "systemMessage": f"Status das specs atualizado: {nomes}",
                    # Contexto para o modelo: o painel remoto não se atualiza sozinho.
                    "hookSpecificOutput": {
                        "hookEventName": "PostToolUse",
                        "additionalContext": AVISO_PAINEL,
                    },
                },
                ensure_ascii=False,
            )
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--check", action="store_true", help="só compara, sem gravar")
    grupo.add_argument("--hook", action="store_true", help="modo hook do Claude Code")
    grupo.add_argument(
        "--exportar", type=Path, metavar="PASTA", help="grava specs.json e tarefas.json do painel"
    )
    args = parser.parse_args(argv)

    if args.hook:
        return _modo_hook()
    if args.exportar:
        for p in exportar(args.exportar, ler_specs()):
            print(f"exportado: {p}")
        return 0
    alvos = planejar(ler_specs())
    if args.check:
        desatualizados = [p for p, c in alvos.items() if _ler(p) != c]
        for p in desatualizados:
            print(f"desatualizado: {p.relative_to(RAIZ)}. Rode `make status`.", file=sys.stderr)
        return 1 if desatualizados else 0
    for p in gravar(alvos):
        print(f"atualizado: {p.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
