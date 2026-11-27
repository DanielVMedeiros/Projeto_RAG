"""Spec 04: normalização, padrões de cabeçalho e segmentador (sem rede)."""

from pathlib import Path

import pytest

from diarios_pipeline.segmentacao.normalizacao import (
    linhas_repetidas,
    normalizar_linha,
    remover_repetidas,
)
from diarios_pipeline.segmentacao.padroes import carregar_padroes, classificar, parece_frase
from diarios_pipeline.segmentacao.segmentador import (
    LIMITE_FALLBACK,
    chave_citacao,
    id_ato,
    segmentar,
)

# --- normalização (R04.2) ---


@pytest.mark.parametrize(
    ("bruta", "esperada"),
    [
        ("Portaria  nº 12", "PORTARIA NO 12"),
        ("P O R T A R I A Nº 12", "PORTARIA NO 12"),  # letras soltas (OCR)
        ("P0RTARIA N.º 3", "PORTARIA N.O 3"),  # zero no lugar de O (OCR)
        ("EXTRATO DO CONTRATO Nº 0120/GP/2025", "EXTRATO DO CONTRATO NO 0120/GP/2025"),
        ("Licitação", "LICITACAO"),
        ("  \t ", ""),
    ],
)
def test_r04_2_normalizar_linha(bruta: str, esperada: str) -> None:
    assert normalizar_linha(bruta) == esperada


def test_r04_4_remove_linhas_em_mais_da_metade_das_paginas() -> None:
    paginas = [f"DIÁRIO OFICIAL - Nº 3.58{i}\nconteúdo {i}\nPágina {i} de 4" for i in range(1, 5)]
    paginas[0] += "\nlinha só da primeira"
    limpas = remover_repetidas(paginas)
    # "conteúdo N" está entre as 3 linhas das pontas em páginas curtas: em edição de 3
    # linhas por página tudo é ponta, então só a linha única da primeira página sobra junto.
    assert "linha só da primeira" in limpas[0]
    assert not any("DIÁRIO OFICIAL" in li or "Página" in li for p in limpas for li in p)


def test_r04_4_linha_em_exatamente_metade_fica() -> None:
    paginas = ["A\nX", "A\nY", "B\nZ", "C\nW"]
    exatas, _ = linhas_repetidas(paginas)
    assert "A" not in exatas


def test_r04_4_poucas_paginas_nao_remove_nada() -> None:
    assert linhas_repetidas(["CABEÇALHO\na", "CABEÇALHO\nb"]) == (frozenset(), frozenset())


def test_r04_4_numeros_trocados_so_contam_nas_pontas_da_pagina() -> None:
    # "Art. Nº" no meio de cada página é conteúdo; "Página N" no rodapé é rodapé.
    paginas = [
        f"topo {i}\nlinha a {i}\nlinha b {i}\nlinha c {i}\nArt. {i}º\nlinha d {i}\n"
        f"linha e {i}\nlinha f {i}\nPágina {i}"
        for i in range(1, 5)
    ]
    limpas = remover_repetidas(paginas)
    assert all(f"Art. {i}º" in limpas[i - 1] for i in range(1, 5))
    assert not any(li.startswith("Página") for p in limpas for li in p)


# --- padrões (R04.2, R04.6) ---


@pytest.mark.parametrize(
    ("linha", "tipo"),
    [
        ("AVISO DE LICITAÇÃO", "licitacao"),
        ("Aviso de Resultado.", "licitacao"),
        ("PREGÃO ELETRÔNICO Nº 093/PMJ/2025", "licitacao"),
        ("PREGÃO PÚBLICO ELETRÔNICO Nº 12/2025", "licitacao"),
        ("Extrato do Termo de Ratificação de Inexigibilidade", "licitacao"),
        ("TERMO DE HOMOLOGAÇÃO Nº15/2025", "licitacao"),
        ("DISPENSA DE LICITAÇÃO Nº 4/2025", "licitacao"),
        ("CONCORRÊNCIA Nº 12/2026", "licitacao"),
        ("EXTRATO DO CONTRATO N.º 0120/GP/2025", "contrato"),
        ("EXTRATO DO PRIMEIRO TERMO ADITIVO DO CONTRATO N.º 116/GP/2025", "contrato"),
        ("EXTRATO DE ANULAÇÃO DO EMPENHO CONTRATO Nº 3/2025.", "contrato"),
        ("Primeiro Termo Aditivo ao Contrato nº 155/2025", "contrato"),
        ("CONTRATO Nº 546/2025", "contrato"),
        ("PORTARIA Nº 2627/2025", "portaria"),
        ("PORTARIA “P” Nº 810, DE 03 DE NOVEMBRO DE 2025.", "portaria"),
        ("PORTARIA SEGAP Nº 41, DE 5 DE SETEMBRO DE 2025", "portaria"),
        ("Portaria nº: 573", "portaria"),
        ("P O R T A R I A Nº 12", "portaria"),  # OCR com letras soltas
        ("P0RTARIA Nº 12", "portaria"),  # OCR com zero
        ("DECRETO Nº 17.371, DE 31 DE OUTUBRO DE 2025", "decreto"),
        ("DECRETO MUNICIPAL Nº. 3.545, DE 3 DE MARÇO DE 2025", "decreto"),
        ("DECRETO DE NOMEAÇÃO Nº 1.234, DE 4 DE NOVEMBRO DE 2025", "decreto"),
        ("RESOLUÇÃO SEPRAD Nº 727/2025.", "outro"),
        ("LEI COMPLEMENTAR Nº 42/2000", "outro"),
        ("ATA DE REGISTRO DE PREÇOS: N° 083/PMJ/2025", "outro"),
        ("TERMO DE RETIFICAÇÃO", "outro"),
    ],
)
def test_r04_6_tipo_vem_do_padrao_que_casou(linha: str, tipo: str) -> None:
    assert classificar(linha) == tipo


@pytest.mark.parametrize(
    "linha",
    [
        "PREGÃO ELETRÔNICO 9/2025, CABENDO-LHE ACOMPANHAR E FISCALIZAR A",  # frase quebrada
        "PREGÃO ELETRÔNICO: Nº 093/PMJ/2025",  # campo de outro ato
        "decreto Nº1.061, de",  # começa com minúscula
        "Lei Complementar 042/2000, à servidora:",  # termina em dois-pontos
        "Decreto nº 2.182 02/01/2025, matrícula nº20190-1 ,residente e domiciliada na cidade",
        "CONTRATO A AUTORIZAÇÃO DE",  # sem número
        "HOMOLOGO o resultado",
        "EDITAL 3 DE 4/11/2025, ASSINADO NA FORMA DA LEI COMPLEMENTAR Nº 1",  # longa demais
        "Considerando o disposto no art. 5º",
        "",
    ],
)
def test_r04_3_linha_que_nao_e_cabecalho(linha: str) -> None:
    assert classificar(linha) is None


def test_r04_2_parece_frase() -> None:
    assert parece_frase("decreto nº 12")
    assert not parece_frase("Portaria nº 12, de 3 de novembro de 2025")


def test_r04_2_padroes_vem_de_arquivo(tmp_path: Path) -> None:
    arquivo = tmp_path / "p.yml"
    arquivo.write_text(
        "padroes:\n  - tipo: decreto\n    regex: 'ATO DO PREFEITO {num}'\n", encoding="utf-8"
    )
    padroes = carregar_padroes(arquivo)
    assert classificar("Ato do Prefeito nº 7", padroes) == "decreto"
    assert classificar("PORTARIA Nº 1", padroes) is None


def test_r04_2_regex_invalida_falha_no_carregamento(tmp_path: Path) -> None:
    arquivo = tmp_path / "p.yml"
    arquivo.write_text("padroes:\n  - tipo: outro\n    regex: 'ABC('\n", encoding="utf-8")
    with pytest.raises(ValueError, match="regex inválida"):
        carregar_padroes(arquivo)


# --- segmentador (R04.1, R04.3, R04.5, R04.10) ---

EDICAO = "dionet:3304557:1"


def _paginas() -> list[str]:
    return [
        "DIÁRIO OFICIAL\nSumário do dia\n\nPORTARIA Nº 10, DE 3 DE NOVEMBRO DE 2025\n"
        "Nomeia servidor.\n\nAVISO DE LICITAÇÃO\nPregão para merenda escolar.",
        "DIÁRIO OFICIAL\ncontinua o aviso na página 2.\n\nEXTRATO DO CONTRATO Nº 5/2025\n"
        "Objeto: transporte escolar.",
        "DIÁRIO OFICIAL\nDECRETO Nº 3.545, DE 3 DE NOVEMBRO DE 2025\nDispõe sobre o feriado.",
    ]


def test_r04_1_r04_3_atos_com_campos_e_fronteiras() -> None:
    atos = segmentar(EDICAO, _paginas())
    resumo = [(a.tipo, a.titulo, a.pagina_inicio, a.pagina_fim, a.metodo_segmentacao) for a in atos]
    assert resumo == [
        ("outro", None, 1, 1, "fallback"),
        ("portaria", "PORTARIA Nº 10, DE 3 DE NOVEMBRO DE 2025", 1, 1, "cabecalho"),
        ("licitacao", "AVISO DE LICITAÇÃO", 1, 2, "cabecalho"),
        ("contrato", "EXTRATO DO CONTRATO Nº 5/2025", 2, 2, "cabecalho"),
        ("decreto", "DECRETO Nº 3.545, DE 3 DE NOVEMBRO DE 2025", 3, 3, "cabecalho"),
    ]
    aviso = atos[2]
    assert aviso.texto.startswith("AVISO DE LICITAÇÃO")
    assert "continua o aviso na página 2." in aviso.texto
    assert "EXTRATO" not in aviso.texto
    assert "DIÁRIO OFICIAL" not in "".join(a.texto for a in atos)  # R04.4
    assert [a.ordem for a in atos] == list(range(5))


def test_r04_5_trecho_longo_sem_cabecalho_vira_fallback_por_paragrafo() -> None:
    paragrafo = "Texto corrido sem cabeçalho. " * 20  # ~580 caracteres
    pagina = "\n\n".join([paragrafo] * 6) + "\n\nPORTARIA Nº 1/2025\nNomeia."
    atos = segmentar(EDICAO, [pagina])
    fallback = [a for a in atos if a.metodo_segmentacao == "fallback"]
    assert len(fallback) >= 3
    assert all(a.tipo == "outro" for a in fallback)
    assert all(len(a.texto) <= LIMITE_FALLBACK for a in fallback)
    assert atos[-1].tipo == "portaria"
    assert "Texto corrido" not in atos[-1].texto  # não foi anexado ao ato seguinte


def test_r04_5_edicao_sem_cabecalho_nao_perde_texto() -> None:
    atos = segmentar(EDICAO, ["Um aviso qualquer.\n\nOutro parágrafo."])
    assert [(a.tipo, a.metodo_segmentacao) for a in atos] == [("outro", "fallback")]
    assert "Outro parágrafo." in atos[0].texto


def test_r04_3_citacao_repetida_nao_inicia_ato() -> None:
    citacao = "PORTARIA “P” Nº 02 DE 01/01/2025."
    pagina = "\n".join(
        [
            "RESOLUÇÃO SEPRAD Nº 727/2025.",
            "O secretário, no uso da delegação da",
            citacao,
            "RESOLUÇÃO SEPRAD Nº 728/2025",
            "no uso da delegação da",
            "PORTARIA “P” N° 002 DE 01/01/2025>",
            "RESOLUÇÃO SEPRAD Nº 729/2025.",
            "delegação da",
            citacao,
        ]
    )
    atos = segmentar(EDICAO, [pagina])
    assert [a.tipo for a in atos] == ["outro", "outro", "outro"]
    assert chave_citacao(citacao) == chave_citacao("PORTARIA “P” N° 002 DE 01/01/2025>")


def test_r04_10_id_estavel_pelo_conteudo() -> None:
    primeira = segmentar(EDICAO, _paginas())
    segunda = segmentar(EDICAO, _paginas())
    assert [a.id for a in primeira] == [a.id for a in segunda]
    assert all(len(a.id) == 16 for a in primeira)
    assert len({a.id for a in primeira}) == len(primeira)
    # Espaços e caixa não mudam o id; o texto sim.
    assert id_ato(EDICAO, "Portaria  nº 1") == id_ato(EDICAO, "PORTARIA Nº 1")
    assert id_ato(EDICAO, "Portaria nº 1") != id_ato(EDICAO, "Portaria nº 2")
    assert id_ato(EDICAO, "x") != id_ato("outra:edicao", "x")


def test_r04_10_atos_identicos_na_mesma_edicao_tem_ids_distintos() -> None:
    bloco = "AVISO DE LICITAÇÃO\nPregão 1."
    atos = segmentar(EDICAO, [f"{bloco}\n{bloco}"])
    assert len(atos) == 2
    assert atos[0].id != atos[1].id
