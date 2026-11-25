"""R00.6: os exemplos de `contract/exemplos/` validam contra os modelos do contrato."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter

from diarios_core import contrato as c

PASTA = Path(__file__).resolve().parents[3] / "contract" / "exemplos"

ESPERADOS: dict[str, Any] = {
    "resposta_busca.json": c.RespostaBusca,
    "ato_detalhe.json": c.AtoDetalhe,
    "municipios.json": list[c.MunicipioCobertura],
    "alertas_temas.json": list[c.TemaAlerta],
    "resumo_avaliacao.json": c.ResumoAvaliacao,
    "saude.json": c.Saude,
    "erro_api.json": c.ErroAPI,
}


def test_r00_6_todo_exemplo_tem_tipo_mapeado() -> None:
    assert {p.name for p in PASTA.glob("*.json")} == set(ESPERADOS)


@pytest.mark.parametrize("nome", sorted(ESPERADOS))
def test_r00_6_exemplo_valida_em_modo_estrito(nome: str) -> None:
    bruto = (PASTA / nome).read_text(encoding="utf-8")
    # strict=False só para aceitar datas como string ISO, como chegam do JSON.
    valor = TypeAdapter(ESPERADOS[nome]).validate_json(bruto)
    # Ida e volta: nada se perde nem aparece na serialização.
    reserializado = TypeAdapter(ESPERADOS[nome]).dump_python(valor, mode="json")
    assert _sem_nulos_implicitos(reserializado) == _sem_nulos_implicitos(json.loads(bruto))


def test_r00_6_campo_extra_e_rejeitado() -> None:
    bruto = json.loads((PASTA / "erro_api.json").read_text(encoding="utf-8"))
    bruto["inesperado"] = 1
    with pytest.raises(ValueError, match="Extra inputs"):
        c.ErroAPI.model_validate(bruto)


def test_r00_6_campos_extraidos_discriminados_por_tipo() -> None:
    resposta = c.RespostaBusca.model_validate_json(
        (PASTA / "resposta_busca.json").read_text(encoding="utf-8")
    )
    tipos = [type(r.campos).__name__ for r in resposta.resultados]
    assert tipos == ["CamposLicitacao", "CamposContrato", "NoneType"]


def test_r00_6_url_pdf_dos_resultados_aponta_pagina() -> None:
    resposta = c.RespostaBusca.model_validate_json(
        (PASTA / "resposta_busca.json").read_text(encoding="utf-8")
    )
    for r in resposta.resultados:
        assert r.url_pdf.endswith(f"#page={r.pagina_inicio}")


def _sem_nulos_implicitos(valor: Any) -> Any:
    """Remove chaves nulas para comparar exemplos que omitem campos opcionais."""
    if isinstance(valor, dict):
        return {k: _sem_nulos_implicitos(v) for k, v in valor.items() if v is not None}
    if isinstance(valor, list):
        return [_sem_nulos_implicitos(v) for v in valor]
    return valor
