"""Fonte `petropolis` (ADR 0010, R05.1, R05.2, R05.4), sem rede: httpx.MockTransport."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx
import pytest

from diarios_pipeline.ingestao.fonte import FonteDiarios
from diarios_pipeline.ingestao.fontes import criar_fonte
from diarios_pipeline.ingestao.http import FonteHttpError
from diarios_pipeline.ingestao.municipios import MunicipioConfig
from diarios_pipeline.ingestao.petropolis import Petropolis, converter

BASE = "https://www.petropolis.teste/gap/diario-oficial"
PETROPOLIS = MunicipioConfig(
    id="3303906",
    nome="Petrópolis",
    uf="RJ",
    desde=date(2025, 11, 1),
    fonte="petropolis",
    url_base=BASE,
)


def _pagina(dia_br: str, *edicoes: tuple[str, str, str]) -> str:
    """Página no formato real do site (trechos de 2025-11-03 e 2025-09-30)."""
    links = "".join(
        f'<a href="/gap/diario-oficial/diarios/{caminho}/{numero}.pdf"\n'
        '    class="btn btn-outline-danger mt-2 mt-md-0 ml-md-2" target="_blank"><i\n'
        f'    class="far fa-file-pdf"></i> D.O. Nº {numero} <small>{rotulo}</small></a>'
        for caminho, numero, rotulo in edicoes
    )
    return f"""<html><body>
    <a href="/gap/diario-oficial/publicacoes/view/4413">Publicação</a>
    <h5 class="text-secondary-emphasis mb-0 text-center text-md-left">
        Publicações do dia <strong>{dia_br}</strong>
    </h5>
    <div class="col-12 col-md-4 text-center text-md-right">{links}</div></body></html>"""


def _fonte(responder: Callable[[httpx.Request], httpx.Response]) -> Petropolis:
    return Petropolis(PETROPOLIS, transporte=httpx.MockTransport(responder), dormir=lambda s: None)


def test_r05_1_petropolis_implementa_protocol_e_e_escolhida_pela_config() -> None:
    fonte: FonteDiarios = _fonte(lambda r: httpx.Response(200, text=_pagina("02/11/2025")))
    assert list(fonte.listar(["3303906"], date(2025, 11, 2), date(2025, 11, 2))) == []
    assert isinstance(criar_fonte(PETROPOLIS), Petropolis)


def test_r05_2_consulta_um_dia_por_requisicao() -> None:
    pedidos: list[str] = []

    def responder(r: httpx.Request) -> httpx.Response:
        pedidos.append(r.url.params["data"])
        assert r.url.path == "/gap/diario-oficial"
        d = date.fromisoformat(r.url.params["data"])
        return httpx.Response(200, text=_pagina(d.strftime("%d/%m/%Y")))

    list(_fonte(responder).listar(["3303906"], date(2025, 10, 31), date(2025, 11, 2)))
    assert pedidos == ["2025-10-31", "2025-11-01", "2025-11-02"]


def test_r05_4_edicao_normal_e_suplemento() -> None:
    pagina = _pagina(
        "30/09/2025", ("2025/setembro", "7253", "Suplemento"), ("2025/setembro", "7252", "")
    )
    edicoes = converter(pagina, PETROPOLIS, BASE, date(2025, 9, 30))
    assert [(e.id, e.extra, e.numero_edicao) for e in edicoes] == [
        ("petropolis:3303906:7252", False, "7252"),
        ("petropolis:3303906:7253", True, "7253"),
    ]
    assert edicoes[0].url_pdf == (
        "https://www.petropolis.teste/gap/diario-oficial/diarios/2025/setembro/7252.pdf"
    )
    assert (edicoes[0].municipio_nome, edicoes[0].uf, edicoes[0].data) == (
        "Petrópolis",
        "RJ",
        date(2025, 9, 30),
    )


def test_r05_4_link_repetido_na_pagina_vira_uma_edicao() -> None:
    edicao = ("2025/novembro", "7275", "")
    assert (
        len(converter(_pagina("03/11/2025", edicao, edicao), PETROPOLIS, BASE, date(2025, 11, 3)))
        == 1
    )


@pytest.mark.parametrize(
    ("pagina", "erro"),
    [
        ("<html>manutenção</html>", "cabeçalho"),
        (_pagina("23/11/2026", ("2026/novembro", "7530", "")), "mostra 2026-11-23"),
        (
            _pagina("03/11/2025", ("2025/novembro", "7275", "")).replace("Nº 7275", "Nº 7276"),
            "difere",
        ),
        (_pagina("03/11/2025", ("2025/novembro", "7275", "")).replace("<small>", "<b>"), "rótulo"),
    ],
)
def test_r05_2_pagina_fora_do_formato_falha_com_clareza(pagina: str, erro: str) -> None:
    with pytest.raises(FonteHttpError, match=erro):
        converter(pagina, PETROPOLIS, BASE, date(2025, 11, 3))


def test_r05_13_baixa_pdf(tmp_path: Path) -> None:
    [edicao] = converter(
        _pagina("03/11/2025", ("2025/novembro", "7275", "")), PETROPOLIS, BASE, date(2025, 11, 3)
    )
    fonte = _fonte(lambda r: httpx.Response(200, content=b"%PDF-1.4 x"))
    caminho = fonte.baixar(edicao, tmp_path)
    assert caminho.name == "petropolis_3303906_7275.pdf"


def test_petropolis_atende_so_o_proprio_municipio() -> None:
    with pytest.raises(ValueError, match="3303906"):
        list(_fonte(lambda r: httpx.Response(500)).listar(["3304557"], date(2025, 11, 3)))


@pytest.mark.integration
def test_integracao_petropolis_lista_e_baixa_uma_edicao(tmp_path: Path) -> None:
    """Contra petropolis.rj.gov.br: um dia com edição e um domingo sem."""
    real = PETROPOLIS.model_copy(
        update={"url_base": "https://www.petropolis.rj.gov.br/gap/diario-oficial"}
    )
    fonte = Petropolis(real)
    try:
        edicoes = list(fonte.listar(["3303906"], date(2025, 11, 2), date(2025, 11, 3)))
        assert [e.fonte_id for e in edicoes] == ["3303906:7275"]
        assert fonte.baixar(edicoes[0], tmp_path).read_bytes().startswith(b"%PDF")
    finally:
        fonte.fechar()
