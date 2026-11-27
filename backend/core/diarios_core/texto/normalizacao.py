"""`normalizar_para_busca`: a mesma função na indexação e na consulta (spec 03, R03.1).

NFKC, minúsculas, pontuação fora, stopwords fora, radical Snowball em português e, por
fim, acentos fora (o OCR perde acentos; tirar dos dois lados mantém a simetria). Se a
indexação e a consulta divergirem, o BM25 piora em silêncio: há teste de simetria.
"""

import re
import unicodedata
from functools import cache
from pathlib import Path

import Stemmer

ARQUIVO_STOPWORDS = Path(__file__).with_name("stopwords_pt.txt")
_PALAVRA = re.compile(r"\w+")
# O Snowball em português só reconhece "-ção" e "-são" com acento, e quem digita (ou o
# OCR) costuma perder o acento: "licitacao" viraria "licitac" e "licitação", "licit".
# Em palavra sem nenhum acento, o sufixo volta a ter acento antes do radical.
_SUFIXOS_SEM_ACENTO = (
    (re.compile(r"(?<=\w{2})coes$"), "ções"),
    (re.compile(r"(?<=\w{2})cao$"), "ção"),
    (re.compile(r"(?<=\w{2})soes$"), "sões"),
    (re.compile(r"(?<=\w{2})sao$"), "são"),
)
_MAX_PASSADAS_RADICAL = 4


@cache
def stopwords() -> frozenset[str]:
    linhas = ARQUIVO_STOPWORDS.read_text(encoding="utf-8").splitlines()
    return frozenset(
        unicodedata.normalize("NFKC", li.strip()).lower()
        for li in linhas
        if li.strip() and not li.startswith("#")
    )


@cache
def _stemmer() -> "Stemmer.Stemmer":
    return Stemmer.Stemmer("portuguese")


def _sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


def _restaurar_sufixo(palavra: str) -> str:
    if palavra != _sem_acento(palavra):
        return palavra
    for padrao, sufixo in _SUFIXOS_SEM_ACENTO:
        if padrao.search(palavra):
            return padrao.sub(sufixo, palavra)
    return palavra


@cache
def _radical(palavra: str) -> str:
    """Radical estável: aplica o Snowball até ele parar de mudar, para que normalizar
    duas vezes dê o mesmo resultado (o Snowball nem sempre devolve um ponto fixo)."""
    atual = _restaurar_sufixo(palavra)
    for _ in range(_MAX_PASSADAS_RADICAL):
        proximo = _sem_acento(str(_stemmer().stemWord(atual)))
        if proximo == atual:
            break
        atual = proximo
    return atual


def tokens_busca(texto: str) -> list[str]:
    """Tokens normalizados, na ordem do texto (com repetições)."""
    base = unicodedata.normalize("NFKC", texto).lower()
    tokens: list[str] = []
    for palavra in _PALAVRA.findall(base):
        palavra = palavra.strip("_")
        if not palavra or palavra in stopwords() or _sem_acento(palavra) in stopwords():
            continue
        if palavra.isdigit():
            tokens.append(palavra)
            continue
        radical = _radical(palavra)
        # Um radical igual a stopword ("seria" vira "ser") sairia numa segunda passada.
        if radical not in stopwords():
            tokens.append(radical)
    return tokens


def normalizar_para_busca(texto: str) -> str:
    """Texto normalizado para o FTS5 e para comparar tokens no snippet (R03.1)."""
    return " ".join(tokens_busca(texto))
