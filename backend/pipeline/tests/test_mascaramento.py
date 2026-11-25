"""R05.8: CPFs válidos viram `[CPF]` antes de gravar; inválidos e CNPJ ficam."""

import pytest

from diarios_pipeline.ingestao.mascaramento import MARCA, cpf_valido, mascarar_cpf


def _gerar_cpf(base: str) -> str:
    """Completa 9 dígitos com os dois verificadores corretos."""
    numeros = [int(d) for d in base]
    for posicao in (9, 10):
        soma = sum(n * p for n, p in zip(numeros, range(posicao + 1, 1, -1), strict=True))
        numeros.append((soma * 10) % 11 % 10)
    return "".join(map(str, numeros))


VALIDO = _gerar_cpf("529982247")  # 52998224725
OUTRO_VALIDO = _gerar_cpf("111444777")  # 11144477735


def _formatado(cpf: str) -> str:
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"


def test_r05_8_gerador_produz_cpf_valido() -> None:
    assert VALIDO == "52998224725"
    assert cpf_valido(VALIDO)
    assert cpf_valido(OUTRO_VALIDO)


@pytest.mark.parametrize(
    "invalido",
    ["52998224724", "00000000000", "11111111111", "1234567890", "123456789012"],
)
def test_r05_8_cpf_invalido_nao_passa_na_verificacao(invalido: str) -> None:
    assert not cpf_valido(invalido)


@pytest.mark.parametrize(
    "escrita",
    [
        _formatado(VALIDO),  # 529.982.247-25
        VALIDO,  # sem formatação
        "529 982 247 25",  # OCR trocou separadores por espaço
        "529.982.247 - 25",  # OCR com espaço em volta do hífen
        "529,982,247-25",  # OCR leu ponto como vírgula
        "529. 982.247-25",  # espaço depois do ponto
        "529.982.247\u201325",  # travessão no lugar do hífen
    ],
)
def test_r05_8_mascara_cpf_valido_formatado_ou_nao(escrita: str) -> None:
    texto, total = mascarar_cpf(f"Nomeia FULANO, CPF {escrita}, para o cargo.")
    assert texto == f"Nomeia FULANO, CPF {MARCA}, para o cargo."
    assert total == 1


@pytest.mark.parametrize(
    "escrita", [_formatado("52998224724"), "52998224724", "529 982 247 24", "000.000.000-00"]
)
def test_r05_8_nao_mascara_cpf_invalido(escrita: str) -> None:
    original = f"Processo {escrita} arquivado."
    assert mascarar_cpf(original) == (original, 0)


@pytest.mark.parametrize(
    "cnpj",
    [
        "11.222.333/0001-81",
        "11222333000181",
        # CNPJ cujos 11 primeiros dígitos formam um CPF válido: ainda assim não mascara.
        f"{VALIDO[:2]}.{VALIDO[2:5]}.{VALIDO[5:8]}/{VALIDO[8:]}00-00",
        f"{VALIDO}000",
    ],
)
def test_r05_8_nao_mascara_cnpj(cnpj: str) -> None:
    original = f"Contratada inscrita no CNPJ {cnpj}."
    assert mascarar_cpf(original) == (original, 0)


def test_r05_8_mascara_varios_e_preserva_o_resto() -> None:
    texto = (
        f"Servidores: {_formatado(VALIDO)} e {OUTRO_VALIDO}. "
        "Empresa 11.222.333/0001-81. Protocolo 52998224724."
    )
    mascarado, total = mascarar_cpf(texto)
    assert total == 2
    assert mascarado == (
        f"Servidores: {MARCA} e {MARCA}. Empresa 11.222.333/0001-81. Protocolo 52998224724."
    )


def test_r05_8_nao_corta_numero_maior() -> None:
    original = f"Código {_formatado(VALIDO)}.7 do sistema."
    assert mascarar_cpf(original) == (original, 0)


def test_r05_8_cpf_seguido_de_virgula_e_numero_e_mascarado() -> None:
    texto, total = mascarar_cpf(f"CPF {_formatado(VALIDO)}, 10 dias de férias.")
    assert total == 1
    assert texto == f"CPF {MARCA}, 10 dias de férias."
