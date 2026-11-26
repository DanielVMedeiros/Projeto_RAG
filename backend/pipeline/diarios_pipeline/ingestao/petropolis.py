"""Fonte `petropolis`: Diário Oficial de Petrópolis (RJ), direto do site. ADR 0010.

Formato conferido em 2026-11-26:

    GET {url_base}?data=AAAA-MM-DD   (url_base = https://www.petropolis.rj.gov.br/gap/diario-oficial)
    -> HTML com "Publicações do dia <strong>DD/MM/AAAA</strong>" e, se houve edição,
       <a href="/gap/diario-oficial/diarios/AAAA/<mês>/NNNN.pdf" ...>
         ... D.O. Nº NNNN <small>Suplemento</small></a>   (<small> vazio na edição normal)

Sem edição no dia, a página traz o cabeçalho da data e nenhum link. O cabeçalho é
conferido: se a página não mostrar a data pedida, o formato mudou e a listagem falha
em vez de gravar edições no dia errado. O número do D.O. é sequencial e único, então
`fonte_id = {municipio_id}:{numero}`.
"""

import html
import re
from collections.abc import Callable, Iterator, Sequence
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from diarios_pipeline.ingestao.fonte import EdicaoFonte, dias_no_periodo
from diarios_pipeline.ingestao.http import ClienteHttp, FonteHttpError
from diarios_pipeline.ingestao.municipios import MunicipioConfig

_CABECALHO = re.compile(r"Publica\S*\s+do\s+dia\s*<strong>\s*(\d{2})/(\d{2})/(\d{4})\s*</strong>")
_EDICAO = re.compile(
    r'<a\s+href="(?P<href>/gap/diario-oficial/diarios/\d{4}/[^"/]+/(?P<arquivo>\d+)\.pdf)"'
    r"[^>]*>(?P<corpo>.*?)</a>",
    re.DOTALL,
)
_ROTULO = re.compile(r"D\.O\.\s*N\S*\s*(?P<numero>\d+)\s*<small>(?P<rotulo>[^<]*)</small>")


def converter(
    pagina: str, municipio: MunicipioConfig, url_base: str, dia: date
) -> list[EdicaoFonte]:
    """Extrai as edições de um dia da página HTML, ordenadas por número."""
    cabecalho = _CABECALHO.search(pagina)
    if cabecalho is None:
        raise FonteHttpError(f"página do D.O. de Petrópolis sem o cabeçalho da data ({dia})")
    d, m, a = (int(x) for x in cabecalho.groups())
    if date(a, m, d) != dia:
        raise FonteHttpError(f"página do D.O. de Petrópolis mostra {a}-{m:02d}-{d:02d}, não {dia}")
    origem = "{0.scheme}://{0.netloc}".format(urlsplit(url_base))
    por_numero: dict[str, EdicaoFonte] = {}
    for link in _EDICAO.finditer(pagina):
        rotulo = _ROTULO.search(link["corpo"])
        if rotulo is None:
            raise FonteHttpError(f"link de edição sem o rótulo D.O. Nº em {dia}")
        numero = rotulo["numero"]
        if numero != link["arquivo"]:
            raise FonteHttpError(f"número do D.O. ({numero}) difere do arquivo em {dia}")
        extra = html.unescape(rotulo["rotulo"]).strip().lower() in {"suplemento", "extra"}
        por_numero.setdefault(
            numero,
            EdicaoFonte(
                fonte="petropolis",
                fonte_id=f"{municipio.id}:{numero}",
                municipio_id=municipio.id,
                municipio_nome=municipio.nome,
                uf=municipio.uf,
                data=dia,
                numero_edicao=numero,
                extra=extra,
                url_pdf=origem + link["href"],
            ),
        )
    return [por_numero[n] for n in sorted(por_numero, key=int)]


class Petropolis:
    """Fonte `petropolis`."""

    def __init__(
        self,
        municipio: MunicipioConfig,
        *,
        transporte: httpx.BaseTransport | None = None,
        dormir: Callable[[float], None] | None = None,
        hoje: Callable[[], date] = date.today,
    ) -> None:
        if not municipio.url_base:
            raise ValueError(f"município {municipio.id} usa a fonte petropolis e não tem url_base")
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
            resposta = self._http.get(self._url_base, [("data", dia.isoformat())])
            yield from converter(resposta.text, self._municipio, self._url_base, dia)

    def baixar(self, edicao: EdicaoFonte, destino: Path) -> Path:
        return self._http.baixar_pdf(edicao, destino)
