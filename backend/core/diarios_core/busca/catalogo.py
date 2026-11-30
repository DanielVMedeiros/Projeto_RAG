"""Leituras do índice fora da busca: detalhe do ato e cobertura por município (spec 02).

Só consultas parametrizadas (R02.14). A conexão é a do índice, aberta somente para leitura.
"""

import json
import sqlite3
from datetime import date
from typing import Literal, cast

from pydantic import TypeAdapter, ValidationError

from diarios_core.contrato import (
    AtoDetalhe,
    EdicaoResumo,
    Municipio,
    MunicipioCobertura,
    TipoAto,
)
from diarios_core.schemas.atos import CamposExtraidos

_CAMPOS: TypeAdapter[CamposExtraidos] = TypeAdapter(CamposExtraidos)
_METODOS = ("nativo", "ocr", "misto")


def campos_de_json(bruto: str | None) -> CamposExtraidos | None:
    """Campos extraídos gravados no índice; JSON ausente ou inválido vira `None`."""
    if not bruto:
        return None
    try:
        return _CAMPOS.validate_python(json.loads(bruto))
    except (ValueError, ValidationError):
        return None


def obter_ato(conexao: sqlite3.Connection, ato_id: str) -> AtoDetalhe | None:
    linha = conexao.execute(
        """
        SELECT a.id, a.titulo, a.tipo, a.texto, a.pagina_inicio, a.pagina_fim, a.campos_json,
               e.id, e.municipio_id, e.municipio_nome, e.uf, e.data, e.numero_edicao, e.extra,
               e.url_pdf, e.qualidade_texto, e.metodo_extracao
        FROM atos a JOIN edicoes e ON e.id = a.edicao_id
        WHERE a.id = ?
        """,
        (ato_id,),
    ).fetchone()
    if linha is None:
        return None
    (id_, titulo, tipo, texto, pag_ini, pag_fim, campos, ed_id, mun_id, mun_nome, uf, data,
     numero, extra, url_pdf, qualidade, metodo) = linha  # fmt: skip
    # Edição sem método registrado veio de texto nativo (o OCR sempre grava o seu).
    metodo_extracao = metodo if metodo in _METODOS else "nativo"
    return AtoDetalhe(
        ato_id=str(id_),
        titulo=titulo,
        tipo=TipoAto(tipo),
        municipio=Municipio(id=str(mun_id), nome=str(mun_nome), uf=uf),
        pagina_inicio=int(pag_ini),
        pagina_fim=int(pag_fim),
        texto=str(texto),
        campos=campos_de_json(campos),
        edicao=EdicaoResumo(
            id=str(ed_id),
            data=date.fromisoformat(str(data)),
            numero_edicao=numero,
            extra=bool(extra),
            url_pdf=str(url_pdf).split("#", 1)[0],
            qualidade_texto=qualidade,
            metodo_extracao=cast(Literal["nativo", "ocr", "misto"], metodo_extracao),
        ),
    )


def cobertura_municipios(conexao: sqlite3.Connection) -> list[MunicipioCobertura]:
    """Atos indexados e intervalo de datas por município, em ordem de nome."""
    linhas = conexao.execute(
        """
        SELECT e.municipio_id, e.municipio_nome, e.uf, COUNT(a.id), MIN(e.data), MAX(e.data)
        FROM atos a JOIN edicoes e ON e.id = a.edicao_id
        GROUP BY e.municipio_id, e.municipio_nome, e.uf
        ORDER BY e.municipio_nome, e.municipio_id
        """
    ).fetchall()
    return [
        MunicipioCobertura(
            municipio=Municipio(id=str(mid), nome=str(nome), uf=uf),
            n_atos=int(n),
            data_min=date.fromisoformat(str(dmin)),
            data_max=date.fromisoformat(str(dmax)),
        )
        for mid, nome, uf, n, dmin, dmax in linhas
    ]
