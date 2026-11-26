"""Fonte `dionet` (ADR 0010, R05.1, R05.2, R05.4), sem rede: httpx.MockTransport."""

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest

from diarios_pipeline.ingestao.dionet import Dionet, converter
from diarios_pipeline.ingestao.fonte import FonteDiarios
from diarios_pipeline.ingestao.fontes import criar_fonte
from diarios_pipeline.ingestao.http import FonteHttpError
from diarios_pipeline.ingestao.municipios import MunicipioConfig

RIO = MunicipioConfig(
    id="3304557",
    nome="Rio de Janeiro",
    uf="RJ",
    desde=date(2025, 11, 1),
    fonte="dionet",
    url_base="https://doweb.teste",
)

# Resposta real de 2025-11-03 (doweb.rio.rj.gov.br), reduzida.
DIA_COM_EDICAO = {
    "erro": False,
    "msg": "",
    "data": "2025-11-03",
    "itens": [
        {"id": "7656", "data": "03/11/2025", "suplemento": 1, "numero": "158", "paginas": "1"},
        {"id": "7655", "data": "03/11/2025", "suplemento": 0, "numero": "158", "paginas": "164"},
    ],
}
DIA_SEM_EDICAO = {"erro": True, "msg": "Edição não existente!", "data": "2025-11-02", "itens": []}


def _fonte(
    responder: Callable[[httpx.Request], httpx.Response],
) -> tuple[Dionet, list[float]]:
    esperas: list[float] = []
    fonte = Dionet(RIO, transporte=httpx.MockTransport(responder), dormir=esperas.append)
    return fonte, esperas


def _por_dia(dias: dict[str, Any]) -> Callable[[httpx.Request], httpx.Response]:
    def responder(r: httpx.Request) -> httpx.Response:
        dia = r.url.path.rsplit("/", 1)[-1].removesuffix(".json")
        return httpx.Response(200, json=dias.get(dia, DIA_SEM_EDICAO))

    return responder


def test_r05_1_dionet_implementa_protocol_e_e_escolhida_pela_config() -> None:
    fonte: FonteDiarios = _fonte(_por_dia({}))[0]
    assert list(fonte.listar(["3304557"], date(2025, 11, 2), date(2025, 11, 2))) == []
    assert isinstance(criar_fonte(RIO), Dionet)


def test_r05_2_consulta_um_dia_por_requisicao_no_endpoint_da_plataforma() -> None:
    caminhos: list[str] = []

    def responder(r: httpx.Request) -> httpx.Response:
        caminhos.append(r.url.path)
        assert r.headers["user-agent"].startswith("diarios-rag/0.0 (+")
        return httpx.Response(200, json=DIA_SEM_EDICAO)

    fonte, _ = _fonte(responder)
    list(fonte.listar(["3304557"], date(2025, 10, 31), date(2025, 11, 2)))
    assert caminhos == [
        f"/apifront/portal/edicoes/edicoes_from_data/{d}.json"
        for d in ("2025-10-31", "2025-11-01", "2025-11-02")
    ]


def test_r05_4_edicoes_com_fonte_id_estavel_e_suplemento_como_extra() -> None:
    fonte, _ = _fonte(_por_dia({"2025-11-03": DIA_COM_EDICAO}))
    edicoes = list(fonte.listar(["3304557"], date(2025, 11, 2), date(2025, 11, 3)))
    assert [(e.id, e.extra, e.numero_edicao) for e in edicoes] == [
        ("dionet:3304557:7655", False, "158"),
        ("dionet:3304557:7656", True, "158"),
    ]
    normal = edicoes[0]
    assert normal.url_pdf == "https://doweb.teste/portal/edicoes/download/7655"
    assert normal.data == date(2025, 11, 3)
    assert (normal.municipio_nome, normal.uf, normal.url_txt) == ("Rio de Janeiro", "RJ", None)


def test_r05_4_listagem_e_deterministica() -> None:
    invertido = {**DIA_COM_EDICAO, "itens": list(reversed(DIA_COM_EDICAO["itens"]))}  # type: ignore[call-overload]
    assert converter(invertido, RIO, "https://doweb.teste", date(2025, 11, 3)) == converter(
        DIA_COM_EDICAO, RIO, "https://doweb.teste", date(2025, 11, 3)
    )


@pytest.mark.parametrize(
    "corpo",
    [
        [],
        {"itens": []},
        {"erro": False, "itens": {"id": "1"}},
        {"erro": False, "itens": [{"id": "x/1"}]},
    ],
)
def test_r05_2_resposta_fora_do_esquema_falha_com_clareza(corpo: Any) -> None:
    with pytest.raises(FonteHttpError):
        converter(corpo, RIO, "https://doweb.teste", date(2025, 11, 3))


def test_r05_2_backoff_em_5xx_vale_para_a_dionet() -> None:
    respostas = iter([httpx.Response(503), httpx.Response(200, json=DIA_SEM_EDICAO)])
    fonte, esperas = _fonte(lambda r: next(respostas))
    list(fonte.listar(["3304557"], date(2025, 11, 2), date(2025, 11, 2)))
    assert esperas == [1.0]


def test_dionet_atende_so_o_proprio_municipio() -> None:
    fonte, _ = _fonte(_por_dia({}))
    with pytest.raises(ValueError, match="3304557"):
        list(fonte.listar(["3303906"], date(2025, 11, 2), date(2025, 11, 2)))


def test_dionet_sem_ate_vai_ate_hoje() -> None:
    dias: list[str] = []

    def responder(r: httpx.Request) -> httpx.Response:
        dias.append(r.url.path.rsplit("/", 1)[-1])
        return httpx.Response(200, json=DIA_SEM_EDICAO)

    fonte = Dionet(RIO, transporte=httpx.MockTransport(responder), hoje=lambda: date(2025, 11, 3))
    list(fonte.listar(["3304557"], date(2025, 11, 2)))
    assert dias == ["2025-11-02.json", "2025-11-03.json"]


def test_r05_13_baixa_pdf_e_recusa_o_que_nao_e_pdf(tmp_path: Path) -> None:
    [edicao, _] = converter(DIA_COM_EDICAO, RIO, "https://doweb.teste", date(2025, 11, 3))
    fonte, _ = _fonte(lambda r: httpx.Response(200, content=b"%PDF-1.5 x"))
    caminho = fonte.baixar(edicao, tmp_path)
    assert caminho.name == "dionet_3304557_7655.pdf"
    assert caminho.read_bytes() == b"%PDF-1.5 x"

    html, _ = _fonte(lambda r: httpx.Response(200, content=b"<html>login</html>"))
    with pytest.raises(FonteHttpError, match="não é PDF"):
        html.baixar(edicao, tmp_path / "outra")
    assert not (tmp_path / "outra" / caminho.name).exists()


@pytest.mark.integration
def test_integracao_dionet_rio_lista_e_baixa_uma_edicao(tmp_path: Path) -> None:
    """Contra doweb.rio.rj.gov.br: um dia útil e o suplemento de 1 página."""
    rio = RIO.model_copy(update={"url_base": "https://doweb.rio.rj.gov.br"})
    fonte = Dionet(rio)
    try:
        edicoes = list(fonte.listar(["3304557"], date(2025, 11, 3), date(2025, 11, 3)))
        assert {e.fonte_id for e in edicoes} >= {"3304557:7655", "3304557:7656"}
        suplemento = next(e for e in edicoes if e.extra)
        assert fonte.baixar(suplemento, tmp_path).read_bytes().startswith(b"%PDF")
    finally:
        fonte.fechar()
