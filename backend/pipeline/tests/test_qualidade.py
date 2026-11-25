"""R05.7: vocabulário do corpus nativo e nota `qualidade_texto`."""

from diarios_pipeline.ingestao.qualidade import (
    construir_vocabulario,
    fracao_estranhos,
    qualidade_texto,
    tokens,
)

NATIVO_1 = "O Prefeito Municipal resolve nomear a servidora para o cargo de secretária."
NATIVO_2 = "O Prefeito Municipal resolve exonerar o servidor do cargo de secretário."
OCR_RUIM = "0 Prcfe1to Mun1c|pal rcsolve n0mear a scrv1dora ¦¦ ▒▒ ░ para o carg0 ~~ de ©"


def test_r05_7_tokens_so_letras_normalizados() -> None:
    assert tokens("Prefeito, PREFEITO e 2025 a") == ["prefeito", "prefeito"]


def test_r05_7_vocabulario_exige_presenca_em_varias_edicoes() -> None:
    vocabulario = construir_vocabulario([NATIVO_1, NATIVO_2], min_edicoes=2)
    assert {"prefeito", "municipal", "resolve", "cargo"} <= vocabulario
    assert "nomear" not in vocabulario  # aparece só em uma edição


def test_r05_7_vocabulario_com_uma_edicao_usa_minimo_um() -> None:
    assert "nomear" in construir_vocabulario([NATIVO_1], min_edicoes=2)


def test_r05_7_texto_nativo_tem_nota_alta_e_ocr_ruim_nota_baixa() -> None:
    vocabulario = construir_vocabulario([NATIVO_1, NATIVO_2], min_edicoes=1)
    assert qualidade_texto(NATIVO_1, vocabulario) == 1.0
    ruim = qualidade_texto(OCR_RUIM, vocabulario)
    assert ruim < 0.6
    assert ruim < qualidade_texto(NATIVO_2, vocabulario)


def test_r05_7_simbolos_estranhos_penalizam() -> None:
    assert fracao_estranhos("abc.") == 0.0
    assert fracao_estranhos("ab▒▒") == 0.5
    vocabulario = frozenset({"cargo"})
    assert qualidade_texto("cargo ▒▒▒▒", vocabulario) < qualidade_texto("cargo", vocabulario)


def test_r05_7_nota_fica_entre_zero_e_um() -> None:
    vocabulario = frozenset({"cargo"})
    assert qualidade_texto("▒▒▒▒▒▒ cargo ▒▒▒▒▒▒", vocabulario) == 0.0
    assert qualidade_texto("", vocabulario) == 0.0
    assert qualidade_texto("cargo", frozenset()) == 0.0
