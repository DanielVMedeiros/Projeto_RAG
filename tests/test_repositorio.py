"""Testes da estrutura do repositório (spec 00): layout (R00.1) e `.env.example` (R00.8)."""

import re
import tomllib
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]

PASTAS_DO_LAYOUT = [
    "backend/core",
    "backend/api",
    "backend/pipeline",
    "backend/eval",
    "frontend",
    "contract",
    "config",
    "data/eval",
    "docs/specs",
    "docs/adr",
    "scripts",
    "tests/fixtures",
]
PACOTES = ["core", "api", "pipeline", "eval"]


@pytest.mark.parametrize("pasta", PASTAS_DO_LAYOUT)
def test_r00_1_pasta_do_layout_existe(pasta: str) -> None:
    assert (RAIZ / pasta).is_dir(), f"pasta do layout ausente: {pasta}"


def test_r00_1_workspace_tem_os_quatro_pacotes() -> None:
    raiz = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    assert sorted(raiz["tool"]["uv"]["workspace"]["members"]) == sorted(
        f"backend/{p}" for p in PACOTES
    )


@pytest.mark.parametrize("pacote", ["api", "pipeline", "eval"])
def test_r00_1_pacote_depende_do_core(pacote: str) -> None:
    dados = tomllib.loads(
        (RAIZ / "backend" / pacote / "pyproject.toml").read_text(encoding="utf-8")
    )
    deps = [re.split(r"[<>=!~\[ ;]", d, maxsplit=1)[0] for d in dados["project"]["dependencies"]]
    assert "diarios-core" in deps


def _variaveis_do_env_example() -> dict[str, str]:
    """Devolve {nome: comentário da linha anterior} para cada variável do `.env.example`."""
    variaveis: dict[str, str] = {}
    anterior = ""
    for linha in (RAIZ / ".env.example").read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        casamento = re.match(r"^([A-Z][A-Z0-9_]*)=", linha)
        if casamento:
            variaveis[casamento.group(1)] = anterior
        anterior = linha
    return variaveis


def _variaveis_usadas_no_codigo() -> set[str]:
    padroes = [
        re.compile(r"""(?:environ(?:\.get)?\(|environ\[|getenv\()\s*["']([A-Z][A-Z0-9_]*)["']"""),
        re.compile(r"import\.meta\.env\.(VITE_[A-Z0-9_]+)"),
    ]
    usadas: set[str] = set()
    for pasta, sufixos in [
        ("backend", {".py"}),
        ("frontend/src", {".ts", ".tsx"}),
    ]:
        for arquivo in (RAIZ / pasta).rglob("*"):
            if arquivo.suffix not in sufixos or "node_modules" in arquivo.parts:
                continue
            texto = arquivo.read_text(encoding="utf-8")
            for padrao in padroes:
                usadas.update(padrao.findall(texto))
    return usadas


def test_r00_8_toda_variavel_tem_comentario() -> None:
    variaveis = _variaveis_do_env_example()
    sem_comentario = [nome for nome, anterior in variaveis.items() if not anterior.startswith("#")]
    assert not sem_comentario, f"variáveis sem comentário na linha anterior: {sem_comentario}"


def test_r00_8_variaveis_usadas_no_codigo_estao_no_env_example() -> None:
    faltando = _variaveis_usadas_no_codigo() - set(_variaveis_do_env_example())
    assert not faltando, f"variáveis lidas no código e ausentes do .env.example: {sorted(faltando)}"
