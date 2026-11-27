"""Carregador de `padroes.yml` e classificação de linhas de cabeçalho (R04.2, R04.6)."""

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from diarios_pipeline.segmentacao.normalizacao import normalizar_linha

TipoAto = Literal["licitacao", "contrato", "portaria", "decreto", "outro"]

ARQUIVO_PADRAO = Path(__file__).with_name("padroes.yml")
MAX_CARACTERES_PADRAO = 120
# Linha longa e quase toda em minúsculas é frase que começa com "Decreto nº...", não
# cabeçalho: os cabeçalhos são curtos ou vêm em maiúsculas.
MAX_CARACTERES_MINUSCULAS = 60
FRACAO_MAIUSCULAS_MINIMA = 0.5

# "NO 12", "N.O 12", "NO: 12", "N 12", "12". O dígito final garante que há número.
_NUM = r"(?:N\s?\.?\s?O?\s?\.?\s?:?\s?)?\d"
# Até duas palavras curtas (siglas, "MUNICIPAL", "DE NOMEACAO", "“P”") antes do número.
_SIGLA = r"(?:[A-Z\"“”'/-]{1,14} ){0,2}"


class _PadraoBruto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo: TipoAto
    regex: str = Field(min_length=1)
    max_caracteres: int = Field(default=MAX_CARACTERES_PADRAO, ge=10)


class _Arquivo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    padroes: list[_PadraoBruto] = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class Padrao:
    tipo: TipoAto
    regex: re.Pattern[str]
    max_caracteres: int


def expandir(regex: str) -> str:
    return regex.replace("{num}", _NUM).replace("{sigla}", _SIGLA)


def carregar_padroes(caminho: Path = ARQUIVO_PADRAO) -> tuple[Padrao, ...]:
    """Lê e compila os padrões. Regex inválida falha aqui, não no meio da segmentação."""
    bruto = _Arquivo.model_validate(yaml.safe_load(caminho.read_text(encoding="utf-8")))
    padroes: list[Padrao] = []
    for p in bruto.padroes:
        try:
            compilado = re.compile(expandir(p.regex))
        except re.error as erro:
            raise ValueError(f"regex inválida em {caminho}: {p.regex!r}: {erro}") from erro
        padroes.append(Padrao(p.tipo, compilado, p.max_caracteres))
    return tuple(padroes)


@cache
def padroes_padrao() -> tuple[Padrao, ...]:
    return carregar_padroes()


def parece_frase(linha: str) -> bool:
    """Linha que é texto corrido ou citação, não cabeçalho:

    - começa com letra minúscula ("decreto nº 1.061, de" é continuação de frase);
    - termina em ":" ou "," ("Lei Complementar 42/2000, à servidora:" cita outro ato);
    - é longa e tem a maioria das letras em minúsculas.
    """
    texto = linha.strip()
    letras = [c for c in texto if c.isalpha()]
    if not letras:
        return False
    if letras[0].islower() or texto.endswith((":", ",")):
        return True
    if len(texto) <= MAX_CARACTERES_MINUSCULAS:
        return False
    return sum(c.isupper() for c in letras) / len(letras) < FRACAO_MAIUSCULAS_MINIMA


def classificar(linha: str, padroes: tuple[Padrao, ...] | None = None) -> TipoAto | None:
    """Tipo do ato que começa nesta linha, ou `None` se ela não é cabeçalho (R04.3, R04.6)."""
    normalizada = normalizar_linha(linha)
    if not normalizada or parece_frase(linha):
        return None
    for padrao in padroes if padroes is not None else padroes_padrao():
        if len(normalizada) <= padrao.max_caracteres and padrao.regex.match(normalizada):
            return padrao.tipo
    return None
