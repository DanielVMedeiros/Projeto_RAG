"""Carregador de `config/municipios.yml` (R05.3)."""

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

# Fontes de diário com adaptador (ADR 0010). Todas leem o site oficial, a partir de `url_base`.
Fonte = Literal["dionet", "petropolis"]


class MunicipioConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^\d{7}$")  # código IBGE com 7 dígitos
    nome: str = Field(min_length=1)
    uf: str = Field(pattern=r"^[A-Z]{2}$")
    desde: date
    fonte: Fonte
    url_base: str = Field(pattern=r"^https://[^\s/]+(/[^\s]*)?$")


class ConfigMunicipios(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    municipios: list[MunicipioConfig] = Field(default_factory=list)


def carregar_municipios(caminho: Path) -> dict[str, MunicipioConfig]:
    """Lê e valida o arquivo. Devolve os municípios por id; ids repetidos são erro."""
    bruto = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    config = ConfigMunicipios.model_validate(bruto)
    por_id: dict[str, MunicipioConfig] = {}
    for municipio in config.municipios:
        if municipio.id in por_id:
            raise ValueError(f"município repetido em {caminho}: {municipio.id}")
        por_id[municipio.id] = municipio
    return por_id
