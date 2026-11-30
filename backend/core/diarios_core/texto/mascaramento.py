"""Mascaramento de CPF antes de qualquer gravação (R05.8) e nos logs da API (R02.7).

Mora no core porque a pipeline (ingestão) e a API (log da consulta) o usam.

Só CPFs com dígitos verificadores corretos são trocados por `[CPF]`. Um número de
11 dígitos que não passa na verificação (protocolo, processo, telefone) fica como
está. CNPJ nunca é mascarado: a barra e os 14 dígitos o separam do padrão de CPF.

O padrão tolera o ruído comum de OCR: espaço antes ou depois de cada separador,
vírgula no lugar de ponto e separadores trocados entre si.
"""

import re

MARCA = "[CPF]"

_TRAVESSAO = "\u2013"  # o OCR costuma ler o hífen como travessão
_SEP = rf"[ \t]?[.,\-{_TRAVESSAO}][ \t]?|[ \t]"
_CPF = re.compile(
    rf"(?<![\d/])(\d{{3}})(?:{_SEP})?(\d{{3}})(?:{_SEP})?(\d{{3}})(?:{_SEP})?(\d{{2}})(?![\d/])"
    rf"(?![.\-{_TRAVESSAO}]\d)"  # não corta um número maior, como 123.456.789-01.2
)


def cpf_valido(digitos: str) -> bool:
    """Confere os dois dígitos verificadores de um CPF com 11 dígitos."""
    if len(digitos) != 11 or not digitos.isdigit() or digitos == digitos[0] * 11:
        return False
    numeros = [int(d) for d in digitos]
    for posicao in (9, 10):
        soma = sum(
            n * peso for n, peso in zip(numeros[:posicao], range(posicao + 1, 1, -1), strict=True)
        )
        verificador = (soma * 10) % 11 % 10
        if numeros[posicao] != verificador:
            return False
    return True


def mascarar_cpf(texto: str) -> tuple[str, int]:
    """Troca CPFs válidos por `[CPF]` e devolve o texto e quantos foram mascarados."""
    total = 0

    def _trocar(casamento: re.Match[str]) -> str:
        nonlocal total
        if cpf_valido("".join(casamento.groups())):
            total += 1
            return MARCA
        return casamento.group(0)

    return _CPF.sub(_trocar, texto), total
