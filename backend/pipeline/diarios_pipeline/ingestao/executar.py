"""Orquestração da ingestão de um município (fluxo da spec 05).

listar -> (pular?) -> baixar -> sha256 -> extrair -> (OCR?) -> mascarar -> gravar,
e ao fim da execução a qualidade das edições processadas (R05.7).

Quando pular sem baixar: a edição já está no warehouse com a mesma URL e a mesma
`versao_ingestao`. Isso deixa a segunda execução em segundos. Com `reprocessar`, ou
se a URL mudou, o PDF é baixado e o sha256 decide: igual, só os metadados são
atualizados; diferente, as páginas são refeitas e os atos marcados (R05.4).
"""

import hashlib
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

from diarios_pipeline.ingestao import gravacao, qualidade
from diarios_pipeline.ingestao.fonte import EdicaoFonte, FonteDiarios
from diarios_pipeline.ingestao.mascaramento import mascarar_cpf
from diarios_pipeline.ingestao.ocr import MetodoExtracao, extrair_com_ocr
from diarios_pipeline.ingestao.texto_pdf import extrair_paginas, precisa_ocr
from diarios_pipeline.logs import registrar

# Suba quando mudar uma regra de extração de texto: as edições são reprocessadas.
VERSAO_INGESTAO = "1"
FRACAO_MAXIMA_FALHAS = 0.2  # R05.12

Extrator = Callable[[Path], tuple[list[str], MetodoExtracao]]


def extrair_texto(caminho_pdf: Path) -> tuple[list[str], MetodoExtracao]:
    """Texto nativo; se a edição parecer escaneada, OCR e nova extração (R05.6)."""
    paginas = extrair_paginas(caminho_pdf)
    if precisa_ocr(paginas):
        return extrair_com_ocr(caminho_pdf, paginas)
    return paginas, "nativo"


@dataclass
class Relatorio:
    listadas: int = 0
    processadas: int = 0
    puladas: int = 0
    sem_mudanca: int = 0  # baixadas de novo, mas com o mesmo sha256
    falhas: int = 0
    cpfs_mascarados: int = 0
    baixa_qualidade: int = 0
    ids_processados: list[str] = field(default_factory=list)

    @property
    def tentadas(self) -> int:
        return self.processadas + self.sem_mudanca + self.falhas

    @property
    def falhou_demais(self) -> bool:
        """R05.12: mais de 20% das edições tentadas falharam."""
        return self.tentadas > 0 and self.falhas / self.tentadas > FRACAO_MAXIMA_FALHAS


def _sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for pedaco in iter(lambda: arquivo.read(1 << 16), b""):
            h.update(pedaco)
    return h.hexdigest()


def _deve_pular(estado: gravacao.EstadoEdicao | None, edicao: EdicaoFonte) -> bool:
    return (
        estado is not None
        and estado.url_pdf == edicao.url_pdf
        and estado.versao_ingestao == VERSAO_INGESTAO
    )


def _processar(
    edicao: EdicaoFonte,
    fonte: FonteDiarios,
    conexao: sqlite3.Connection,
    pasta_pdfs: Path,
    extrator: Extrator,
    reprocessar: bool,
    relatorio: Relatorio,
) -> None:
    inicio = time.perf_counter()
    estado = gravacao.estado_edicao(conexao, edicao.id)
    if not reprocessar and _deve_pular(estado, edicao):
        relatorio.puladas += 1
        return
    caminho = fonte.baixar(edicao, pasta_pdfs)
    sha = _sha256(caminho)
    if (
        not reprocessar
        and estado is not None
        and estado.pdf_sha256 == sha
        and estado.versao_ingestao == VERSAO_INGESTAO
    ):
        gravacao.atualizar_metadados(conexao, edicao)
        relatorio.sem_mudanca += 1
        registrar("edicao_sem_mudanca", edicao_id=edicao.id)
        return
    paginas, metodo = extrator(caminho)
    mascaradas: list[str] = []
    cpfs = 0
    for texto in paginas:
        limpo, n = mascarar_cpf(texto)
        mascaradas.append(limpo)
        cpfs += n
    gravacao.gravar_edicao(
        conexao,
        gravacao.EdicaoExtraida(
            edicao=edicao,
            pdf_sha256=sha,
            paginas=mascaradas,
            metodo_extracao=metodo,
            versao_ingestao=VERSAO_INGESTAO,
            ingerida_em=datetime.now(UTC).isoformat(timespec="seconds"),
        ),
    )
    relatorio.processadas += 1
    relatorio.cpfs_mascarados += cpfs
    relatorio.ids_processados.append(edicao.id)
    registrar(
        "edicao_ingerida",
        edicao_id=edicao.id,
        metodo=metodo,
        n_paginas=len(paginas),
        cpfs_mascarados=cpfs,
        duracao_s=round(time.perf_counter() - inicio, 3),
    )


def avaliar_qualidade(
    conexao: sqlite3.Connection,
    ids: list[str],
    limiar: float = qualidade.LIMIAR_PADRAO,
) -> dict[str, float]:
    """Calcula e grava `qualidade_texto` das edições, com o vocabulário do corpus nativo."""
    if not ids:
        return {}
    vocabulario = qualidade.construir_vocabulario(gravacao.textos_nativos_por_edicao(conexao))
    notas = {
        i: qualidade.qualidade_texto(gravacao.texto_da_edicao(conexao, i), vocabulario) for i in ids
    }
    gravacao.gravar_qualidade(conexao, notas)
    for edicao_id, nota in notas.items():
        registrar("edicao_qualidade", edicao_id=edicao_id, qualidade=nota, abaixo=nota < limiar)
    return notas


def ingerir(
    fonte: FonteDiarios,
    conexao: sqlite3.Connection,
    municipio_id: str,
    desde: date,
    *,
    ate: date | None = None,
    pasta_pdfs: Path,
    limite: int | None = None,
    reprocessar: bool = False,
    extrator: Extrator = extrair_texto,
    limiar_qualidade: float = qualidade.LIMIAR_PADRAO,
) -> Relatorio:
    """Ingere as edições de um município. Uma falha isolada não para a execução."""
    pasta_pdfs.mkdir(parents=True, exist_ok=True)
    relatorio = Relatorio()
    for edicao in fonte.listar([municipio_id], desde, ate):
        if limite is not None and relatorio.listadas >= limite:
            break
        relatorio.listadas += 1
        try:
            _processar(edicao, fonte, conexao, pasta_pdfs, extrator, reprocessar, relatorio)
        except Exception as erro:  # R05.12: registra e segue
            relatorio.falhas += 1
            registrar(
                "edicao_falhou",
                edicao_id=edicao.id,
                erro=type(erro).__name__,
                detalhe=str(erro)[:200],
            )
    notas = avaliar_qualidade(conexao, relatorio.ids_processados, limiar_qualidade)
    relatorio.baixa_qualidade = sum(1 for n in notas.values() if n < limiar_qualidade)
    registrar(
        "ingestao_concluida",
        municipio_id=municipio_id,
        listadas=relatorio.listadas,
        processadas=relatorio.processadas,
        puladas=relatorio.puladas,
        sem_mudanca=relatorio.sem_mudanca,
        falhas=relatorio.falhas,
        cpfs_mascarados=relatorio.cpfs_mascarados,
        baixa_qualidade=relatorio.baixa_qualidade,
    )
    return relatorio
