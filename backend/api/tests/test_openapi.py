"""R00.4: OpenAPI determinístico com `operationId` estáveis."""

import json

from diarios_api import openapi

OPERATION_IDS = {
    ("get", "/search"): "buscar",
    ("get", "/atos/{ato_id}"): "obter_ato",
    ("get", "/municipios"): "listar_municipios",
    ("get", "/alertas/temas"): "listar_temas_alerta",
    ("get", "/eval/summary"): "resumo_avaliacao",
    ("get", "/health"): "saude",
}


def test_r00_4_geracao_e_deterministica() -> None:
    assert openapi.gerar() == openapi.gerar()


def test_r00_4_operation_ids_estaveis() -> None:
    esquema = json.loads(openapi.gerar())
    obtidos = {
        (metodo, rota): op["operationId"]
        for rota, ops in esquema["paths"].items()
        for metodo, op in ops.items()
    }
    assert obtidos == OPERATION_IDS


def test_r00_4_arquivo_versionado_esta_atualizado() -> None:
    assert openapi.main(["--check"]) == 0


def test_r00_3_esquemas_vem_do_contrato() -> None:
    nomes = set(json.loads(openapi.gerar())["components"]["schemas"])
    assert {"RespostaBusca", "AtoDetalhe", "ErroAPI", "CamposLicitacao", "CamposContrato"} <= nomes
