"""Benchmark do filtro vetorial (ADR 0009) em miniatura: roda e mede o que promete."""

from pathlib import Path

from diarios_eval.filtro_vetorial import construir_sintetico, medir


def test_r03_7_metadados_cobre_todos_os_vizinhos_e_sobrebusca_perde_com_filtro_raro(
    tmp_path: Path,
) -> None:
    indice = tmp_path / "fv.sqlite"
    construir_sintetico(indice, n_chunks=3000)
    linhas = {(str(x["cenario"]), str(x["estrategia"])): x for x in medir(indice, 3, 50, 5)}
    assert len(linhas) == 8
    assert all(x["cobertura"] == 1.0 for (_, e), x in linhas.items() if e == "metadados")
    assert linhas[("sem filtro", "sobrebusca")]["cobertura"] == 1.0
    raro = linhas[("município raro (2%)", "sobrebusca")]["cobertura"]
    assert isinstance(raro, float) and raro < 1.0
