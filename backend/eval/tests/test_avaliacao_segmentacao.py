"""R04.12: avaliação da segmentação contra a amostra anotada."""

import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from diarios_core import warehouse
from diarios_eval.segmentacao import Fronteira, app, avaliar, casar

PAGINAS = [
    "Diário Oficial\n\nPORTARIA Nº 10/2025\nNomeia servidor.\n\nAVISO DE LICITAÇÃO\nPregão.",
    "EXTRATO DO CONTRATO Nº 5/2025\nObjeto: transporte.\n\nTermo de fomento nº 3\ncelebrado.",
]


def _amostra(pasta: Path, nome: str, atos: list[dict[str, object]], rascunho: bool = False) -> None:
    dir_edicao = pasta / nome
    (dir_edicao / "paginas").mkdir(parents=True)
    for k, texto in enumerate(PAGINAS, start=1):
        (dir_edicao / "paginas" / f"{k:02d}.txt").write_text(texto, encoding="utf-8")
    (dir_edicao / "esperado.json").write_text(
        json.dumps({"edicao_id": f"dionet:{nome}", "rascunho": rascunho, "atos": atos}),
        encoding="utf-8",
    )


def test_r04_12_segmentacao_perfeita_tem_f1_um(tmp_path: Path) -> None:
    _amostra(
        tmp_path,
        "a",
        [
            {"tipo": "outro", "primeira_linha": "Diário Oficial", "pagina_inicio": 1},
            {"tipo": "portaria", "primeira_linha": "PORTARIA Nº 10/2025", "pagina_inicio": 1},
            {"tipo": "licitacao", "primeira_linha": "AVISO DE LICITAÇÃO", "pagina_inicio": 1},
            {
                "tipo": "contrato",
                "primeira_linha": "EXTRATO DO CONTRATO Nº 5/2025",
                "pagina_inicio": 2,
            },
        ],
    )
    r = avaliar(tmp_path)
    assert (r.edicoes, r.vp, r.fp, r.fn) == (1, 4, 0, 0)
    assert r.f1 == 1.0
    assert r.por_tipo["licitacao"] == {"f1": 1.0, "acuracia_tipo": 1.0, "esperados": 1}
    assert r.erros == []


def test_r04_12_reporta_faltou_e_tipo_errado(tmp_path: Path) -> None:
    _amostra(
        tmp_path,
        "a",
        [
            {"tipo": "outro", "primeira_linha": "Diário Oficial", "pagina_inicio": 1},
            {"tipo": "portaria", "primeira_linha": "PORTARIA Nº 10/2025", "pagina_inicio": 1},
            {"tipo": "contrato", "primeira_linha": "AVISO DE LICITAÇÃO", "pagina_inicio": 1},
            {
                "tipo": "contrato",
                "primeira_linha": "EXTRATO DO CONTRATO Nº 5/2025",
                "pagina_inicio": 2,
            },
            {"tipo": "contrato", "primeira_linha": "Termo de fomento nº 3", "pagina_inicio": 2},
        ],
    )
    r = avaliar(tmp_path)
    tipos_erro = sorted(e.tipo_erro for e in r.erros)
    assert tipos_erro == ["faltou", "tipo_errado"]
    assert r.fn == 1 and r.fp == 0
    assert r.por_tipo["contrato"]["acuracia_tipo"] == 0.5
    assert 0 < r.f1 < 1


def test_r04_12_rascunho_fica_de_fora(tmp_path: Path) -> None:
    _amostra(tmp_path, "a", [], rascunho=True)
    r = avaliar(tmp_path)
    assert (r.edicoes, r.rascunhos) == (0, 1)


def test_r04_12_tolerancia_de_uma_linha() -> None:
    esperada = [Fronteira("licitacao", 1, 10, "AVISO")]
    assert casar(esperada, [Fronteira("licitacao", 1, 11, "AVISO")])[0][1] is not None
    pares = casar(esperada, [Fronteira("licitacao", 1, 12, "AVISO")])
    assert pares[0] == (esperada[0], None)
    assert pares[1][0] is None  # a predita sobrou
    assert casar(esperada, [Fronteira("licitacao", 2, 10, "AVISO")])[0][1] is None


def test_r04_12_cli_avaliar_sem_anotacao_falha_com_mensagem(tmp_path: Path) -> None:
    _amostra(tmp_path, "a", [], rascunho=True)
    resultado = CliRunner().invoke(app, ["avaliar", "--fixtures", str(tmp_path)])
    assert resultado.exit_code == 1
    assert "Nenhuma edição anotada" in resultado.output


def test_r04_12_exportar_gera_rascunho_e_avaliar_grava_json(tmp_path: Path) -> None:
    caminho = tmp_path / "w.sqlite"
    c = warehouse.criar(caminho)
    with c:
        c.execute(
            "INSERT INTO edicoes (id, fonte, municipio_id, municipio_nome, data, url_pdf, "
            "versao_ingestao, ingerida_em) VALUES ('dionet:1:1', 'dionet', '1100114', 'Jaru', "
            "'2025-11-03', 'https://x.invalid', '1', '2026-01-01')"
        )
        c.executemany(
            "INSERT INTO paginas VALUES ('dionet:1:1', ?, ?)",
            list(enumerate(PAGINAS, start=1)),
        )
    c.close()
    destino = tmp_path / "amostra"
    runner = CliRunner()
    saida = runner.invoke(
        app,
        [
            "exportar",
            "--warehouse",
            str(caminho),
            "--edicao",
            "dionet:1:1",
            "--destino",
            str(destino),
        ],
    )
    assert saida.exit_code == 0, saida.output
    esperado_json = destino / "dionet_1_1" / "esperado.json"
    dados = json.loads(esperado_json.read_text(encoding="utf-8"))
    assert dados["rascunho"] is True
    assert dados["atos"][1]["primeira_linha"] == "PORTARIA Nº 10/2025"

    dados["rascunho"] = False  # "revisado"
    esperado_json.write_text(json.dumps(dados), encoding="utf-8")
    relatorio = tmp_path / "seg.json"
    resultado = runner.invoke(
        app, ["avaliar", "--fixtures", str(destino), "--saida", str(relatorio)]
    )
    assert resultado.exit_code == 0, resultado.output
    assert json.loads(relatorio.read_text(encoding="utf-8"))["f1"] == 1.0
    assert sqlite3.connect(caminho).execute("SELECT count(*) FROM atos").fetchone()[0] == 0
