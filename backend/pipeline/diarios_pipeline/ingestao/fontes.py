"""Escolha da fonte de cada município, a partir de `config/municipios.yml` (ADR 0010)."""

from typing import assert_never

from diarios_pipeline.ingestao.fonte import FonteDiarios
from diarios_pipeline.ingestao.municipios import MunicipioConfig


def criar_fonte(municipio: MunicipioConfig) -> FonteDiarios:
    """Instancia o adaptador configurado para o município."""
    if municipio.fonte == "dionet":
        from diarios_pipeline.ingestao.dionet import Dionet

        return Dionet(municipio)
    if municipio.fonte == "petropolis":
        from diarios_pipeline.ingestao.petropolis import Petropolis

        return Petropolis(municipio)
    assert_never(municipio.fonte)
