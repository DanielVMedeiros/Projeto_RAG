"""R00.2: o `core` não pode depender de FastAPI, PyMuPDF, ocrmypdf nem de bibliotecas de LLM.

A checagem é estática (AST de todo `.py` em `diarios_core`) mais as dependências
declaradas no `core/pyproject.toml`, para pegar também importações condicionais.
"""

import ast
import tomllib
from pathlib import Path

import pytest

RAIZ_CORE = Path(__file__).resolve().parents[1]
PACOTE = RAIZ_CORE / "diarios_core"

PROIBIDOS = frozenset(
    {
        # web
        "fastapi",
        "starlette",
        "uvicorn",
        # PDF e OCR
        "fitz",
        "pymupdf",
        "ocrmypdf",
        # LLM
        "anthropic",
        "openai",
        "google.genai",
        "google.generativeai",
        "ollama",
        "litellm",
        "langchain",
        "llama_index",
    }
)


def importacoes_proibidas(fonte: str) -> list[str]:
    """Devolve os módulos proibidos importados em `fonte`."""
    achados: list[str] = []
    for no in ast.walk(ast.parse(fonte)):
        nomes: list[str] = []
        if isinstance(no, ast.Import):
            nomes = [a.name for a in no.names]
        elif isinstance(no, ast.ImportFrom) and no.module and no.level == 0:
            nomes = [no.module]
        for nome in nomes:
            partes = nome.split(".")
            prefixos = {".".join(partes[: i + 1]) for i in range(len(partes))}
            if prefixos & PROIBIDOS:
                achados.append(nome)
    return achados


@pytest.mark.parametrize(
    "fonte",
    [
        "import fastapi",
        "from fastapi import FastAPI",
        "from starlette.requests import Request",
        "import fitz",
        "from google.genai import Client",
        "def f():\n    import ollama\n",
    ],
)
def test_r00_2_detector_pega_importacao_proibida(fonte: str) -> None:
    assert importacoes_proibidas(fonte)


@pytest.mark.parametrize("fonte", ["import pydantic", "from google.protobuf import x", "import os"])
def test_r00_2_detector_ignora_importacao_permitida(fonte: str) -> None:
    assert importacoes_proibidas(fonte) == []


def test_r00_2_core_nao_importa_dependencia_proibida() -> None:
    violacoes = {
        str(arquivo.relative_to(RAIZ_CORE)): achados
        for arquivo in sorted(PACOTE.rglob("*.py"))
        if (achados := importacoes_proibidas(arquivo.read_text(encoding="utf-8")))
    }
    assert violacoes == {}, f"core importa dependência proibida: {violacoes}"


def test_r00_2_core_nao_declara_dependencia_proibida() -> None:
    projeto = tomllib.loads((RAIZ_CORE / "pyproject.toml").read_text(encoding="utf-8"))
    nomes = {
        dep.split(";")[0].split("[")[0].split("<")[0].split(">")[0].split("=")[0].strip().lower()
        for dep in projeto["project"]["dependencies"]
    }
    proibidos_pip = {
        "fastapi",
        "starlette",
        "uvicorn",
        "pymupdf",
        "ocrmypdf",
        "anthropic",
        "openai",
        "google-genai",
        "google-generativeai",
        "ollama",
        "litellm",
        "langchain",
        "llama-index",
    }
    assert nomes & proibidos_pip == set()
