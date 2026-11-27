"""Spec 04: chunking por ato (R04.7, R04.8) e janela fixa (R04.9). Sem rede, sem modelo."""

from itertools import pairwise

from diarios_pipeline.segmentacao.chunking import (
    MAX_TOKENS,
    SOBREPOSICAO,
    Chunk,
    ContadorAproximado,
    contexto,
    dividir_ato,
)
from diarios_pipeline.segmentacao.janela_fixa import janelas_fixas, texto_da_edicao
from diarios_pipeline.segmentacao.segmentador import AtoSegmentado

CONTADOR = ContadorAproximado()


def _palavras(n: int, prefixo: str = "p") -> str:
    """Texto com exatamente `n` tokens no contador aproximado."""
    return " ".join(f"{prefixo}{k}" for k in range(n))


def _reconstitui(texto: str, chunks: list[Chunk]) -> None:
    """Os chunks cobrem o texto inteiro, em ordem, sem buraco; só janelas se sobrepõem."""
    assert chunks[0].inicio == 0
    assert chunks[-1].fim == len(texto)
    for anterior, atual in pairwise(chunks):
        assert atual.inicio <= anterior.fim, "buraco entre chunks"
        assert atual.inicio > anterior.inicio
    coberto: set[int] = set()
    for c in chunks:
        coberto.update(range(c.inicio, c.fim))
    assert coberto == set(range(len(texto)))


def test_r04_7_ato_com_400_tokens_e_um_chunk() -> None:
    texto = _palavras(MAX_TOKENS)
    assert CONTADOR.contar(texto) == 400
    assert dividir_ato(texto) == [Chunk(0, 0, len(texto))]


def test_r04_7_ato_com_401_tokens_e_dividido() -> None:
    texto = _palavras(200, "a") + "\n\n" + _palavras(201, "b")
    assert CONTADOR.contar(texto) == 401
    chunks = dividir_ato(texto)
    assert len(chunks) == 2
    assert all(CONTADOR.contar(c.texto(texto)) <= MAX_TOKENS for c in chunks)
    # Divisão em parágrafo: sem sobreposição.
    assert chunks[0].fim == chunks[1].inicio
    _reconstitui(texto, chunks)


def test_r04_7_ato_com_1500_tokens_em_paragrafo_unico_usa_janelas_com_sobreposicao() -> None:
    texto = _palavras(1500)
    chunks = dividir_ato(texto)
    # Passo de 350 tokens: janelas em 0, 350, 700, 1050 (até 1449) e 1400 (até 1499).
    assert len(chunks) == 5
    assert all(CONTADOR.contar(c.texto(texto)) <= MAX_TOKENS for c in chunks)
    primeiro, segundo = chunks[0].texto(texto), chunks[1].texto(texto)
    comum = set(primeiro.split()) & set(segundo.split())
    assert len(comum) == SOBREPOSICAO
    _reconstitui(texto, chunks)


def test_r04_7_prefere_cabecalhos_de_secao() -> None:
    secoes = [
        "EDITAL DE PREGÃO Nº 1/2025",
        "CLÁUSULA PRIMEIRA - DO OBJETO\n" + _palavras(150, "o"),
        "CLÁUSULA SEGUNDA - DO PRAZO\n" + _palavras(150, "z"),
        "3. DO PAGAMENTO\n" + _palavras(150, "g"),
    ]
    texto = "\n".join(secoes)  # sem linhas em branco: só as seções servem de corte
    chunks = dividir_ato(texto)
    assert len(chunks) >= 2
    inicios = [c.texto(texto).split("\n")[0] for c in chunks]
    assert all(i.startswith(("EDITAL", "CLÁUSULA", "3. DO PAGAMENTO")) for i in inicios), inicios
    _reconstitui(texto, chunks)


def test_r04_7_secao_do_da_so_em_maiusculas() -> None:
    texto = _palavras(300, "a") + "\nDa análise dos autos, resta claro\n" + _palavras(300, "b")
    chunks = dividir_ato(texto)
    # "Da análise..." é frase, não seção: sem linha em branco, cai em janela.
    assert not any(c.texto(texto).startswith("Da análise") for c in chunks)


def test_r04_8_deslocamentos_reconstituem_o_texto() -> None:
    texto = "\n\n".join(_palavras(120, f"x{k}_") for k in range(8))
    chunks = dividir_ato(texto)
    _reconstitui(texto, chunks)
    sem_sobreposicao = all(a.fim == b.inicio for a, b in pairwise(chunks))
    assert sem_sobreposicao
    assert "".join(c.texto(texto) for c in chunks) == texto


def test_r04_8_contexto_calculado_na_hora() -> None:
    assert (
        contexto("licitacao", "Natal - RN", "2026-03-10", "AVISO DE LICITAÇÃO")
        == "licitacao | Natal - RN | 2026-03-10 | AVISO DE LICITAÇÃO"
    )
    assert contexto("outro", "Jaru - RO", "2025-11-03", None) == "outro | Jaru - RO | 2025-11-03"


def test_r04_7_texto_vazio() -> None:
    assert dividir_ato("") == []


def test_r04_7_contador_injetavel() -> None:
    class UmTokenPorCaractere:
        def contar(self, texto: str) -> int:
            return len(texto)

    texto = "abc\n\n" * 200  # 1000 caracteres
    chunks = dividir_ato(texto, UmTokenPorCaractere())
    assert len(chunks) > 1
    assert all(c.fim - c.inicio <= MAX_TOKENS for c in chunks)


def _ato(k: int, texto: str) -> AtoSegmentado:
    return AtoSegmentado(f"ato{k}", k, "outro", None, texto, 1, 1, "cabecalho")


def test_r04_9_janela_fixa_mapeia_para_ato_de_maior_sobreposicao() -> None:
    atos = [
        _ato(0, _palavras(100, "a")),
        _ato(1, _palavras(600, "b")),
        _ato(2, _palavras(300, "c")),
    ]
    janelas = janelas_fixas(atos)
    texto, intervalos = texto_da_edicao(atos)
    assert janelas[0].inicio == 0 and janelas[-1].fim == len(texto)
    assert [j.ato_id for j in janelas][:2] == ["ato1", "ato1"]
    assert janelas[-1].ato_id == "ato2"
    # Janelas atravessam fronteiras de ato: é isso que a ablação mede.
    a1_inicio = intervalos[1][0]
    assert janelas[0].inicio < a1_inicio < janelas[0].fim


def test_r04_9_edicao_vazia() -> None:
    assert janelas_fixas([]) == []
