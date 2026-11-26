"""Fonte `dionet`: diários oficiais publicados na plataforma DIONET (IONEWS). ADR 0010.

O Rio de Janeiro (doweb.rio.rj.gov.br) usa essa plataforma, e outros municípios
também. Formato conferido em 2026-11-26 contra o Rio:

    GET {url_base}/apifront/portal/edicoes/edicoes_from_data/AAAA-MM-DD.json
    -> {"erro": false, "itens": [{"id": "7655", "numero": "158", "suplemento": 0,
        "paginas": "164", ...}]}
       ou {"erro": true, "msg": "Edição não existente!", "itens": []} sem edição no dia
    PDF: GET {url_base}/portal/edicoes/download/{id}

A listagem é por dia (uma requisição por data). O `id` da plataforma é estável, então
`fonte_id = {municipio_id}:{id}`.
"""

from collections.abc import Callable, Iterator, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from diarios_pipeline.ingestao.fonte import EdicaoFonte, dias_no_periodo
from diarios_pipeline.ingestao.http import ClienteHttp, FonteHttpError
from diarios_pipeline.ingestao.municipios import MunicipioConfig


def converter(
    corpo: Any, municipio: MunicipioConfig, url_base: str, dia: date
) -> list[EdicaoFonte]:
    """Converte a resposta de um dia em edições, ordenadas por (suplemento, id)."""
    if not isinstance(corpo, dict) or "erro" not in corpo:
        raise FonteHttpError(f"resposta da DIONET fora do esquema esperado em {dia}")
    itens = corpo.get("itens") or []
    if corpo["erro"] or not itens:
        return []
    if not isinstance(itens, list):
        raise FonteHttpError(f"`itens` da DIONET não é lista em {dia}")
    for item in itens:
        if not isinstance(item, dict) or not str(item.get("id", "")).strip().isdigit():
            raise FonteHttpError(f"id de edição inválido na DIONET em {dia}")
    edicoes: list[EdicaoFonte] = []
    for item in sorted(itens, key=lambda i: (int(i.get("suplemento") or 0), int(i["id"]))):
        id_plataforma = str(item["id"]).strip()
        numero = str(item.get("numero") or "").strip() or None
        edicoes.append(
            EdicaoFonte(
                fonte="dionet",
                fonte_id=f"{municipio.id}:{id_plataforma}",
                municipio_id=municipio.id,
                municipio_nome=municipio.nome,
                uf=municipio.uf,
                data=dia,
                numero_edicao=numero,
                extra=int(item.get("suplemento") or 0) == 1,
                url_pdf=f"{url_base}/portal/edicoes/download/{id_plataforma}",
            )
        )
    return edicoes


class Dionet:
    """Fonte `dionet` para um município."""

    def __init__(
        self,
        municipio: MunicipioConfig,
        *,
        transporte: httpx.BaseTransport | None = None,
        dormir: Callable[[float], None] | None = None,
        hoje: Callable[[], date] = date.today,
    ) -> None:
        if not municipio.url_base:
            raise ValueError(f"município {municipio.id} usa a fonte dionet e não tem url_base")
        self._municipio = municipio
        self._url_base = municipio.url_base.rstrip("/")
        self._http = ClienteHttp(transporte=transporte, dormir=dormir)
        self._hoje = hoje

    def fechar(self) -> None:
        self._http.fechar()

    def listar(
        self, territorios: Sequence[str], desde: date, ate: date | None = None
    ) -> Iterator[EdicaoFonte]:
        """Edições do município no período, por data crescente."""
        if list(territorios) != [self._municipio.id]:
            raise ValueError(f"esta fonte atende só o município {self._municipio.id}")
        for dia in dias_no_periodo(desde, ate or self._hoje()):
            url = (
                f"{self._url_base}/apifront/portal/edicoes/edicoes_from_data/{dia.isoformat()}.json"
            )
            yield from converter(self._http.get(url).json(), self._municipio, self._url_base, dia)

    def baixar(self, edicao: EdicaoFonte, destino: Path) -> Path:
        return self._http.baixar_pdf(edicao, destino)
